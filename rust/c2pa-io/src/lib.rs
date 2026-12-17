//! Native TIFF provenance shared by the CLI and the desktop. C2PA runs
//! before the final Proof hash. The two signatures have separate policies.
pub mod credentials;
mod identity;
mod manifest;
mod sdk;
pub use c2pa_rs::port::extract_link;
pub use sdk::{installed_sdk, read_manifest_store};

use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeMap,
    path::{Path, PathBuf},
};
use std::{fs::File, io::Seek};
use tempfile::NamedTempFile;
use zeroize::Zeroizing;

pub const DEFAULT_TIMESTAMP_URL: &str = "http://timestamp.digicert.com";

pub struct Asset<'a> {
    pub source: &'a Path,
    pub output: &'a Path,
    pub metadata: &'a Value,
    pub settings: &'a Value,
}
impl Asset<'_> {
    fn title(&self) -> Result<&str, String> {
        self.output
            .file_name()
            .and_then(|s| s.to_str())
            .ok_or_else(|| "Nombre de destino C2PA no válido".into())
    }
}

pub struct Config {
    cert: PathBuf,
    key: PathBuf,
    alg: String,
    timestamp: String,
    signer: String,
    passphrase: Option<Zeroizing<String>>,
    technical: Option<PathBuf>,
    session: Option<String>,
    local: bool,
}

fn env(name: &str) -> Option<String> {
    ["PROBRAW", "NEXORAW"].into_iter().find_map(|prefix| {
        let value = std::env::var(format!("{prefix}_{name}")).ok()?;
        let value = value.trim();
        (!value.is_empty()).then(|| value.to_owned())
    })
}
fn expanded(text: String) -> PathBuf {
    let path = PathBuf::from(text);
    if let Ok(rest) = path.strip_prefix("~")
        && let Some(home) = std::env::home_dir()
    {
        home.join(rest)
    } else {
        path
    }
}

impl Config {
    /// The desktop accepts an in-memory password for the explicitly
    /// selected key. It is never serialized or passed on a command line.
    pub fn with_passphrase(mut self, password: &str) -> Self {
        if !password.is_empty() {
            self.passphrase = Some(Zeroizing::new(password.to_owned()));
        }
        self
    }

    pub fn from_options(
        inventory: &Value,
        opts: &BTreeMap<&str, PathBuf>,
    ) -> Result<Option<Self>, String> {
        if opts.contains_key("--no-c2pa") {
            return Ok(None);
        }
        let value = |key: &str| opts.get(key).and_then(|v| v.to_str()).map(str::to_owned);
        let technical = opts.get("--c2pa-technical-manifest").cloned();
        let session = value("--session-id");
        let signer = value("--c2pa-signer-name").unwrap_or_else(|| "ProbRAW".into());
        let timestamp =
            value("--c2pa-timestamp-url").unwrap_or_else(|| DEFAULT_TIMESTAMP_URL.into());
        let required = opts.contains_key("--c2pa-sign");
        match (opts.get("--c2pa-cert"), opts.get("--c2pa-key")) {
            (Some(cert), Some(key)) => {
                return Ok(Some(Self {
                    cert: cert.clone(),
                    key: key.clone(),
                    technical,
                    session,
                    signer,
                    timestamp,
                    alg: value("--c2pa-alg").unwrap_or_else(|| "ps256".into()),
                    passphrase: None,
                    local: false,
                }));
            }
            (None, None) => {}
            _ if !required => return Err(
                "Configura --c2pa-cert y --c2pa-key, o usa --c2pa-sign con variables de entorno"
                    .into(),
            ),
            _ => {}
        }
        if let (Some(cert), Some(key)) = (env("C2PA_CERT"), env("C2PA_KEY")) {
            return Ok(Some(Self {
                cert: expanded(cert),
                key: expanded(key),
                alg: env("C2PA_ALG").unwrap_or_else(|| "ps256".into()),
                timestamp: env("C2PA_TIMESTAMP_URL")
                    .unwrap_or_else(|| DEFAULT_TIMESTAMP_URL.into()),
                signer: env("C2PA_SIGNER_NAME").unwrap_or_else(|| "ProbRAW".into()),
                passphrase: env("C2PA_KEY_PASSPHRASE").map(Zeroizing::new),
                technical: technical.or_else(|| env("C2PA_TECHNICAL_MANIFEST").map(expanded)),
                session: session
                    .filter(|s| !s.is_empty())
                    .or_else(|| env("SESSION_ID")),
                local: false,
            }));
        }
        if required {
            return Err("No hay credenciales C2PA configuradas. Configura PROBRAW_C2PA_CERT y PROBRAW_C2PA_KEY, o pasa --c2pa-cert y --c2pa-key en la CLI, solo si quieres incrustar la capa C2PA opcional.".into());
        }
        if inventory["c2pa"].is_null() {
            return Ok(None);
        }
        let home = env("HOME")
            .map(expanded)
            .or_else(|| std::env::home_dir().map(|p| p.join(".probraw")))
            .ok_or("No hay directorio para la identidad C2PA")?;
        let signer = if signer.is_empty() {
            "ProbRAW local signer".into()
        } else {
            signer
        };
        let (cert, key) = identity::ensure(&home.join("c2pa"), &signer)?;
        Ok(Some(Self {
            cert,
            key,
            alg: "ps256".into(),
            timestamp,
            signer,
            technical,
            session,
            passphrase: None,
            local: true,
        }))
    }
}

/// Replace the private stage only after the SDK can read its embedded store.
/// A failed automatic signer leaves a usable TIFF for the mandatory Proof.
/// Explicit signing credentials always require success.
pub fn sign(
    inventory: &Value,
    config: Option<&Config>,
    asset: Asset<'_>,
    stage: &mut NamedTempFile,
) -> Result<Value, String> {
    let Some(conf) = config else {
        return Ok(json!({"embedded":false,"status":"not_configured"}));
    };
    let folder = stage
        .path()
        .parent()
        .ok_or("Carpeta de salida C2PA no válida")?;
    let signed = NamedTempFile::new_in(folder).map_err(|e| e.to_string())?;
    let dest = signed.reopen().map_err(|e| e.to_string())?;
    let source = stage.reopen().map_err(|e| e.to_string())?;
    let status = sign_files(inventory, conf, asset, source, dest)?;
    if status["embedded"] == true {
        *stage = signed;
    }
    Ok(status)
}

/// Both streams stay anonymous while the SDK waits for the timestamp service.
/// A terminated process cannot leave its unsigned TIFF in the output directory.
pub fn sign_temporary(
    inventory: &Value,
    conf: &Config,
    asset: Asset<'_>,
    folder: &Path,
    stage: &mut File,
) -> Result<Value, String> {
    let io = |e: std::io::Error| e.to_string();
    let signed = tempfile::tempfile_in(folder).map_err(io)?;
    stage.rewind().map_err(io)?;
    let status = sign_files(
        inventory,
        conf,
        asset,
        stage.try_clone().map_err(io)?,
        signed.try_clone().map_err(io)?,
    )?;
    if status["embedded"] == true {
        *stage = signed;
    }
    Ok(status)
}

fn sign_files(
    inventory: &Value,
    conf: &Config,
    asset: Asset<'_>,
    source: File,
    mut dest: File,
) -> Result<Value, String> {
    if !conf.cert.exists() {
        return Err("No existe certificado C2PA".into());
    }
    if !conf.key.exists() {
        return Err("No existe clave privada C2PA".into());
    }
    let manifest = manifest::make(&asset, conf)?;
    let sdk=sdk::library(inventory).ok_or("Soporte C2PA no instalado. Instala el extra requerido para exportar TIFF final: pip install -e .[c2pa]")?;
    if let Err(error) = sdk::embed(
        sdk,
        conf,
        &asset,
        &manifest,
        source,
        dest.try_clone().map_err(|e| e.to_string())?,
    ) {
        if !conf.local {
            return Err(error);
        }
        return Ok(
            json!({"embedded":false,"status":"local_c2pa_failed","identity":"local_self_issued",
                "error":error,"fallback":"probraw_proof"}),
        );
    }
    let title = asset.title()?;
    let io = |e: std::io::Error| e.to_string();
    dest.rewind().map_err(io)?;
    sdk::read_file(sdk, dest.try_clone().map_err(io)?, c"image/tiff")
        .ok_or_else(|| format!("Lectura C2PA fallida para {title}"))?
        .map_err(|e| format!("Lectura C2PA fallida para {title}: {e}"))?;
    dest.rewind().map_err(io)?;
    let mut hash = Sha256::new();
    std::io::copy(&mut dest, &mut hash).map_err(io)?;
    let digest = format!("{:x}", hash.finalize());
    let mut status =
        json!({"embedded":true,"status":"signed","output_sha256_after_signing":digest});
    if conf.local {
        status["identity"] = json!("local_self_issued")
    }
    Ok(status)
}
