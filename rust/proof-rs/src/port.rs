//! Verify ProbRAW Proof signatures. The signed message is Python's compact
//! sorted JSON, not RFC 8785. The displayed proof keeps its input key order.
#![forbid(unsafe_code)]

mod cli;
mod errors;
pub mod export;
mod identity;
pub use cli::{create_local, ensure_local, run};

use base64::Engine;
use ed25519_dalek::{
    Signature, VerifyingKey,
    pkcs8::{DecodePublicKey, EncodePublicKey},
};
use probraw_canonical::{compact, truthy};
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::fs;
use std::io::Read;
use std::path::{Component, Path, PathBuf};

const UNHANDLED: &str = "Unsupported Proof representation";

fn normalized(path: &Path) -> PathBuf {
    let path: PathBuf = path
        .components()
        .filter(|c| *c != Component::CurDir)
        .collect();
    if path.as_os_str().is_empty() {
        ".".into()
    } else {
        path
    }
}

fn sidecar(output: &Path, label: &str) -> Result<PathBuf, String> {
    let path = normalized(output);
    if path.file_name().is_none()
        && !matches!(path.components().next_back(), Some(Component::ParentDir))
    {
        let cls = if cfg!(windows) {
            "WindowsPath"
        } else {
            "PosixPath"
        };
        let name = path.to_string_lossy().replace('\\', "/");
        return Err(format!("ValueError: {cls}('{name}') has an empty name"));
    }
    let mut name = path.into_os_string();
    name.push(format!(".{label}.proof.json"));
    Ok(name.into())
}

pub fn default_proof_sidecar_path(output_tiff: PathBuf) -> Result<PathBuf, String> {
    sidecar(&output_tiff, "probraw")
}

pub fn existing_proof_sidecar_path(output_tiff: PathBuf) -> Result<PathBuf, String> {
    let default = sidecar(&output_tiff, "probraw")?;
    if !default.exists() {
        for label in ["nexoraw", "iccraw"] {
            let legacy = sidecar(&output_tiff, label)?;
            if legacy.exists() {
                return Ok(legacy);
            }
        }
    }
    Ok(default)
}

fn sha256(bytes: &[u8]) -> String {
    hex::encode(Sha256::digest(bytes))
}

fn fingerprint(key: &VerifyingKey) -> Result<String, String> {
    let der = key.to_public_key_der().map_err(|_| UNHANDLED)?;
    Ok(sha256(der.as_bytes()))
}

fn canonical(value: &Value) -> String {
    compact(value, false)
}

fn settings_check(payload: &Value) -> Value {
    let process = &payload["process"];
    let Some(settings) = process["render_settings"].as_object() else {
        return json!({"ok":false,"reason":"render_settings_missing"});
    };
    let declared = &process["render_settings_sha256"];
    if !truthy(declared) {
        return json!({"ok":false,"reason":"render_settings_sha256_missing"});
    }
    let mut candidate = settings.clone();
    candidate.shift_remove("settings_sha256");
    let actual = sha256(canonical(&Value::Object(candidate)).as_bytes());
    json!({"ok":*declared == actual,"declared_sha256":declared,"actual_sha256":actual})
}

fn file_check(path: Option<PathBuf>, declared: &Value, label: &str) -> Result<Value, String> {
    let Some(path) = path else {
        return Ok(json!({"ok":true,"checked":false,"declared_sha256":declared}));
    };
    let path = normalized(&path);
    if !path.exists() {
        return Ok(
            json!({"ok":false,"checked":true,"reason":format!("{label}_missing"),"path":path}),
        );
    }
    let actual = file_sha256(&path)?;
    Ok(json!({"ok":*declared == actual,"checked":true,"path":path,
        "declared_sha256":declared,"actual_sha256":actual}))
}

fn file_sha256(path: &Path) -> Result<String, String> {
    let err = |e| errors::os_error(path, e);
    let mut file = fs::File::open(path).map_err(err)?;
    stream_sha256(&mut file, path)
}

fn stream_sha256(file: &mut fs::File, path: &Path) -> Result<String, String> {
    let err = |e| errors::os_error(path, e);
    let mut digest = Sha256::new();
    let mut buffer = vec![0_u8; 65536];
    loop {
        let n = file.read(&mut buffer).map_err(err)?;
        if n == 0 {
            break;
        }
        digest.update(&buffer[..n]);
    }
    Ok(hex::encode(digest.finalize()))
}

fn proof_error(reason: &str) -> String {
    format!("probraw.provenance.probraw_proof.ProbRawProofError: {reason}")
}

fn public_key(payload: &Value, path: Option<PathBuf>) -> Result<VerifyingKey, String> {
    let external = path.is_some();
    let pem = if let Some(path) = path {
        let path = normalized(&path);
        fs::read_to_string(&path).map_err(|e| errors::os_error(&path, e))?
    } else {
        let pem = &payload["signer"]["public_key_pem"];
        if !truthy(pem) {
            return Err(proof_error("El proof no contiene clave publica embebida"));
        }
        pem.as_str().ok_or(UNHANDLED)?.to_owned()
    };
    let key = VerifyingKey::from_public_key_pem(&pem).map_err(|_| key_error(&pem, external))?;
    if key.is_weak() {
        return Err(UNHANDLED.into());
    }
    Ok(key)
}

// Distinguish a public key of another algorithm from a missing PEM envelope.
// Only ed25519-dalek constructs a verifier. No other algorithm is tried.
fn key_error(pem: &str, external: bool) -> String {
    const BAD_PEM: &str = "ValueError: Unable to load PEM file. See https://cryptography.io/en/latest/faq/#why-can-t-i-import-my-pem-file for more details.";
    let wrong_type = || {
        proof_error(if external {
            "ProbRAW Proof requiere clave publica Ed25519"
        } else {
            "La clave publica embebida no es Ed25519"
        })
    };
    let text = pem.trim();
    let Ok((label, document)) = pkcs8::Document::from_pem(text) else {
        if !text.contains("-----BEGIN ") || !text.contains("-----END ") {
            return format!("{BAD_PEM} MalformedFraming");
        }
        return UNHANDLED.into();
    };
    if label != "PUBLIC KEY" {
        return if label == "RSA PUBLIC KEY" {
            wrong_type()
        } else {
            format!(
                "{BAD_PEM} Valid PEM but no BEGIN PUBLIC KEY/END PUBLIC KEY delimiters. Are you sure this is a public key?"
            )
        };
    }
    if let Ok(info) = pkcs8::SubjectPublicKeyInfoRef::try_from(document.as_bytes())
        && matches!(
            info.algorithm.oid.to_string().as_str(),
            "1.2.840.10045.2.1"
                | "1.2.840.113549.1.1.1"
                | "1.2.840.113549.1.1.10"
                | "1.2.840.10040.4.1"
                | "1.3.101.110"
                | "1.3.101.111"
                | "1.3.101.113"
        )
    {
        return wrong_type();
    }
    UNHANDLED.into()
}

fn decode_signature(data: &Value) -> Result<Vec<u8>, String> {
    use base64::engine::general_purpose::{GeneralPurpose, GeneralPurposeConfig};
    if !truthy(data) {
        return Ok(vec![]);
    }
    let encoded = data.as_str().ok_or(UNHANDLED)?;
    if !encoded.is_ascii() {
        return Err("ValueError: string argument should contain only ASCII characters".into());
    }
    // b64decode(validate=False) skips non-alphabet ASCII bytes and stops at
    // the first complete padded group. The resulting signature must still
    // be exactly 64 bytes and pass Ed25519 strict verification.
    let mut filtered = Vec::new();
    let mut padding = 0;
    for b in encoded.bytes() {
        if b.is_ascii_alphanumeric() || matches!(b, b'+' | b'/') {
            filtered.push(b);
            padding = 0;
        } else if b == b'=' && filtered.len() % 4 >= 2 {
            padding += 1;
            if filtered.len() % 4 + padding == 4 {
                filtered.resize(filtered.len() + padding, b'=');
                break;
            }
        }
    }
    match filtered.len() % 4 {
        1 => {
            return Err(format!(
                "binascii.Error: Invalid base64-encoded string: number of data characters ({}) cannot be 1 more than a multiple of 4",
                filtered.len()
            ));
        }
        2 | 3 => return Err("binascii.Error: Incorrect padding".into()),
        _ => (),
    }
    let engine = GeneralPurpose::new(
        &base64::alphabet::STANDARD,
        GeneralPurposeConfig::new().with_decode_allow_trailing_bits(true),
    );
    engine.decode(filtered).map_err(|_| UNHANDLED.into())
}

pub fn verify_probraw_proof(
    proof_path: PathBuf,
    output_tiff: Option<PathBuf>,
    source_raw: Option<PathBuf>,
    public_key_path: Option<PathBuf>,
) -> Result<Value, String> {
    let proof_path = normalized(&proof_path);
    let payload = cli::read(&proof_path)?;
    if !payload.is_object() {
        return Err(UNHANDLED.into());
    }
    let block = &payload["signature"];
    if !block.is_object() {
        return Err(proof_error("El proof no contiene bloque de firma"));
    }
    let signature = decode_signature(&block["value"])?;
    let mut unsigned = payload.clone();
    unsigned
        .as_object_mut()
        .ok_or(UNHANDLED)?
        .shift_remove("signature");
    let message = canonical(&unsigned);
    let hash = sha256(message.as_bytes());
    let declared = &block["signed_payload_sha256"];
    let key = public_key(&payload, public_key_path)?;
    let valid = Signature::from_slice(&signature)
        .is_ok_and(|sig| key.verify_strict(message.as_bytes(), &sig).is_ok());
    let failure = (!valid).then_some("invalid_signature");
    let public_hash = fingerprint(&key)?;
    let expected_key = &payload["signer"]["public_key_sha256"];
    let subject = &payload["subject"];
    let tiff = file_check(
        output_tiff,
        &subject["output_tiff"]["sha256"],
        "output_tiff",
    )?;
    let raw = file_check(source_raw, &subject["source_raw"]["sha256"], "source_raw")?;
    let settings = settings_check(&payload);
    let ok = valid
        && *declared == hash
        && *expected_key == public_hash
        && tiff["ok"] == true
        && raw["ok"] == true
        && settings["ok"] == true;
    Ok(json!({
        "status": if ok {"ok"} else {"failed"},
        "proof_path": proof_path,
        "signature_valid": valid,
        "signature_error": failure,
        "signed_payload_sha256_declared": declared,
        "signed_payload_sha256_actual": hash,
        "public_key_sha256_declared": expected_key,
        "public_key_sha256_actual": public_hash,
        "output_tiff": tiff,
        "source_raw": raw,
        "render_settings_hash": settings,
        "proof": payload,
    }))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn public_key_algorithm_error_identifies_the_expected_source() {
        // Public P-256 point from the synthetic interoperability test.
        let pem = "-----BEGIN PUBLIC KEY-----\nMFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEVrXoEual09Y5BZs0p59yLDtkLE1D\nxJ+4OQcTppQpHOGvRikRXpZNyRk/Gs8MYgIaxQYJDmfRMvGh5WJWL3ia9g==\n-----END PUBLIC KEY-----\n";
        assert_eq!(
            key_error(pem, true),
            proof_error("ProbRAW Proof requiere clave publica Ed25519")
        );
        let doc = json!({"signer":{"public_key_pem":pem}});
        assert_eq!(
            public_key(&doc, None).unwrap_err(),
            proof_error("La clave publica embebida no es Ed25519")
        );
        assert!(key_error("invalid", false).ends_with("MalformedFraming"));
    }
    #[test]
    fn decode_signature_reproduces_reference_padding_and_errors() {
        assert_eq!(decode_signature(&json!("A A\n===tail")).unwrap(), [0]);
        assert_eq!(
            decode_signature(&json!("AA")).unwrap_err(),
            "binascii.Error: Incorrect padding"
        );
        assert!(
            decode_signature(&json!("A"))
                .unwrap_err()
                .contains("(1) cannot be 1 more")
        );
        assert_eq!(
            decode_signature(&json!("á")).unwrap_err(),
            "ValueError: string argument should contain only ASCII characters"
        );
    }
}
