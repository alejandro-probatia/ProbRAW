//! A worker can publish a TIFF before the UI saves its row. Bind the signed
//! pair to this particular run, never just to the name of an existing TIFF.
use super::{Result, Session, inside, read_json};
use serde_json::{Value, json};
use std::fs;
use std::path::{Path, PathBuf};

const KEY: &str = "probraw_queue_checkpoint";
const PREFIX: &str = ".probraw-lote-";
const SCHEMA: &str = "org.probatia.probraw.queue-receipt.v1";

pub(crate) struct Journal {
    directory: PathBuf,
    profiles: Vec<Value>,
}

pub(crate) struct Ticket {
    pub path: PathBuf,
    profile: Value,
}

impl Journal {
    pub fn ticket(&self, index: i32) -> Result<Ticket> {
        let profile = self
            .profiles
            .get(index as usize)
            .ok_or("Fila de lote no válida")?;
        Ok(Ticket {
            path: self.directory.join(format!("{index}.json")),
            profile: profile.clone(),
        })
    }
}

impl Ticket {
    pub fn encode(&self, entry: &Value) -> Result<Vec<u8>> {
        let dir = self
            .path
            .parent()
            .ok_or("Falta el directorio de recuperación")?;
        if dir.is_symlink() || !dir.is_dir() {
            return Err("Directorio de recuperación no válido".into());
        }
        let record = json!({
            "schema": SCHEMA, "run": dir.file_name().and_then(|s| s.to_str()),
            "row": self.path.file_stem().and_then(|s| s.to_str()),
            "source": entry["source_raw"], "profile": self.profile,
            "tiff": entry["output_tiff"], "proof": entry["proof_sha256"]
        });
        serde_json::to_vec(&record).map_err(|e| e.to_string())
    }
}

fn read_record(dir: &Path, index: usize) -> Option<Value> {
    let path = dir.join(format!("{index}.json"));
    if dir.is_symlink() || path.is_symlink() || fs::metadata(&path).ok()?.len() > 262144 {
        return None;
    }
    let record: Value = serde_json::from_slice(&fs::read(&path).ok()?).ok()?;
    (record["schema"] == SCHEMA
        && record["row"].as_str()? == path.file_stem()?.to_str()?
        && record["run"].as_str()? == dir.file_name()?.to_str()?)
    .then_some(record)
}

pub(super) fn clean(dir: &Path, count: usize) {
    // Never delete the tree. Leave unrelated or unrecognised files intact.
    if dir.is_symlink() {
        return;
    }
    for i in 0..count {
        if read_record(dir, i).is_some() {
            let _ = fs::remove_file(dir.join(format!("{i}.json")));
        }
    }
    let _ = fs::remove_dir(dir);
}

fn raw_history(root: &Path, source: &Path, target: &Path, proof: &Path) -> bool {
    if !crate::photo::is_raw(source) {
        return true;
    }
    let mut name = source.as_os_str().to_owned();
    name.push(".probraw.json");
    let path = PathBuf::from(name);
    !path.is_symlink()
        && read_json(&path).is_ok_and(|value| {
            value["outputs"].as_array().is_some_and(|outputs| {
                outputs.iter().any(|entry| {
                    entry["tiff_path"]
                        .as_str()
                        .is_some_and(|p| root.join(p) == target)
                        && entry["proof_path"]
                            .as_str()
                            .is_some_and(|p| root.join(p) == proof)
                })
            })
        })
}

fn verified(root: &Path, row: &Value, record: Option<&Value>) -> Option<bool> {
    let source = root.join(row["source"].as_str()?);
    let output = if let Some(record) = record {
        if record["profile"] != row["development_profile_id"]
            || Path::new(record["source"].as_str()?) != source
        {
            return None;
        }
        PathBuf::from(record["tiff"].as_str()?)
    } else if row["status"] == "done" {
        root.join(row["output_tiff"].as_str()?)
    } else {
        return None;
    };
    let proof = crate::delivery::proof_path(&output);
    if !output.is_absolute()
        || [&source, &output, &proof]
            .iter()
            .any(|path| path.is_symlink() || !path.is_file())
    {
        return Some(false);
    }
    if let Some(record) = record
        && core_rs::port::sha256_file(&proof).ok().as_deref() != Some(record["proof"].as_str()?)
    {
        return Some(false);
    }
    let result = proof_rs::port::verify_probraw_proof(
        proof.clone(),
        Some(output.clone()),
        Some(source.clone()),
        None,
    );
    Some(result.is_ok_and(|doc| {
        let subject = &doc["proof"]["subject"];
        doc["status"] == "ok"
            && subject["source_raw"]["basename"].as_str()
                == source.file_name().and_then(|x| x.to_str())
            && subject["output_tiff"]["basename"].as_str()
                == output.file_name().and_then(|x| x.to_str())
            && raw_history(root, &source, &output, &proof)
    }))
}

impl Session {
    pub(crate) fn begin_queue(&mut self) -> Result<Journal> {
        let parent = self.path.parent().ok_or("No hay carpeta de sesión")?;
        inside(&self.root, parent)?;
        let dir = tempfile::Builder::new()
            .prefix(PREFIX)
            .rand_bytes(18)
            .tempdir_in(parent)
            .map_err(|e| format!("No se pudo preparar la recuperación de la cola · {e}"))?;
        let profiles = self.data["queue"]
            .as_array()
            .ok_or("Cola no válida")?
            .iter()
            .map(|r| r["development_profile_id"].clone())
            .collect();
        let mut data = self.data.clone();
        data[KEY] = json!(dir.path().file_name().and_then(|name| name.to_str()));
        self.persist(data)?;
        Ok(Journal {
            directory: dir.keep(),
            profiles,
        })
    }

    fn journal_dir(&self) -> Option<PathBuf> {
        let name = self.data[KEY].as_str()?;
        let id = name.strip_prefix(PREFIX)?;
        if id.len() != 18 || !id.bytes().all(|b| b.is_ascii_alphanumeric()) {
            return None;
        }
        let dir = self.path.parent()?.join(name);
        inside(&self.root, &dir).ok()?;
        Some(dir)
    }

    pub(super) fn finish_run(&mut self, mut data: Value, written: bool) -> Result<()> {
        let dir = self.journal_dir();
        let count = self.data["queue"].as_array().map_or(0, Vec::len);
        let active = data
            .as_object_mut()
            .ok_or("Sesión no válida")?
            .shift_remove(KEY)
            .is_some();
        if active || written {
            self.persist(data)?;
            if let Some(dir) = dir {
                clean(&dir, count);
            }
        }
        Ok(())
    }

    pub(super) fn load_run(&mut self, raw: &Value) {
        if let Some(key) = raw.get(KEY) {
            self.data[KEY] = key.clone();
        }
        self.reconcile();
    }

    pub(crate) fn recover_after_error(&mut self) -> String {
        if self.data.get(KEY).is_none() {
            return String::new();
        }
        self.reconcile();
        self.opened()
    }

    fn reconcile(&mut self) {
        let dir = self.journal_dir();
        if let Some(data) = self.data.as_object_mut() {
            data.shift_remove(KEY);
        }
        let Some(queue) = self.data["queue"].as_array_mut() else {
            return;
        };
        let mut retired = 0;
        let mut uncertain = 0;
        let count = queue.len();
        if let Some(dir) = &dir {
            self.cleanup = Some((dir.clone(), count));
        }
        let mut index = 0;
        queue.retain_mut(|row| {
            let receipt = dir.as_ref().and_then(|d| read_record(d, index));
            index += 1;
            let decision = if dir.is_some() && receipt.is_none() {
                None
            } else {
                verified(&self.root, row, receipt.as_ref())
            };
            if decision == Some(true) {
                retired += 1;
                return false;
            }
            if receipt.is_some() || (dir.is_some() && row["status"] == "done") {
                row["status"] = json!("error");
                row["message"] = json!(
                    "No se pudo verificar la entrega. Revise el TIFF y su firma antes de repetir."
                );
                uncertain += 1;
            }
            true
        });
        if dir.is_some() || retired > 0 {
            self.recovery = format!(
                "Cola recuperada · TIFF verificados: {retired} · Filas restantes: {}",
                queue.len()
            );
            if uncertain > 0 {
                self.recovery
                    .push_str(&format!(" · Sin verificar: {uncertain}"));
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn setup() -> (tempfile::TempDir, Session) {
        let temp = tempfile::tempdir().unwrap();
        let mut session = Session::open(temp.path(), true).unwrap();
        let a = temp.path().join("01_ORG").join("cámara.tiff");
        fs::write(&a, b"control").unwrap();
        session
            .edit_queue("add", vec![a.to_string_lossy().into_owned()], vec![], "{}")
            .unwrap();
        (temp, session)
    }

    #[test]
    fn cancelled_run_leaves_no_marker_or_directory() {
        let (temp, mut s) = setup();
        let before = s.data["queue"].clone();
        let journal = s.begin_queue().unwrap();
        assert_eq!(s.journal_dir().unwrap(), journal.directory);
        assert!(journal.ticket(1).is_err());
        assert!(journal.ticket(-1).is_err());
        let reply = s.finish_queue(vec![0], true).unwrap();
        assert_eq!(reply.detail, "0 TIFF · 0 errores · 1 pendiente");
        assert!(!journal.directory.exists());
        assert!(read_json(&s.path).unwrap().get(KEY).is_none());
        let reopened = Session::open(temp.path(), false).unwrap();
        assert_eq!(reopened.data["queue"], before);
        assert!(reopened.recovery.is_empty());
    }

    #[test]
    fn missing_delivery_stays_visible_and_cleanup_waits_for_a_successful_save() {
        let (temp, mut s) = setup();
        let job = s.begin_queue().unwrap();
        let ticket = job.ticket(0).unwrap();
        let output = temp.path().join("02_DRV/resultado.tiff");
        let entry = json!({"source_raw":s.data["queue"][0]["source"],
            "output_tiff":output, "proof_sha256":"a".repeat(64)});
        fs::write(&ticket.path, ticket.encode(&entry).unwrap()).unwrap();
        let notes = job.directory.join("otro.txt");
        fs::write(&notes, b"private").unwrap();
        let saved = fs::read(&s.path).unwrap();
        let mut opened = Session::open(temp.path(), false).unwrap();
        assert_eq!(opened.data["queue"][0]["status"], "error");
        assert!(opened.recovery.ends_with("Sin verificar: 1"));
        assert_eq!(fs::read(&s.path).unwrap(), saved);
        assert!(ticket.path.exists());
        fs::write(&s.path, [saved.as_slice(), b"\n"].concat()).unwrap();
        assert!(opened.persist(opened.data.clone()).is_err());
        assert!(ticket.path.exists());
        let mut next = Session::open(temp.path(), false).unwrap();
        next.persist(next.data.clone()).unwrap();
        assert!(!ticket.path.exists());
        assert_eq!(fs::read(notes).unwrap(), b"private");
        assert!(read_json(&s.path).unwrap().get(KEY).is_none());
    }

    #[test]
    fn foreign_and_invalid_records_never_retire_a_row() {
        let (temp, mut s) = setup();
        let journal = s.begin_queue().unwrap();
        let ticket = journal.ticket(0).unwrap();
        for bytes in [b"not json".as_slice(), br#"{"schema":"n/a","row":"0"}"#] {
            fs::write(&ticket.path, bytes).unwrap();
            let recovered = Session::open(temp.path(), false).unwrap();
            assert_eq!(recovered.data["queue"], s.data["queue"]);
            assert!(read_record(&journal.directory, 0).is_none());
        }
        let mut recovered = Session::open(temp.path(), false).unwrap();
        recovered.persist(recovered.data.clone()).unwrap();
        assert!(ticket.path.is_file());
    }

    #[test]
    fn journal_name_is_a_single_private_component() {
        let (_temp, mut s) = setup();
        for key in [
            "../pruebas",
            ".probraw-lote-../un/directorio",
            ".probraw-lote-abcdefghijklm/nopq",
            ".probraw-lote-123",
            "",
        ] {
            s.data[KEY] = json!(key);
            assert!(s.journal_dir().is_none());
        }
    }

    #[test]
    fn raw_requires_matching_tiff_and_proof_in_the_sidecar() {
        let t = tempfile::tempdir().unwrap();
        let root = t.path();
        let original = root.join("toma.dng");
        let delivered = root.join("final.tiff");
        let proof = crate::delivery::proof_path(&delivered);
        let sidecar = root.join("toma.dng.probraw.json");
        assert!(!raw_history(root, &original, &delivered, &proof));
        let mut data = json!({"outputs":[{"tiff_path":"final.tiff", "proof_path":"otro.json"}]});
        fs::write(&sidecar, data.to_string()).unwrap();
        assert!(!raw_history(root, &original, &delivered, &proof));
        data["outputs"][0]["proof_path"] = json!("final.tiff.probraw.proof.json");
        fs::write(&sidecar, data.to_string()).unwrap();
        assert!(raw_history(root, &original, &delivered, &proof));
    }
}
