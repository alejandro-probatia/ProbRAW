//! Narrow binding to the two recorded C ABIs. Readers are always offline.
//! A signer may contact only the TSA configured for its export.
mod writer;
use c2pa_rs::port::exact_json;
use core_rs::port::sha256_file;
use libloading::Library;
use serde_json::Value;
use std::{
    ffi::{CStr, c_char, c_void},
    fs::File,
    io::{Read, Seek, SeekFrom},
    path::{Path, PathBuf},
    sync::{Mutex, OnceLock},
};
pub(crate) use writer::embed;

type Handle = *mut c_void;
type ReadFn = unsafe extern "C" fn(Handle, *mut u8, isize) -> isize;
type SeekFn = unsafe extern "C" fn(Handle, isize, i32) -> isize;
type WriteFn = unsafe extern "C" fn(Handle, *const u8, isize) -> isize;
type FlushFn = unsafe extern "C" fn(Handle) -> isize;
type CreateStream = unsafe extern "C" fn(Handle, ReadFn, SeekFn, WriteFn, FlushFn) -> Handle;
type ReleaseStream = unsafe extern "C" fn(Handle);
type New = unsafe extern "C" fn() -> Handle;
type Build = unsafe extern "C" fn(Handle) -> Handle;
type SetSettings = unsafe extern "C" fn(Handle, Handle) -> i32;
type ReadStream = unsafe extern "C" fn(Handle, *const c_char, Handle) -> Handle;
type Free = unsafe extern "C" fn(Handle) -> i32;
#[derive(Clone, Copy)]
enum StringFree {
    Legacy(unsafe extern "C" fn(*mut c_char)),
    Unified(Free),
}
type Version = unsafe extern "C" fn() -> *mut c_char;
type LoadSettings = unsafe extern "C" fn(Handle, *const c_char, *const c_char) -> i32;
type ReaderJson = unsafe extern "C" fn(Handle) -> *mut c_char;

struct Stream(Handle, ReleaseStream);
impl Drop for Stream {
    fn drop(&mut self) {
        // SAFETY: the SDK owns this stream. Release it exactly once after any reader.
        unsafe { (self.1)(self.0) }
    }
}
struct Object(Handle, Free);
impl Object {
    fn new(p: Handle, free: Free) -> Option<Self> {
        if p.is_null() {
            None
        } else {
            Some(Self(p, free))
        }
    }
    fn consume(self) -> Handle {
        let ptr = self.0;
        std::mem::forget(self);
        ptr
    }
}
impl Drop for Object {
    fn drop(&mut self) {
        // SAFETY: the handle and its destructor belong to the same resident library.
        unsafe {
            (self.1)(self.0);
        }
    }
}

unsafe extern "C" fn read(ctx: Handle, data: *mut u8, len: isize) -> isize {
    if ctx.is_null() || data.is_null() || len <= 0 {
        return -1;
    }
    // SAFETY: the context is the Mutex<File> kept alive until release_stream.
    // The C reader provides capacity len. Initialize before creating a Rust slice.
    let (file, buffer) = unsafe {
        data.write_bytes(0, len as usize);
        (
            &*ctx.cast::<Mutex<File>>(),
            std::slice::from_raw_parts_mut(data, len as usize),
        )
    };
    file.lock()
        .ok()
        .and_then(|mut f| f.read(buffer).ok())
        .map_or(-1, |n| n as isize)
}
unsafe extern "C" fn seek(ctx: Handle, offset: isize, whence: i32) -> isize {
    if ctx.is_null() {
        return -1;
    }
    let pos = match whence {
        0 if offset >= 0 => SeekFrom::Start(offset as u64),
        1 => SeekFrom::Current(offset as i64),
        2 => SeekFrom::End(offset as i64),
        _ => return -1,
    };
    // SAFETY: same stream context and lifetime as read.
    let file = unsafe { &*ctx.cast::<Mutex<File>>() };
    file.lock()
        .ok()
        .and_then(|mut f| f.seek(pos).ok())
        .and_then(|n| isize::try_from(n).ok())
        .unwrap_or(-1)
}
unsafe extern "C" fn write_denied(_: Handle, _: *const u8, _: isize) -> isize {
    -1
}
unsafe extern "C" fn flush(_: Handle) -> isize {
    0
}

unsafe fn take_string(ptr: *mut c_char, free: StringFree) -> Option<String> {
    if ptr.is_null() {
        return None;
    }
    // SAFETY: c2pa_version, c2pa_error and c2pa_reader_json transfer a
    // NUL-terminated UTF-8 allocation to the SDK's string deallocator.
    let text = unsafe { CStr::from_ptr(ptr) }
        .to_str()
        .ok()
        .map(str::to_owned);
    unsafe {
        match free {
            StringFree::Legacy(f) => f(ptr),
            StringFree::Unified(f) => {
                f(ptr.cast());
            }
        }
    }
    text
}
pub(crate) struct Sdk {
    path: PathBuf,
    lib: Library,
    strings: StringFree,
}

pub(crate) fn library(inventory: &Value) -> Option<&'static Sdk> {
    static LIB: OnceLock<Option<Sdk>> = OnceLock::new();
    LIB.get_or_init(|| checked_library(&inventory["c2pa"]))
        .as_ref()
}

/// Path of the same hash- and ABI-checked SDK used for reading and signing.
pub fn installed_sdk(inventory: &Value) -> Option<&'static Path> {
    Some(library(inventory)?.path.as_path())
}

fn checked_library(c: &Value) -> Option<Sdk> {
    let sdk = c["sdk_version"].as_str()?;
    let legacy = match (c["version"].as_str()?, sdk) {
        ("0.32.3", "0.80.0") => true,
        ("0.39.1", "0.92.4") => false,
        _ => return None,
    };
    let built = Path::new(c["lib_path"].as_str()?);
    // Installed pairs use their own SDK. Development builds may read the
    // recorded library. A damaged bundle must not switch to a different copy.
    let folder = std::env::current_exe().ok()?.parent()?.join("c2pa");
    // A standalone inventory contains only the filename. A missing
    // package directory must never cause a search in the working directory.
    let path = if folder.try_exists().ok()? {
        if folder.is_symlink() || !folder.is_dir() {
            return None;
        }
        folder.join(built.file_name()?)
    } else if built.is_absolute() {
        built.to_owned()
    } else {
        return None;
    };
    if !path.is_absolute()
        || path.is_symlink()
        || !path.is_file()
        || sha256_file(&path).ok()? != c["lib_sha256"].as_str()?
    {
        return None;
    }
    // SAFETY: only an absolute, build-selected and hash-matched library is loaded.
    // Check both ABI and SDK versions before using the stream interfaces.
    let lib = unsafe { Library::new(&path) }.ok()?;
    let (version, free) = unsafe {
        let version = lib.get::<Version>(b"c2pa_version\0").ok()?;
        let free = if legacy {
            StringFree::Legacy(
                *lib.get::<unsafe extern "C" fn(*mut c_char)>(b"c2pa_string_free\0")
                    .ok()?,
            )
        } else {
            StringFree::Unified(*lib.get::<Free>(b"c2pa_free\0").ok()?)
        };
        (take_string(version(), free)?, free)
    };
    (version == format!("c2pa-c-ffi/{sdk} c2pa-rs/{sdk}")).then_some(Sdk {
        path,
        lib,
        strings: free,
    })
}

pub(crate) fn read_local(sdk: &Sdk, asset: &Path, mime: &CStr) -> Option<Result<Value, String>> {
    read_file(sdk, File::open(asset).ok()?, mime)
}

pub(crate) fn read_file(sdk: &Sdk, file: File, mime: &CStr) -> Option<Result<Value, String>> {
    let Sdk {
        lib,
        strings: free_str,
        ..
    } = sdk;
    let file = Mutex::new(file);
    // SAFETY: the types and cdecl signatures are from c2pa-python 0.32.3/0.39.1.
    // All symbols are looked up before acquiring any owned C object. The
    // process-wide library outlives every callback, result and destructor.
    unsafe {
        let settings = lib.get::<New>(b"c2pa_settings_new\0").ok()?;
        let update = lib
            .get::<LoadSettings>(b"c2pa_settings_update_from_string\0")
            .ok()?;
        let builder = lib.get::<New>(b"c2pa_context_builder_new\0").ok()?;
        let configure = lib
            .get::<SetSettings>(b"c2pa_context_builder_set_settings\0")
            .ok()?;
        let build = lib.get::<Build>(b"c2pa_context_builder_build\0").ok()?;
        let reader = lib.get::<Build>(b"c2pa_reader_from_context\0").ok()?;
        let attach = lib.get::<ReadStream>(b"c2pa_reader_with_stream\0").ok()?;
        let create = lib.get::<CreateStream>(b"c2pa_create_stream\0").ok()?;
        let release = lib.get::<ReleaseStream>(b"c2pa_release_stream\0").ok()?;
        let free = lib.get::<Free>(b"c2pa_free\0").ok()?;
        let json = lib.get::<ReaderJson>(b"c2pa_reader_json\0").ok()?;
        let error = lib.get::<Version>(b"c2pa_error\0").ok()?;
        let offline = c"{\"verify\":{\"remote_manifest_fetch\":false,\"ocsp_fetch\":false}}";
        let settings = Object::new(settings(), *free)?;
        if update(settings.0, offline.as_ptr(), c"json".as_ptr()) != 0 {
            return None;
        }
        let builder = Object::new(builder(), *free)?;
        if configure(builder.0, settings.0) != 0 {
            return None;
        }
        // Both build and reader_with_stream consume their first handle, even
        // on error. Settings and context remain borrowed until reader cleanup.
        let context = Object::new(build(builder.consume()), *free)?;
        let ctx = std::ptr::from_ref(&file).cast_mut().cast();
        let stream = create(ctx, read, seek, write_denied, flush);
        if stream.is_null() {
            return None;
        }
        let stream = Stream(stream, *release);
        let initial = Object::new(reader(context.0), *free)?;
        let handle = attach(initial.consume(), mime.as_ptr(), stream.0);
        if handle.is_null() {
            let msg = take_string(error(), *free_str)
                .filter(|s| !s.is_empty())
                .unwrap_or_else(|| "Failed to create reader: Unknown error".to_owned());
            return Some(Err(msg));
        }
        let reader = Object(handle, *free);
        let ptr = json(reader.0);
        if ptr.is_null() {
            let msg = take_string(error(), *free_str)
                .filter(|s| !s.is_empty())
                .unwrap_or_else(|| "Error during manifest parsing in Reader".to_owned());
            return Some(Err(msg));
        }
        let text = take_string(ptr, *free_str)?;
        let store = exact_json(&text).ok()?;
        store.is_object().then_some(Ok(store))
    }
}

/// None means the ABI, media, file or JSON representation needs the reference.
/// Only Ok contains an actual manifest store. Reader failures retain SDK text.
pub fn read_manifest_store(inventory: &Value, asset: &Path) -> Option<Result<Value, String>> {
    let platform_mime;
    let mime = match asset.extension()?.to_str()?.to_ascii_lowercase().as_str() {
        "tif" | "tiff" => c"image/tiff",
        "png" => c"image/png",
        "jpg" | "jpeg" => c"image/jpeg",
        "dng" => c"image/dng",
        ext => {
            let config = &inventory["c2pa"];
            let hint = config["raw_mimes"].get(ext)?.as_str();
            if hint.is_none() && config["sdk_version"] == "0.80.0" {
                return Some(Err(format!(
                    "Lectura C2PA fallida para {}: Could not determine MIME type for file: {}",
                    asset.file_name()?.to_str()?,
                    asset.display()
                )));
            }
            if let Some(mime) = hint
                && config["sdk_version"] == "0.80.0"
                && !config["reader_mimes"].as_array()?.iter().any(|v| v == mime)
            {
                return Some(Err(format!(
                    "Lectura C2PA fallida para {}: Reader does not support {mime}",
                    asset.file_name()?.to_str()?
                )));
            }
            // 0.92.4 asks the SDK to infer a type when the registry has no entry.
            platform_mime = std::ffi::CString::new(hint.unwrap_or_default()).ok()?;
            platform_mime.as_c_str()
        }
    };
    let name = asset.file_name()?.to_str()?;
    Some(
        read_local(library(inventory)?, asset, mime)?
            .map_err(|e| format!("Lectura C2PA fallida para {name}: {e}")),
    )
}
