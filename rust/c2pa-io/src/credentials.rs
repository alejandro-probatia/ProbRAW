//! Present credential failures consistently at the CLI and Qt boundaries.
//! The signing implementation never falls back to another key on error.
use openssl::pkey::{Id, PKey};
use serde_json::Value;
use std::{fs, io, path::Path};
use zeroize::Zeroizing;

const FRAMING: &str = "Unable to load PEM file. See https://cryptography.io/en/latest/faq/#why-can-t-i-import-my-pem-file for more details. MalformedFraming";

fn diagnostic(error: &str) -> Option<String> {
    if let Some(message) = error.strip_prefix("FileNotFoundError: ") {
        return Some(message.to_owned());
    }
    let obj: Value = serde_json::from_str(error).ok()?;
    Some(obj["$error"]["message"].as_str()?.to_owned())
}

pub(crate) fn file_error(path: &Path, error: io::Error) -> String {
    let fallback = error.to_string();
    diagnostic(&qa_rs::port::os_error(path, error)).unwrap_or(fallback)
}

fn public_error(path: &Path, wrong_type: &str) -> Option<String> {
    let bytes = match fs::read(path) {
        Ok(buf) => buf,
        Err(error) => return Some(file_error(path, error)),
    };
    match PKey::public_key_from_pem(&bytes) {
        Ok(key) if key.id() != Id::ED25519 => Some(wrong_type.into()),
        Err(_) if !framed(&bytes) => Some(FRAMING.into()),
        _ => None,
    }
}

fn contains(bytes: &[u8], tag: &[u8]) -> bool {
    bytes.windows(tag.len()).any(|part| part == tag)
}

fn framed(bytes: &[u8]) -> bool {
    contains(bytes, b"-----BEGIN ") && contains(bytes, b"-----END ")
}

/// Called only after ensure_local failed. Never recreate an incomplete identity.
pub fn local_proof_error(base: &Path, error: String) -> String {
    if let Some(message) = diagnostic(&error) {
        return message;
    }
    let secret = base.join("probraw-proof-private.pem");
    let public = base.join("probraw-proof-public.pem");
    if base.is_symlink() || secret.is_symlink() || public.is_symlink() {
        return error;
    }
    match (secret.exists(), public.exists()) {
        (true, false) => format!("Ya existe la clave: {}", secret.display()),
        (false, true) => format!("Ya existe la clave: {}", public.display()),
        (true, true) => public_error(
            &public,
            "La identidad local Proof no usa clave publica Ed25519",
        )
        .unwrap_or(error),
        _ => error,
    }
}

/// Recover only known credential diagnostics from the Proof adapter.
/// Unknown failures elsewhere in the export keep their original handling.
pub fn proof_error(
    private: &Path,
    public: Option<&Path>,
    passphrase: Option<&str>,
    error: &str,
) -> Option<String> {
    if let Some(message) = diagnostic(error) {
        return Some(message);
    }
    if error != "Unsupported Proof representation" {
        return None;
    }
    let bytes = Zeroizing::new(fs::read(private).ok()?);
    let encrypted = contains(&bytes, b"-----BEGIN ENCRYPTED PRIVATE KEY-----")
        || contains(&bytes, b"Proc-Type: 4,ENCRYPTED");
    let password = passphrase.unwrap_or_default().as_bytes();
    if encrypted && password.is_empty() {
        return Some("Password was not given but private key is encrypted".into());
    }
    // Never allow OpenSSL to prompt on the terminal, including on malformed input.
    let key = PKey::private_key_from_pem_callback(&bytes, |buf| {
        if password.len() > buf.len() {
            return Ok(0);
        }
        buf[..password.len()].copy_from_slice(password);
        Ok(password.len())
    });
    match key {
        Err(_) if !framed(&bytes) => Some(FRAMING.into()),
        Err(_) if encrypted => Some("Incorrect password, could not decrypt key".into()),
        Err(_) => None,
        Ok(_) if !encrypted && !password.is_empty() => {
            Some("Password was given but private key is not encrypted.".into())
        }
        Ok(k) if k.id() != Id::ED25519 => {
            Some("ProbRAW Proof requiere clave privada Ed25519".into())
        }
        Ok(_) => public_error(public?, "ProbRAW Proof requiere clave publica Ed25519"),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn incomplete_identity_remains_untouched() {
        let dir = tempfile::tempdir().unwrap();
        let file = dir.path().join("probraw-proof-public.pem");
        fs::write(&file, b"test").unwrap();
        assert_eq!(
            local_proof_error(dir.path(), "other".into()),
            format!("Ya existe la clave: {}", file.display())
        );
        assert_eq!(fs::read(&file).unwrap(), b"test");
        assert_eq!(dir.path().read_dir().unwrap().count(), 1);
    }
    #[test]
    fn unknown_errors_and_secret_bytes_do_not_escape() {
        let dir = tempfile::tempdir().unwrap();
        let file = dir.path().join("invalid");
        fs::write(&file, [0xff, 0x11]).unwrap();
        assert_eq!(proof_error(&file, None, None, "other"), None);
        assert_eq!(
            proof_error(
                &file,
                None,
                Some("secret"),
                "Unsupported Proof representation"
            )
            .as_deref(),
            Some(FRAMING)
        );
    }
}
