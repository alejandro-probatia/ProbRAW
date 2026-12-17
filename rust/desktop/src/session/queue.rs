//! Queue transitions are scoped to one run. Indices stay stable through the
//! last worker completion so a failure never removes the next source.
use super::{Result, Session};
use serde_json::json;

impl Session {
    pub fn prepare_rows(
        &mut self,
        rows: Vec<i32>,
        changes: &str,
    ) -> Result<Vec<Vec<super::development::Row>>> {
        let mut data = self.merge_controls(changes)?;
        let mut selected = std::collections::BTreeSet::new();
        for &row in &rows {
            let item = data["queue"]
                .get_mut(row as usize)
                .ok_or("Fila fuera de la cola")?;
            if !selected.insert(row) {
                return Err("Fila duplicada en la cola".into());
            }
            let source = self
                .root
                .join(item["source"].as_str().ok_or("Falta archivo de origen")?);
            let format = source
                .extension()
                .and_then(|s| s.to_str())
                .unwrap_or_default()
                .to_ascii_lowercase();
            let valid = source.is_file()
                && (crate::photo::is_raw(&source)
                    || matches!(format.as_str(), "png" | "tif" | "tiff" | "jpeg" | "jpg"));
            item["status"] = json!(if valid { "pending" } else { "error" });
            item["output_tiff"] = json!("");
            item["message"] = json!(if valid {
                ""
            } else {
                "Archivo no encontrado o extensión incompatible"
            });
        }
        // Resolve every profile before persisting a new queue state. A bad
        // recipe must not clear results from an earlier run.
        let groups = self
            .groups(&rows, &data)
            .map_err(|error| format!("Perfil de ajuste no válido\n{error}"))?;
        self.persist(data)?;
        Ok(groups)
    }

    pub fn finish_queue(
        &mut self,
        rows: Vec<i32>,
        cancelled: bool,
    ) -> Result<crate::ffi::BatchResult> {
        let mut data = self.data.clone();
        let queue = data["queue"]
            .as_array_mut()
            .ok_or("Cola de sesión no válida")?;
        let mut processed = std::collections::BTreeSet::new();
        let mut retire = Vec::new();
        let (mut failed, mut pending) = (0, 0);
        // Include preflight failures, even though they never got a worker.
        // Only count the submitted rows, before removing completed entries.
        for row in rows {
            let index = row as usize;
            let entry = queue.get(index).ok_or("Fila fuera de la cola")?;
            if !processed.insert(index) {
                return Err("Fila duplicada en la cola".into());
            }
            match entry["status"].as_str() {
                Some("done") => {
                    if entry["output_tiff"].as_str().is_none_or(str::is_empty) {
                        return Err("Falta el TIFF de salida".into());
                    }
                    retire.push(index);
                }
                Some("error") => failed += 1,
                Some("pending") if cancelled => pending += 1,
                _ => return Err("La cola contiene tareas sin terminar".into()),
            }
        }
        let written = retire.len();
        if written > 0 {
            retire.sort_unstable();
            for row in retire.into_iter().rev() {
                queue.remove(row);
            }
        }
        self.finish_run(data, written > 0)?;
        Ok(crate::ffi::BatchResult::from_counts(
            self.summary(),
            written,
            failed,
            pending,
            cancelled,
        ))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;
    fn setup() -> (tempfile::TempDir, Session) {
        let dir = tempfile::tempdir().unwrap();
        let mut s = Session::open(dir.path(), true).unwrap();
        let mut sources = vec![];
        for name in ["una.PNG", "dos.tif", "tres.NeF", "cuatro.txt", "cinco.jpeg"] {
            let path = dir.path().join("01_ORG").join(name);
            fs::write(&path, b"fixture").unwrap();
            sources.push(path.to_str().unwrap().to_owned());
        }
        s.edit_queue("add", sources, vec![], "{}").unwrap();
        (dir, s)
    }
    #[test]
    fn only_completed_rows_are_retired_on_cancel_or_failure() {
        let (dir, mut s) = setup();
        s.finish_row(4, "anterior.tiff", "").unwrap();
        s.prepare_rows(vec![0, 1, 2, 3], "{}").unwrap();
        s.finish_row(0, "una.tiff", "").unwrap();
        s.finish_row(1, "", "fallo").unwrap();
        let result = s.finish_queue(vec![0, 1, 2], true).unwrap();
        assert_eq!(result.status, "Cancelado");
        assert_eq!(result.detail, "1 TIFF · 1 error · 1 pendiente");
        assert_eq!(result.payload, s.summary());
        let saved = Session::open(dir.path(), false).unwrap();
        let q = &saved.data["queue"];
        assert_eq!(q.as_array().unwrap().len(), 4);
        assert_eq!(q[0]["message"], "fallo");
        assert_eq!(q[1]["status"], "pending");
        assert_eq!(
            q[2]["message"],
            "Archivo no encontrado o extensión incompatible"
        );
        assert_eq!(q[3]["output_tiff"], "anterior.tiff");
    }
    #[test]
    fn monitor_counts_validation_errors_and_worker_failures_in_one_run() {
        let (_dir, mut s) = setup();
        s.prepare_rows(vec![0, 1, 3], "{}").unwrap();
        s.finish_row(0, "ok.tiff", "").unwrap();
        s.finish_row(1, "", "Error de lectura").unwrap();
        let result = s.finish_queue(vec![3, 0, 1], false).unwrap();
        assert_eq!(result.status, "Con errores");
        assert_eq!(result.detail, "1 TIFF · 2 errores");
        assert_eq!(result.payload, s.summary());
        let retry = s.finish_queue(vec![0, 2], false).unwrap();
        assert_eq!(retry.status, "Error");
        assert_eq!(retry.detail, "0 TIFF · 2 errores");
        assert_eq!(s.data["queue"].as_array().unwrap().len(), 4);
    }

    #[test]
    fn monitor_never_reports_incomplete_or_repeated_rows_as_a_success() {
        let (_dir, mut s) = setup();
        s.prepare_rows(vec![0, 1], "{}").unwrap();
        s.finish_row(0, "one.tiff", "").unwrap();
        let before = fs::read(&s.path).unwrap();
        assert!(s.finish_queue(vec![0, 1], false).is_err());
        assert!(s.finish_queue(vec![0, 0], false).is_err());
        assert_eq!(fs::read(&s.path).unwrap(), before);
        s.finish_row(1, "two.tiff", "").unwrap();
        let finished = s.finish_queue(vec![1, 0], false).unwrap();
        assert_eq!(finished.status, "Completado");
        assert_eq!(finished.detail, "OK");
    }

    #[test]
    fn monitor_includes_rejected_inputs_when_cancelled_before_start() {
        let (_dir, mut s) = setup();
        s.prepare_rows(vec![0, 1, 3], "{}").unwrap();
        let report = s.finish_queue(vec![0, 1, 3], true).unwrap();
        assert_eq!(report.status, "Cancelado");
        assert_eq!(report.detail, "0 TIFF · 1 error · 2 pendientes");
        let invalid = s.finish_queue(vec![3], false).unwrap();
        assert_eq!(invalid.status, "Error");
        assert_eq!(invalid.detail, "0 TIFF · 1 error");
    }

    #[test]
    fn missing_file_can_be_repaired_and_retried() {
        let (dir, mut s) = setup();
        let source = dir.path().join("01_ORG/tres.NeF");
        let moved = dir.path().join("tres.bak");
        fs::rename(&source, &moved).unwrap();
        s.prepare_rows(vec![2], "{}").unwrap();
        assert_eq!(s.data["queue"][2]["status"], "error");
        fs::rename(&moved, &source).unwrap();
        s.prepare_rows(vec![2], "{}").unwrap();
        let q = &s.data["queue"][2];
        assert_eq!(q["status"], "pending");
        assert_eq!(q["message"], "");
        assert!(q.get("progress").is_none());
    }
    #[test]
    fn queue_completion_requires_current_snapshot_and_valid_indices() {
        let (dir, mut s) = setup();
        assert!(s.prepare_rows(vec![0, 0], "{}").is_err());
        assert!(s.prepare_rows(vec![1, -1], "{}").is_err());
        s.prepare_rows(vec![0], "{}").unwrap();
        s.finish_row(0, "una.tiff", "").unwrap();
        assert!(s.finish_queue(vec![0, 9], false).is_err());
        let mut second = Session::open(dir.path(), false).unwrap();
        second.edit_queue("remove", vec![], vec![3], "{}").unwrap();
        let bytes = fs::read(&s.path).unwrap();
        assert!(s.finish_queue(vec![0], false).is_err());
        assert_eq!(fs::read(&s.path).unwrap(), bytes);
        assert_eq!(s.data["queue"].as_array().unwrap().len(), 5);
    }
}
