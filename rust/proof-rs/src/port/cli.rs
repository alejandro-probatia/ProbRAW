use super::{UNHANDLED, errors::os_error, identity, normalized, verify_probraw_proof};
use json_rs::{dump, dump_unicode};
use serde_json::{Value, json};
use std::ffi::OsString;
use std::fs;
use std::io::Write;
use std::path::{Path, PathBuf};

const EOL: &str = if cfg!(windows) { "\r\n" } else { "\n" };

pub(super) fn read(path: &Path) -> Result<Value, String> {
    let data = fs::read_to_string(path).map_err(|e| os_error(path, e))?;
    // JSON integers outside serde's native range and negative integer zero
    // would be rewritten as floats, changing the signed bytes.
    for token in data.split([' ', '\n', '\r', '\t', ',', ':', '[', ']', '{', '}']) {
        if token == "-0"
            || (token.len() >= 19
                && token
                    .trim_start_matches('-')
                    .bytes()
                    .all(|b| b.is_ascii_digit())
                && token.parse::<i64>().is_err()
                && token.parse::<u64>().is_err())
        {
            return Err(UNHANDLED.into());
        }
    }
    serde_json::from_str(&data).map_err(|_| UNHANDLED.into())
}

fn optional_path(value: &str) -> Option<PathBuf> {
    (!value.is_empty()).then(|| normalized(Path::new(value)))
}

fn error(msg: &str) -> Option<u8> {
    if msg == UNHANDLED {
        return None;
    }
    if let Ok(data) = serde_json::from_str::<Value>(msg) {
        eprint!("ERROR: {}{EOL}", data["$error"]["message"].as_str()?);
    } else {
        eprint!("ERROR: {}{EOL}", msg.split_once(": ")?.1);
    }
    Some(2)
}

fn write_file(path: &Path, body: &[u8], overwrite: bool, private: bool) -> std::io::Result<()> {
    let mut options = fs::OpenOptions::new();
    options
        .write(true)
        .create(true)
        .truncate(true)
        .create_new(!overwrite);
    #[cfg(unix)]
    if private {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o600);
    }
    let mut file = options.open(path)?;
    #[cfg(unix)]
    if private {
        use std::os::unix::fs::PermissionsExt;
        let _ = file.set_permissions(fs::Permissions::from_mode(0o600));
    }
    #[cfg(not(unix))]
    let _ = private;
    file.write_all(body)
}

fn save(
    private: &Path,
    public: &Path,
    keys: &identity::Identity,
    overwrite: bool,
) -> Result<(), String> {
    for path in [private, public] {
        if let Some(parent) = path.parent() {
            fs::create_dir_all(parent).map_err(|e| os_error(parent, e))?;
        }
    }
    write_file(private, keys.private_pem.as_bytes(), overwrite, true)
        .map_err(|e| os_error(private, e))?;
    write_file(public, keys.public_pem.as_bytes(), overwrite, false)
        .map_err(|e| os_error(public, e))
}

/// Reuse the Ed25519 identity shared with the reference. Never overwrite
/// a partial key pair, an existing file, or a link.
pub fn ensure_local(base: &Path) -> Result<(PathBuf, PathBuf), String> {
    use ed25519_dalek::{VerifyingKey, pkcs8::DecodePublicKey};
    let (secret, public, generated) = create_local(base, "")?;
    if generated.is_none() {
        let pem = fs::read_to_string(&public).map_err(|e| os_error(&public, e))?;
        VerifyingKey::from_public_key_pem(&pem).map_err(|_| UNHANDLED)?;
    }
    Ok((secret, public))
}

/// Generate a local identity only when both paths are free. The fingerprint
/// is returned only for new keys. Reusing an identity never re-encrypts it.
pub fn create_local(
    base: &Path,
    passphrase: &str,
) -> Result<(PathBuf, PathBuf, Option<String>), String> {
    let secret = base.join("probraw-proof-private.pem");
    let public = base.join("probraw-proof-public.pem");
    if base.is_symlink() || secret.is_symlink() || public.is_symlink() {
        return Err(UNHANDLED.into());
    }
    if secret.is_file() && public.is_file() {
        return Ok((secret, public, None));
    }
    if secret.exists() || public.exists() {
        return Err(UNHANDLED.into());
    }
    if passphrase.len() > 1023 {
        return Err("Passwords longer than 1023 bytes are not supported by this backend".into());
    }
    let keys = identity::generate(Some(passphrase))?;
    save(&secret, &public, &keys, false)?;
    Ok((secret, public, Some(keys.public_sha256)))
}

fn keygen(
    private: PathBuf,
    public: Option<PathBuf>,
    passphrase: Option<&str>,
    overwrite: bool,
) -> Option<u8> {
    // Path.with_suffix changed for trailing periods across Python releases.
    if public.is_none()
        && private
            .file_name()
            .is_none_or(|s| s.to_string_lossy().ends_with('.'))
    {
        return None;
    }
    let public = public.unwrap_or_else(|| private.with_extension("pub.pem"));
    if !overwrite {
        for path in [&private, &public] {
            if path.exists() {
                eprint!("ERROR: Ya existe la clave: {}{EOL}", path.display());
                return Some(2);
            }
        }
    }
    if private.is_symlink() || public.is_symlink() {
        return None;
    }
    // Leave ambiguous targets to the original before creating directories.
    let private_abs = std::path::absolute(&private).ok()?;
    let public_abs = std::path::absolute(&public).ok()?;
    if private_abs == public_abs
        || (cfg!(windows)
            && private_abs.to_string_lossy().to_lowercase()
                == public_abs.to_string_lossy().to_lowercase())
        || [&private, &public].iter().any(|path| {
            path.components().any(|c| {
                c == std::path::Component::ParentDir
                    || (cfg!(windows) && c.as_os_str().to_string_lossy().ends_with([' ', '.']))
            })
        })
    {
        return None;
    }
    #[cfg(unix)]
    if let (Ok(a), Ok(b)) = (private.metadata(), public.metadata()) {
        use std::os::unix::fs::MetadataExt;
        if a.dev() == b.dev() && a.ino() == b.ino() {
            return None;
        }
    }
    if passphrase.is_some_and(|p| p.len() > 1023) {
        return error(
            "ValueError: Passwords longer than 1023 bytes are not supported by this backend",
        );
    }
    let keys = identity::generate(passphrase).ok()?;
    // Never delegate once either file or directory may have been written.
    if let Err(msg) = save(&private, &public, &keys, overwrite) {
        return error(&msg).or_else(|| {
            eprint!("ERROR: {}{EOL}", private.display());
            Some(2)
        });
    }
    let body = dump(&json!({"private_key":private,"public_key":public,
                            "public_key_sha256":keys.public_sha256,"algorithm":"Ed25519"}));
    print!("{body}{EOL}");
    Some(0)
}

/// Handle native Proof subcommands. Arguments exclude the subcommand name.
/// Unknown argument forms are left to argparse before performing any writes.
pub fn run(command: &str, args: &[OsString]) -> Option<u8> {
    let generate = match command {
        "proof-keygen" => true,
        "verify-proof" => false,
        _ => return None,
    };
    let (mut private, mut public, mut tiff, mut raw, mut proof, mut passphrase) =
        (None, None, None, None, None, None);
    let mut overwrite = false;
    let mut options = true;
    let mut iter = args.iter();
    while let Some(arg) = iter.next() {
        let s = arg.to_str()?;
        if options && s == "--" {
            if generate {
                return None;
            }
            options = false;
        } else if options && s.starts_with('-') && s != "-" {
            if generate && s == "--overwrite" {
                overwrite = true;
                continue;
            }
            let (name, value) = if let Some(parts) = s.split_once('=') {
                parts
            } else {
                let v = iter.next()?.to_str()?;
                if v.starts_with('-') && v != "-" {
                    return None;
                }
                (s, v)
            };
            match name {
                "--private-key" if generate => private = Some(normalized(Path::new(value))),
                "--public-key" => public = optional_path(value),
                "--passphrase" if generate => passphrase = Some(value),
                "--tiff" if !generate => tiff = optional_path(value),
                "--raw" if !generate => raw = optional_path(value),
                _ => return None,
            }
        } else if !generate && proof.is_none() {
            proof = Some(normalized(Path::new(s)));
        } else {
            return None;
        }
    }
    if generate {
        return keygen(private?, public, passphrase, overwrite);
    }
    match verify_probraw_proof(proof?, tiff, raw, public) {
        Ok(value) => {
            print!("{}{EOL}", dump_unicode(&value));
            Some(if value["status"] == "ok" { 0 } else { 2 })
        }
        Err(msg) => error(&msg),
    }
}
