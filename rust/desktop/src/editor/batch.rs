//! Execute one profile group at a time. Only the UI thread mutates the
//! session. A worker owns the photo, paths and settings for one output.
mod direct;
use super::{Editor, Photo, Result, mpsc, thread};
use crate::{delivery, ffi::RowEvent, session::development::Row, tiff_threads::Budget};
use serde_json::{Value, json};
use std::collections::{HashSet, VecDeque};
use std::path::{Path, PathBuf};
use std::sync::mpsc::TryRecvError;

struct Group {
    pending: VecDeque<Row>,
    limit: usize,
    threads: i32,
}

struct Running {
    index: i32,
    progress: mpsc::Receiver<u8>,
    handle: thread::JoinHandle<Result<Value>>,
}

#[derive(Default)]
pub(super) struct Batch {
    direct: Option<direct::Direct>,
    journal: Option<crate::session::checkpoint::Journal>,
    groups: VecDeque<Group>,
    active: Vec<Running>,
    directory: PathBuf,
    reserved: HashSet<PathBuf>,
    codec: String,
    apply: bool,
    pub(super) cancelled: bool,
}

// The same task monitor reports queued and direct exports. A successful
// worker join does not imply that every requested image was written.
impl crate::ffi::BatchResult {
    pub(crate) fn from_counts(
        payload: String,
        written: usize,
        failed: usize,
        pending: usize,
        cancelled: bool,
    ) -> Self {
        let status = if cancelled {
            "Cancelado"
        } else if written == 0 {
            "Error"
        } else if failed > 0 {
            "Con errores"
        } else {
            "Completado"
        };
        let detail = if cancelled || failed > 0 || written == 0 {
            let errors = if failed == 1 { "error" } else { "errores" };
            let mut counts = format!("{written} TIFF · {failed} {errors}");
            if cancelled {
                let noun = if pending == 1 {
                    "pendiente"
                } else {
                    "pendientes"
                };
                counts.push_str(&format!(" · {pending} {noun}"));
            }
            counts
        } else {
            "OK".to_owned()
        };
        Self {
            payload,
            status: status.to_owned(),
            detail,
        }
    }
}

impl Drop for Batch {
    fn drop(&mut self) {
        // A failed session update must not leave detached workers writing
        // into the project after the UI has been released.
        for worker in self.active.drain(..) {
            let _ = worker.handle.join();
        }
    }
}

impl Batch {
    pub(super) fn busy(&self) -> bool {
        !self.active.is_empty() || !self.groups.is_empty()
    }

    fn take_next(&mut self) -> Option<(Row, i32)> {
        if self.cancelled {
            return None;
        }
        if self.active.is_empty() && self.groups.front().is_some_and(|g| g.pending.is_empty()) {
            self.groups.pop_front();
        }
        let group = self.groups.front_mut()?;
        if self.active.len() >= group.limit {
            return None;
        }
        Some((group.pending.pop_front()?, group.threads))
    }

    fn destination(&mut self, source: &Path) -> Result<PathBuf> {
        let stem = source
            .file_stem()
            .and_then(|v| v.to_str())
            .ok_or("Falta el nombre del original")?;
        let requested = self.directory.join(format!("{stem}.tiff"));
        delivery::reserve(
            &requested,
            delivery::audit_requested(source),
            &mut self.reserved,
        )
    }

    fn launch(
        &mut self,
        row: Row,
        threads: i32,
        root: PathBuf,
        name: String,
        cached: Option<(Photo, Value)>,
        chart: Option<(String, Value)>,
    ) -> Result<()> {
        let dest = self.destination(&row.source)?;
        let codec = self.codec.clone();
        let apply = self.apply;
        let direct = self.direct.is_some();
        let (sender, progress) = mpsc::channel();
        let index = row.index;
        let ticket = self.journal.as_ref().map(|j| j.ticket(index)).transpose()?;
        let handle = thread::Builder::new()
            .name(format!("probraw-batch-{index}"))
            .spawn(move || {
                let file = row.source;
                let has_image_recipe = cached.is_some();
                let (mut photo, mut recipe) = match cached {
                    Some(settings) => settings,
                    None => Photo::open_with_profile(
                        &file,
                        root,
                        name,
                        "",
                        row.profile.as_ref(),
                        direct,
                    )?,
                };
                if let Some((reference, args)) = chart
                    && !photo.data["recipe"].is_object()
                {
                    recipe["chart_reference"] = json!((!reference.is_empty()).then_some(reference));
                    recipe["argyll_colprof_args"] = args;
                }
                delivery::render(
                    &file,
                    &dest,
                    &mut photo,
                    &recipe,
                    delivery::ExportMode::Batch(delivery::BatchDelivery {
                        apply,
                        has_image_recipe,
                        progress: sender,
                        ticket,
                    }),
                    &codec,
                    threads,
                )
            })
            .map_err(|e| e.to_string())?;
        self.active.push(Running {
            index,
            progress,
            handle,
        });
        Ok(())
    }

    fn poll(&mut self) -> (RowEvent, Option<Value>) {
        for (i, worker) in self.active.iter().enumerate() {
            let index = worker.index;
            match worker.progress.try_recv() {
                Ok(stage) => {
                    return (
                        RowEvent {
                            index,
                            stage: i32::from(stage),
                            ..Default::default()
                        },
                        None,
                    );
                }
                Err(TryRecvError::Empty) => continue,
                Err(TryRecvError::Disconnected) if !worker.handle.is_finished() => continue,
                Err(TryRecvError::Disconnected) => {}
            }
            let job = self.active.remove(i);
            let result = job
                .handle
                .join()
                .unwrap_or_else(|_| Err("Fallo del proceso".into()));
            let mut event = RowEvent {
                index,
                stage: 100,
                ..Default::default()
            };
            match result {
                Ok(entry) => {
                    event.record = qa_rs::port::dump_unicode(&entry);
                    return (event, Some(entry));
                }
                Err(e) => event.error = e,
            }
            return (event, None);
        }
        let end = self.active.is_empty() && (self.cancelled || self.groups.is_empty());
        (
            RowEvent {
                stage: if end { -1 } else { 0 },
                ..Default::default()
            },
            None,
        )
    }
}

impl Editor {
    pub fn start_queue(
        &mut self,
        folder: &str,
        codec: &str,
        workers: i32,
        apply: bool,
    ) -> Result<i32> {
        self.start_batch(folder, codec, workers, apply, true)
    }

    fn start_batch(
        &mut self,
        folder: &str,
        codec: &str,
        workers: i32,
        apply: bool,
        queued: bool,
    ) -> Result<i32> {
        if self.decoding() || self.job.is_some() || self.export.is_some() || self.batch.busy() {
            return Err("Espere a que termine la tarea actual".into());
        }
        let directory = PathBuf::from(folder);
        if !directory.is_absolute() {
            return Err("Seleccione una carpeta de salida absoluta".into());
        }
        let budget = Budget::new(codec, workers)?;
        let mut batch = Batch {
            directory,
            codec: codec.to_owned(),
            apply,
            direct: None,
            journal: if queued {
                Some(self.session.as_mut().ok_or("Sin sesión")?.begin_queue()?)
            } else {
                None
            },
            groups: VecDeque::new(),
            active: Vec::new(),
            reserved: HashSet::new(),
            cancelled: false,
        };
        for rows in self.groups.drain(..) {
            let (limit, threads) = budget.group(rows.len());
            batch.groups.push_back(Group {
                pending: rows.into(),
                limit,
                threads,
            });
        }
        let threads = batch.groups.front().map_or(0, |group| group.threads);
        self.batch = batch;
        Ok(threads)
    }
    pub fn step_queue(&mut self, cancel: bool) -> Result<RowEvent> {
        self.batch.cancelled |= cancel;
        // Start at most one photo per GUI tick so cancellation can be
        // handled between starts even on machines with many logical CPUs.
        if let Some((row, threads)) = self.batch.take_next() {
            let index = row.index;
            let (root, name) = match &self.session {
                Some(session) => session.location(),
                None if self.batch.direct.is_some() => Default::default(),
                _ => return Err("Sin sesión".into()),
            };
            let cached = self
                .raster_settings
                .get(&row.source)
                .filter(|_| row.profile.is_none())
                .cloned();
            return Ok(
                match self
                    .batch
                    .launch(row, threads, root, name, cached, self.row_chart.clone())
                {
                    Ok(()) => RowEvent {
                        index,
                        stage: 5,
                        ..Default::default()
                    },
                    Err(error) => {
                        if let Some(direct) = self.batch.direct.as_mut() {
                            direct.record(index, Err(error.clone()));
                        }
                        RowEvent {
                            index,
                            stage: 100,
                            error,
                            ..Default::default()
                        }
                    }
                },
            );
        }
        let (event, entry) = self.batch.poll();
        if event.stage == 100
            && let Some(direct) = self.batch.direct.as_mut()
        {
            direct.record(
                event.index,
                entry.clone().ok_or_else(|| event.error.clone()),
            );
        }
        if let Some(entry) = entry {
            self.update_rendered(&entry)?;
        }
        Ok(event)
    }
    pub fn release_queue(&mut self) -> String {
        let queued = self.batch.journal.is_some();
        self.batch = Batch::default();
        self.groups.clear();
        // Drop joins all running workers first, including any that finished
        // while a session write was failing.
        if queued && let Some(s) = &mut self.session {
            return s.recover_after_error();
        }
        String::new()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn reserve_parallel_names_before_render_and_skip_existing_proofs() {
        let dir = tempfile::tempdir().unwrap();
        let mut batch = Batch::default();
        batch.directory.clone_from(&dir.path().to_owned());
        let target = dir.path().join("test.tiff");
        assert_eq!(
            batch.destination(Path::new("one/test.dng")).unwrap(),
            target
        );
        let existing = dir.path().join("test_v002.tiff.probraw.proof.json");
        std::fs::write(&existing, b"previous").unwrap();
        assert_eq!(
            batch.destination(Path::new("two/test.png")).unwrap(),
            dir.path().join("test_v003.tiff")
        );
        assert_eq!(std::fs::read(&existing).unwrap(), b"previous");
        assert!(!target.exists());
    }
    #[test]
    fn cancel_does_not_dispatch_another_photo_and_drains_progress() {
        let mut batch = Batch::default();
        let rows = (0..3)
            .map(|index| Row {
                index,
                source: PathBuf::new(),
                profile: None,
            })
            .collect();
        batch.groups.push_back(Group {
            pending: rows,
            limit: 1,
            threads: 2,
        });
        assert_eq!(batch.take_next().unwrap().0.index, 0);
        let (tx, rx) = mpsc::channel();
        tx.send(35).unwrap();
        tx.send(70).unwrap();
        drop(tx);
        let handle = thread::spawn(|| Ok(json!({"output_tiff":"test.tiff"})));
        batch.active.push(Running {
            index: 0,
            progress: rx,
            handle,
        });
        assert!(batch.take_next().is_none());
        batch.cancelled = true;
        assert_eq!(batch.poll().0.stage, 35);
        assert_eq!(batch.poll().0.stage, 70);
        while !batch.active[0].handle.is_finished() {
            thread::yield_now();
        }
        assert_eq!(batch.poll().0.stage, 100);
        assert!(batch.take_next().is_none());
        assert_eq!(batch.poll().0.stage, -1);
        assert_eq!(batch.groups[0].pending.len(), 2);
    }
}
