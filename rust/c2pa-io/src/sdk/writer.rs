//! Stream a staged unsigned TIFF into a different, private destination.
//! No raw, public TIFF or certificate is opened with write access.
use super::*;
use crate::{Asset, Config, manifest::Manifest};
use openssl::pkey::PKey;
use std::{ffi::CString, io::Write};
use zeroize::Zeroizing;

#[repr(C)]
struct SignerInfo {
    alg: *const c_char,
    cert: *const c_char,
    key: *const c_char,
    tsa: *const c_char,
}
type FromInfo = unsafe extern "C" fn(*const SignerInfo) -> Handle;
type WithDefinition = unsafe extern "C" fn(Handle, *const c_char) -> Handle;
type Ingredient = unsafe extern "C" fn(Handle, *const c_char, *const c_char, Handle) -> i32;
type Sign = unsafe extern "C" fn(Handle, *const c_char, Handle, Handle, Handle, *mut Handle) -> i64;
type ByteFree = unsafe extern "C" fn(Handle);

unsafe extern "C" fn write(ctx: Handle, data: *const u8, len: isize) -> isize {
    if ctx.is_null() || data.is_null() || len < 0 {
        return -1;
    }
    // SAFETY: the SDK lends len bytes for this call. The output Mutex is
    // alive until the builder and all of its streams have been released.
    let (file, bytes) = unsafe {
        (
            &*ctx.cast::<Mutex<File>>(),
            std::slice::from_raw_parts(data, len as usize),
        )
    };
    file.lock()
        .ok()
        .and_then(|mut f| f.write(bytes).ok())
        .map_or(-1, |n| n as isize)
}

fn key_data(conf: &Config) -> Result<Zeroizing<Vec<u8>>, String> {
    let bytes = Zeroizing::new(
        std::fs::read(&conf.key).map_err(|e| crate::credentials::file_error(&conf.key, e))?,
    );
    let starts = |tag: &[u8]| bytes.windows(tag.len()).any(|part| part == tag);
    let encrypted = starts(b"-----BEGIN ENCRYPTED PRIVATE KEY-----");
    if starts(b"-----BEGIN PRIVATE KEY-----") || (encrypted && conf.passphrase.is_none()) {
        return Ok(bytes);
    }
    let password = conf.passphrase.as_ref().map_or(&[][..], |s| s.as_bytes());
    // Always provide a callback, including for an empty password. OpenSSL
    // must never prompt or read stdin on the GUI's worker thread.
    let key = match PKey::private_key_from_pem_callback(&bytes, |out| {
        let len = password.len();
        if len > out.len() {
            return Ok(0);
        }
        out[..len].copy_from_slice(password);
        Ok(len)
    }) {
        Ok(k) => k,
        Err(_) if encrypted => return Err("Incorrect password, could not decrypt key".into()),
        Err(_) => return Ok(bytes),
    };
    Ok(Zeroizing::new(
        key.private_key_to_pem_pkcs8().map_err(|e| e.to_string())?,
    ))
}

pub(crate) fn embed(
    sdk: &Sdk,
    config: &Config,
    asset: &Asset<'_>,
    manifest: &Manifest,
    source: File,
    dest: File,
) -> Result<(), String> {
    let alg = config.alg.trim().to_ascii_lowercase().replace('-', "");
    let title = asset.title()?;
    let fail = |why: String| format!("Firma C2PA fallida para TIFF final {title}: {why}");
    let io = |e: std::io::Error| fail(e.to_string());
    let cstr = |s: &[u8]| CString::new(s).map_err(|_| fail("embedded null byte".into()));
    let cert = cstr(
        &std::fs::read(&config.cert)
            .map_err(|e| fail(crate::credentials::file_error(&config.cert, e)))?,
    )?;
    let mut private = key_data(config).map_err(fail)?;
    if config.timestamp.is_empty() {
        return Err("c2pa-python requiere una URL TSA RFC 3161 para firmar".into());
    }
    if !matches!(
        alg.as_str(),
        "ps256" | "ps384" | "ps512" | "es256" | "es384" | "es512" | "ed25519"
    ) {
        return Err(format!("Algoritmo C2PA no soportado: {}", config.alg));
    }
    let alg = cstr(alg.as_bytes())?;
    let tsa = cstr(config.timestamp.as_bytes())?;
    let definition = cstr(manifest.json.as_bytes())?;
    if private.contains(&0) {
        return Err(fail("embedded null byte".into()));
    }
    private.push(0);
    let info = SignerInfo {
        alg: alg.as_ptr(),
        cert: cert.as_ptr(),
        key: private.as_ptr().cast(),
        tsa: tsa.as_ptr(),
    };
    let src = Mutex::new(source);
    let dst = Mutex::new(dest);
    let original = manifest
        .ingredient
        .as_ref()
        .map(|_| File::open(asset.source).map(Mutex::new))
        .transpose()
        .map_err(io)?;
    let lib = &sdk.lib;
    let symbol = |e: libloading::Error| fail(e.to_string());
    // SAFETY: checked_library pinned the path, SHA-256 and ABI. Each signature
    // mirrors c2pa-c-ffi 0.80.0/0.92.4. C strings, files and stream contexts
    // stay alive until sign returns. Ownership changes are explicit below.
    unsafe {
        let free = *lib.get::<Free>(b"c2pa_free\0").map_err(symbol)?;
        let error = lib.get::<Version>(b"c2pa_error\0").map_err(symbol)?;
        let create = lib
            .get::<CreateStream>(b"c2pa_create_stream\0")
            .map_err(symbol)?;
        let release = *lib
            .get::<ReleaseStream>(b"c2pa_release_stream\0")
            .map_err(symbol)?;
        let ctx = lib
            .get::<New>(b"c2pa_context_builder_new\0")
            .map_err(symbol)?;
        let build = lib
            .get::<Build>(b"c2pa_context_builder_build\0")
            .map_err(symbol)?;
        let from_info = lib
            .get::<FromInfo>(b"c2pa_signer_from_info\0")
            .map_err(symbol)?;
        let builder = lib
            .get::<Build>(b"c2pa_builder_from_context\0")
            .map_err(symbol)?;
        let with = lib
            .get::<WithDefinition>(b"c2pa_builder_with_definition\0")
            .map_err(symbol)?;
        let add = lib
            .get::<Ingredient>(b"c2pa_builder_add_ingredient_from_stream\0")
            .map_err(symbol)?;
        let sign = lib.get::<Sign>(b"c2pa_builder_sign\0").map_err(symbol)?;
        let release_bytes = match sdk.strings {
            StringFree::Legacy(_) => Some(
                *lib.get::<ByteFree>(b"c2pa_manifest_bytes_free\0")
                    .map_err(symbol)?,
            ),
            StringFree::Unified(_) => None,
        };
        let reason = |default: &str| {
            take_string(error(), sdk.strings)
                .filter(|s| !s.is_empty())
                .unwrap_or_else(|| default.into())
        };
        let object = |ptr: Handle, default: &str| {
            Object::new(ptr, free).ok_or_else(|| fail(reason(default)))
        };
        let stream = |file: &Mutex<File>, callback: WriteFn| {
            let ptr = create(
                std::ptr::from_ref(file).cast_mut().cast(),
                read,
                seek,
                callback,
                flush,
            );
            if ptr.is_null() {
                Err(fail(reason("Failed to create stream")))
            } else {
                Ok(Stream(ptr, release))
            }
        };
        let cb = object(ctx(), "Failed to create context builder")?;
        let context = object(build(cb.consume()), "Failed to create context")?;
        let signer = object(from_info(&info), "Failed to create signer")?;
        let input = stream(&src, write_denied)?;
        let output = stream(&dst, write)?;
        let ingredient = original
            .as_ref()
            .map(|f| stream(f, write_denied))
            .transpose()?;
        let initial = object(builder(context.0), "Failed to create builder")?;
        let builder = object(
            with(initial.consume(), definition.as_ptr()),
            "Failed to create builder",
        )?;
        if let (Some((mime, json)), Some(file)) = (&manifest.ingredient, &ingredient) {
            let json = cstr(json.as_bytes())?;
            let mime = cstr(mime.as_bytes())?;
            if add(builder.0, json.as_ptr(), mime.as_ptr(), file.0) != 0 {
                return Err(fail(reason("Error adding ingredient")));
            }
        }
        let mut bytes = std::ptr::null_mut();
        // 0.80 consumes a builder at sign(). In 0.92 the owner closes
        // it after signing, including on error. Both only borrow the signer.
        let ptr = if release_bytes.is_some() {
            builder.consume()
        } else {
            builder.0
        };
        let n = sign(
            ptr,
            c"image/tiff".as_ptr(),
            input.0,
            output.0,
            signer.0,
            &mut bytes,
        );
        if n < 0 {
            // The 0.39.1 wrapper preserves the SDK error type verbatim.
            let error = reason("Error during signing");
            return Err(fail(match sdk.strings {
                StringFree::Legacy(_) => format!("Error signing file: {error}"),
                StringFree::Unified(_) => error,
            }));
        }
        if !bytes.is_null() {
            if let Some(release) = release_bytes {
                release(bytes)
            } else {
                free(bytes);
            }
        }
    }
    Ok(())
}
