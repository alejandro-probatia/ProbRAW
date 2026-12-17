use super::UNHANDLED;
use serde_json::json;
use std::io::ErrorKind;
use std::path::Path;
pub(super) fn os_error(path: &Path, e: std::io::Error) -> String {
    let (class, errno, reason) = match e.kind() {
        ErrorKind::NotFound => ("FileNotFoundError", 2, "No such file or directory"),
        ErrorKind::PermissionDenied if cfg!(windows) && path == Path::new("\\") => {
            ("FileNotFoundError", 2, "No such file or directory")
        }
        ErrorKind::PermissionDenied => ("PermissionError", 13, "Permission denied"),
        ErrorKind::IsADirectory => ("IsADirectoryError", 21, "Is a directory"),
        ErrorKind::AlreadyExists => ("FileExistsError", 17, "File exists"),
        ErrorKind::NotADirectory => ("NotADirectoryError", 20, "Not a directory"),
        _ => return UNHANDLED.into(),
    };
    let name = path.to_string_lossy();
    let q = if name.contains('\'') && !name.contains('"') {
        '"'
    } else {
        '\''
    };
    let repr = name
        .replace('\\', "\\\\")
        .replace(q, &format!("\\{q}"))
        .replace('\n', "\\n")
        .replace('\r', "\\r")
        .replace('\t', "\\t");
    let message = format!("[Errno {errno}] {reason}: {q}{repr}{q}");
    json!({"$error":{"type":class,"message":message,"args":[errno,reason],"filename":name}})
        .to_string()
}
