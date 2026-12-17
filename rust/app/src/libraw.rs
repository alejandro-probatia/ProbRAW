//! Narrow LibRaw C API with optional version- and digest-checked output parameters.
#[cfg(all(windows, probraw_raw_params))]
mod calibration;
use crate::raw::camera::Options;
use core_rs::port::Raster;
use libloading::Library;
use std::{ffi::c_void, path::Path, ptr::NonNull};

#[repr(C)]
struct BitmapHeader {
    format: i32,
    height: u16,
    width: u16,
    channels: u16,
    bits: u16,
    size: u32,
}

type Handle = *mut c_void;
type Release = unsafe extern "C" fn(Handle);
type Param = unsafe extern "C" fn(Handle, i32);
type ArrayParam = unsafe extern "C" fn(Handle, i32, f32);
type Process = unsafe extern "C" fn(Handle) -> i32;

struct Resource(NonNull<c_void>, Release);
impl Drop for Resource {
    fn drop(&mut self) {
        // SAFETY: resource is unique, the matching deallocator comes from the
        // same still-live Library and takes ownership exactly once.
        unsafe { (self.1)(self.0.as_ptr()) }
    }
}

// LibRaw uses the UCRT for its progress messages and decoder diagnostics.
// Python sets stdout and stderr to binary. Keep the change local to the
// matching call, including when the operation exits early.
#[cfg(windows)]
fn with_binary_stream<T>(index: usize, run: impl FnOnce() -> Option<T>) -> Option<T> {
    type Stream = unsafe extern "C" fn(u32) -> *mut c_void;
    type FileNo = unsafe extern "C" fn(*mut c_void) -> i32;
    type SetMode = unsafe extern "C" fn(i32, i32) -> i32;
    type Flush = unsafe extern "C" fn(*mut c_void) -> i32;
    static LOCKS: [std::sync::Mutex<()>; 2] =
        [std::sync::Mutex::new(()), std::sync::Mutex::new(())];
    let _guard = LOCKS.get(index.checked_sub(1)?)?.lock().ok()?;
    let crt = libloading::os::windows::Library::open_already_loaded("ucrtbase.dll").ok()?;
    struct Restore {
        stream: *mut c_void,
        fd: i32,
        original: i32,
        flush: Flush,
        mode: SetMode,
    }
    impl Drop for Restore {
        fn drop(&mut self) {
            // SAFETY: guard is dropped before unlocking and before the CRT
            // handle; its stream and descriptor came from that same CRT.
            unsafe {
                (self.flush)(self.stream);
                (self.mode)(self.fd, self.original);
            }
        }
    }
    // SAFETY: CRT stream indices 1 and 2 are stdout and stderr. The selected
    // CRT remains loaded until the saved mode has been restored.
    let _restore = unsafe {
        let stream = crt.get::<Stream>(b"__acrt_iob_func\0").ok()?(index as u32);
        if stream.is_null() {
            return None;
        }
        let fd = crt.get::<FileNo>(b"_fileno\0").ok()?(stream);
        if fd < 0 {
            return run();
        }
        let mode = *crt.get::<SetMode>(b"_setmode\0").ok()?;
        let flush = *crt.get::<Flush>(b"fflush\0").ok()?;
        let original = mode(fd, 0x8000);
        if original < 0 {
            return None;
        }
        Restore {
            stream,
            fd,
            original,
            flush,
            mode,
        }
    };
    run()
}

/// A successful frame must carry the actual LibRaw route across the cache
/// boundary. The installation inventory alone cannot identify a recovered RAW.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum Engine {
    Primary,
    NewDecoder,
    ImportedMatrix,
}

pub(crate) struct Decoded {
    pub image: Raster,
    pub engine: Engine,
    pub cached: bool,
}

impl Decoded {
    /// Only the Windows matrix recovery path diverges from the compatibility
    /// inventory. Preserve the original reports for ordinary decodes.
    pub fn execution(&self, audit_cached: Option<bool>) -> Option<serde_json::Value> {
        use serde_json::json;
        let decoder = match self.engine {
            Engine::Primary => return None,
            Engine::NewDecoder => "0.22.2",
            Engine::ImportedMatrix => "0.18.7",
        };
        let mut record = json!({
            "reason":"missing_camera_matrix",
            "demosaic":decoder,
            "color_conversion":decoder,
            "camera_coefficients":"0.22.2",
            "from_cache":self.cached
        });
        if let Some(cached) = audit_cached {
            record["linear_audit"] = json!({"demosaic":"0.18.7","from_cache":cached});
        }
        Some(record)
    }
}

pub fn decode(
    path: &Path,
    wb: Option<[f32; 4]>,
    method: i32,
    color: i32,
    opt: Options,
) -> Option<Result<Decoded, String>> {
    decode_sensor(path, wb, method, color, Purpose::Develop, opt)
}

/// Processing errors carry the library's message, unsupported APIs remain
/// distinguishable from a rejected camera file.
pub(super) fn decode_file(
    path: &Path,
    wb: Option<[f32; 4]>,
    method: i32,
    color: i32,
    opt: Options,
) -> Option<Result<Decoded, String>> {
    decode_sensor(path, wb, method, color, Purpose::Measure, opt)
}

// In a chart pass all workers share the two process-wide CRT streams.
// Set and restore the stream modes once around the scoped threads, never
// while another thread is decoding its own independent LibRaw handle.
pub(super) fn chart_pass<T>(run: impl FnOnce() -> Option<T>) -> Option<T> {
    #[cfg(windows)]
    return with_binary_stream(2, || with_binary_stream(1, run));
    #[cfg(not(windows))]
    run()
}

/// With the verified parameter layout we can force user_flip=0, including
/// portrait captures, just like the unrotated scientific reference pipeline.
pub(super) fn adapter_available() -> bool {
    #[cfg(probraw_raw_params)]
    {
        let Some(library) = crate::libraries::library("raw") else {
            return false;
        };
        static PIN: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
        *PIN.get_or_init(|| {
            let digest = if cfg!(windows) {
                "646a57a1410a195d4252a9aff0d7d4e1713f81b238e14fd88db90dbed8bda218"
            } else if cfg!(target_os = "macos") {
                // Both the fixed arm64 wheel and the Intel build from the
                // pinned sdist must pass the build-time header and ABI checks.
                include_str!(concat!(env!("OUT_DIR"), "/raw-abi.sha256"))
            } else {
                "e9e450d19bee15bd155442d6b79a2639ca91e4004658e132d20db9f2c3903899"
            };
            core_rs::port::sha256_file(&library).ok().as_deref() == Some(digest)
        })
    }
    #[cfg(not(probraw_raw_params))]
    {
        false
    }
}

enum Purpose {
    Develop,
    Measure,
    Overview,
}

pub(super) fn overview(
    path: &Path,
    wb: Option<[f32; 4]>,
    method: i32,
    color: i32,
    opt: Options,
) -> Option<Raster> {
    Some(
        decode_sensor(path, wb, method, color, Purpose::Overview, opt)?
            .ok()?
            .image,
    )
}

fn decode_sensor(
    path: &Path,
    wb: Option<[f32; 4]>,
    method: i32,
    color: i32,
    purpose: Purpose,
    opt: Options,
) -> Option<Result<Decoded, String>> {
    let chart_streams = matches!(purpose, Purpose::Measure);
    let verified = adapter_available();
    if opt.needs_adapter() && !verified {
        return None;
    }
    let (lib, ctx, _version) = context()?;
    if verified && _version != if cfg!(windows) { 0x1207 } else { 0x1602 } {
        return None;
    }
    // SAFETY: the context and its library remain live for the entire decode.
    unsafe {
        let p = ctx.0.as_ptr();
        let failure = |code| {
            let get = lib
                .get::<unsafe extern "C" fn(i32) -> *const std::ffi::c_char>(b"libraw_strerror\0")
                .ok()?;
            let raw = get(code);
            if raw.is_null() {
                return None;
            }
            // LibRaw returns static, NUL-terminated strings. rawpy includes
            // the repr of these bytes in its Python exception.
            let message = std::ffi::CStr::from_ptr(raw).to_str().ok()?;
            if !message.is_ascii() {
                return None;
            }
            let quote = if message.contains('\'') && !message.contains('"') {
                '"'
            } else {
                '\''
            };
            let escaped = message
                .replace('\\', "\\\\")
                .replace(quote, &format!("\\{quote}"));
            Some(Err(format!(
                "Fallo de decodificacion RAW con LibRaw/rawpy: b{quote}{escaped}{quote}"
            )))
        };
        // On a missing path LibRaw's file stream may report a bogus length
        // and reject it as too large. Both supported ABIs define IO_ERROR
        // as -100009. Let LibRaw supply its message as for other failures.
        const LIBRAW_IO_ERROR: i32 = -100009;
        if matches!(path.try_exists(), Ok(false)) {
            return failure(LIBRAW_IO_ERROR);
        }
        // RawPy.open_file and RawPy.open_buffer differ on damaged inputs.
        // Pass a native path to preserve both the status and the filename in
        // LibRaw's own diagnostics. Path buffers remain live for each call.
        let status = open_path(lib, p, path)?;
        if status != 0 {
            return failure(status);
        }
        #[cfg(all(windows, probraw_raw_params))]
        let Some(((lib, ctx, _version), correction)) =
            calibration::select((lib, ctx, _version), path, method, color, verified)
        else {
            return Some(Err(
                "No se dispone de una matriz de cámara válida para el espacio de salida. Utilice RGB de cámara con un perfil de entrada.".into(),
            ));
        };
        #[cfg(all(windows, probraw_raw_params))]
        let engine = match (_version, correction.is_some()) {
            (0x1602, false) if verified => Engine::NewDecoder,
            (0x1207, true) => Engine::ImportedMatrix,
            (_, false) => Engine::Primary,
            _ => return None,
        };
        #[cfg(not(all(windows, probraw_raw_params)))]
        let engine = Engine::Primary;
        // The version and resource travel together, including deallocation.
        #[cfg(all(windows, probraw_raw_params))]
        let p = ctx.0.as_ptr();
        if matches!(purpose, Purpose::Overview) {
            #[cfg(not(probraw_raw_params))]
            return None;
            #[cfg(probraw_raw_params)]
            {
                unsafe extern "C" {
                    fn pr_raw_overview(raw: Handle) -> i32;
                    #[cfg(windows)]
                    fn pr_raw_overview_22(raw: Handle) -> i32;
                }
                // SAFETY: the same pinned digest, headers and live context as
                // pr_raw_params. Set half_size before unpacking, just for this handle.
                if !verified {
                    return None;
                }
                #[cfg(windows)]
                let overview = if _version == 0x1602 {
                    pr_raw_overview_22
                } else {
                    pr_raw_overview
                };
                #[cfg(not(windows))]
                let overview = pr_raw_overview;
                if overview(p) == 0 {
                    return None;
                }
            }
        }
        let unpack = lib.get::<Process>(b"libraw_unpack\0").ok()?(p);
        if unpack != 0 {
            return failure(unpack);
        }
        lib.get::<Param>(b"libraw_set_demosaic\0").ok()?(p, method);
        lib.get::<Param>(b"libraw_set_output_bps\0").ok()?(p, 16);
        lib.get::<Param>(b"libraw_set_output_color\0").ok()?(p, color);
        lib.get::<Param>(b"libraw_set_no_auto_bright\0").ok()?(p, 1);
        let gamma = lib.get::<ArrayParam>(b"libraw_set_gamma\0").ok()?;
        gamma(p, 0, 1.);
        gamma(p, 1, 1.);
        let user_mul = lib.get::<ArrayParam>(b"libraw_set_user_mul\0").ok()?;
        let wb = match wb {
            Some(values) => values,
            None if verified => [0.; 4],
            None => {
                // Public accessor, with the decoded camera multipliers. Avoid
                // offsets into libraw_data_t, which differ across releases.
                let get = lib
                    .get::<unsafe extern "C" fn(Handle, i32) -> f32>(b"libraw_get_cam_mul\0")
                    .ok()?;
                let mut v = [get(p, 0), get(p, 1), get(p, 2), get(p, 3)];
                if v[3] == 0. {
                    v[3] = v[1];
                }
                if !v.iter().all(|x| x.is_finite() && *x > 0.) {
                    return None;
                }
                v
            }
        };
        for (i, m) in wb.into_iter().enumerate() {
            user_mul(p, i as i32, m);
        }
        #[cfg(probraw_raw_params)]
        if verified {
            unsafe extern "C" {
                #[cfg(windows)]
                fn pr_raw_params_22(
                    raw: Handle,
                    method: i32,
                    color: i32,
                    ints: *const i32,
                    floats: *const f64,
                ) -> i32;
                fn pr_raw_params(
                    raw: Handle,
                    method: i32,
                    color: i32,
                    ints: *const i32,
                    floats: *const f64,
                ) -> i32;
            }
            // SAFETY: pinned release and header, live owned handle; fixed arrays
            // of eight integer and nine floating-point values outlive this call.
            #[cfg(windows)]
            let set_params = if _version == 0x1602 {
                pr_raw_params_22
            } else {
                pr_raw_params
            };
            #[cfg(not(windows))]
            let set_params = pr_raw_params;
            if set_params(p, method, color, opt.ints.as_ptr(), opt.floats.as_ptr()) != 1 {
                return None;
            }
        }
        #[cfg(all(windows, probraw_raw_params))]
        if let Some(matrix) = correction {
            calibration::supply(&ctx, &matrix);
        }
        let process = *lib.get::<Process>(b"libraw_dcraw_process\0").ok()?;
        #[cfg(windows)]
        let status = if !chart_streams && (5..=12).contains(&method) {
            with_binary_stream(1, || Some(process(p)))?
        } else {
            process(p)
        };
        #[cfg(not(windows))]
        let status = {
            let _ = chart_streams;
            process(p)
        };
        if status != 0 {
            return failure(status);
        }
        let clear = *lib.get::<Release>(b"libraw_dcraw_clear_mem\0").ok()?;
        let make = lib
            .get::<unsafe extern "C" fn(Handle, *mut i32) -> Handle>(
                b"libraw_dcraw_make_mem_image\0",
            )
            .ok()?;
        let mut err = 0;
        let mem = Resource(NonNull::new(make(p, &mut err))?, clear);
        if err != 0 {
            return None;
        }
        // SAFETY: LibRaw returns a libraw_processed_image_t allocation. The
        // trailing data starts immediately after this 16-byte prefix. Validate
        // type, count, and dimensions before copying its contiguous bitmap.
        let header = mem.0.cast::<BitmapHeader>().as_ref();
        let (w, h) = (u32::from(header.width), u32::from(header.height));
        if header.format != 2
            || header.bits != 16
            || header.channels != 3
            || w == 0
            || h == 0
            || w.checked_mul(h)?.checked_mul(6)? != header.size
            || header.size > 512 * 1024 * 1024
        {
            return None;
        }
        let data = std::slice::from_raw_parts(
            mem.0
                .cast::<u8>()
                .as_ptr()
                .add(std::mem::size_of::<BitmapHeader>()),
            header.size as usize,
        );
        let rgb = data
            .chunks_exact(2)
            .map(|s| f32::from(u16::from_ne_bytes([s[0], s[1]])) / 65535.)
            .collect();
        Some(Ok(Decoded {
            engine,
            cached: false,
            image: Raster {
                width: w,
                height: h,
                rgb,
                icc: None,
                software: None,
            },
        }))
    }
}

unsafe fn open_file(lib: &Library, handle: Handle, path: &Path) -> Option<i32> {
    let name = std::ffi::CString::new(path.as_os_str().as_encoded_bytes()).ok()?;
    // SAFETY: caller owns a live LibRaw context, this filename is NUL
    // terminated and the selected library implements the stable C API.
    unsafe {
        Some(lib
            .get::<unsafe extern "C" fn(Handle, *const std::ffi::c_char) -> i32>(
                b"libraw_open_file\0",
            )
            .ok()?(handle, name.as_ptr()))
    }
}

fn context() -> Option<(&'static Library, Resource, i32)> {
    let library = crate::libraries::library("raw")?;
    if !library.is_absolute() || !library.is_file() {
        return None;
    }
    // SAFETY: the build selected an absolute path to the installed LibRaw
    // library, never a file supplied by an image or recipe. Signatures below
    // match libraw.h for the two explicitly accepted ABIs. The input path and DLL
    // outlive both native handles, including every failure and early return.
    // OpenMP workers can outlive libraw_dcraw_process. dlclose here can
    // unmap the runtime while a worker is returning to its idle loop. Keep
    // the library resident, while each decode owns a fresh context.
    static RAW: std::sync::OnceLock<Option<Library>> = std::sync::OnceLock::new();
    let lib = RAW
        .get_or_init(|| unsafe { Library::new(library) }.ok())
        .as_ref()?;
    let (ctx, version) = init_context(lib)?;
    Some((lib, ctx, version))
}

fn init_context(lib: &'static Library) -> Option<(Resource, i32)> {
    // SAFETY: pinned ABI, context and release symbol from the same library.
    unsafe {
        let version = lib
            .get::<unsafe extern "C" fn() -> i32>(b"libraw_versionNumber\0")
            .ok()?();
        if !matches!(version, 0x1207 | 0x1602) {
            return None;
        }
        let init = lib
            .get::<unsafe extern "C" fn(u32) -> Handle>(b"libraw_init\0")
            .ok()?;
        let close = *lib.get::<Release>(b"libraw_close\0").ok()?;
        let ctx = Resource(NonNull::new(init(0))?, close);
        Some((ctx, version))
    }
}

unsafe fn open_path(lib: &Library, p: Handle, path: &Path) -> Option<i32> {
    // SAFETY: the caller owns the context until the file is closed.
    unsafe {
        Some({
            #[cfg(windows)]
            if !path.as_os_str().is_ascii() {
                use std::os::windows::ffi::OsStrExt;
                let mut name: Vec<_> = path.as_os_str().encode_wide().collect();
                if name.contains(&0) {
                    return None;
                }
                name.push(0);
                lib.get::<unsafe extern "C" fn(Handle, *const u16) -> i32>(b"libraw_open_wfile\0")
                    .ok()?(p, name.as_ptr())
            } else {
                open_file(lib, p, path)?
            }
            #[cfg(not(windows))]
            open_file(lib, p, path)?
        })
    }
}

/// Read the camera thumbnail without unpacking or processing the sensor.
pub(crate) fn thumbnail(path: &Path) -> Option<(crate::embedded::Source, u8)> {
    use crate::embedded::Source;
    let (lib, owner, _version) = context()?;
    let p = owner.0.as_ptr();
    // SAFETY: the checked LibRaw ABI owns the context and the output until
    // both guards drop. Copy the validated prefix and payload before release.
    unsafe {
        if open_path(lib, p, path)? != 0
            || lib.get::<Process>(b"libraw_unpack_thumb\0").ok()?(p) != 0
        {
            return None;
        }
        let clear = *lib.get::<Release>(b"libraw_dcraw_clear_mem\0").ok()?;
        let make = lib
            .get::<unsafe extern "C" fn(Handle, *mut i32) -> Handle>(
                b"libraw_dcraw_make_mem_thumb\0",
            )
            .ok()?;
        let mut code = 0;
        let mem = Resource(NonNull::new(make(p, &mut code))?, clear);
        let header = mem.0.cast::<BitmapHeader>().as_ref();
        if code != 0 || !(1..=crate::embedded::LIMIT).contains(&header.size) {
            return None;
        }
        let data = std::slice::from_raw_parts(
            mem.0
                .cast::<u8>()
                .as_ptr()
                .add(std::mem::size_of::<BitmapHeader>()),
            header.size as usize,
        );
        let (w, h) = (u32::from(header.width), u32::from(header.height));
        #[cfg(probraw_raw_params)]
        let flip = if adapter_available() && _version == if cfg!(windows) { 0x1207 } else { 0x1602 }
        {
            unsafe extern "C" {
                fn pr_raw_flip(raw: Handle) -> i32;
            }
            u8::try_from(pr_raw_flip(p)).unwrap_or_default()
        } else {
            0
        };
        #[cfg(not(probraw_raw_params))]
        let flip = 0;
        let image = match header.format {
            1 => Some(Source::Jpeg(data.to_vec())),
            2 if header.bits == 8
                && matches!(header.channels, 1 | 3 | 4)
                && w.checked_mul(h)?.checked_mul(header.channels.into())? == header.size =>
            {
                let rgb = data
                    .chunks_exact(header.channels.into())
                    .flat_map(|c| {
                        if c.len() == 1 {
                            [c[0]; 3]
                        } else {
                            [c[0], c[1], c[2]]
                        }
                    })
                    .collect();
                Some(Source::Bitmap(probraw_jpeg12::Decoded {
                    width: w,
                    height: h,
                    rgb,
                }))
            }
            _ => None,
        }?;
        Some((image, flip))
    }
}
