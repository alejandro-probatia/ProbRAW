//! Save the requested RGB preview independently of the monitor and its overlays.
use super::{Editor, ExportTarget, PathBuf, Result, fs};
use std::io::{self, BufWriter, Write};

fn normalized(selected: &str) -> Result<PathBuf> {
    let mut path = PathBuf::from(selected);
    if !path.is_absolute() || path.file_name().is_none() {
        return Err("Elija un archivo PNG".to_owned());
    }
    if !path
        .extension()
        .is_some_and(|s| s.eq_ignore_ascii_case("png"))
    {
        path.set_extension("png");
    }
    Ok(path)
}

impl Editor {
    pub fn png_suggestion(&self) -> String {
        let folder = self
            .session
            .as_ref()
            .and_then(|s| s.image_folder("exports"))
            .unwrap_or_else(|| std::env::current_dir().unwrap_or_default().join("02_DRV"));
        folder.join("preview.png").to_string_lossy().into_owned()
    }
    pub fn png_target(&self, selected: &str) -> Result<Box<ExportTarget>> {
        if self.is_overview() {
            return Err("Cargue el detalle 1:1 antes de guardar la vista previa".into());
        }
        self.export_target(
            normalized(selected)?,
            "La vista previa no puede sustituir una imagen original. Elija otro destino.",
        )
    }
}

unsafe extern "C" {
    fn probraw_png_rgb(
        rgb: *const u8,
        width: u32,
        height: u32,
        stride: usize,
        output: *mut std::ffi::c_void,
        write: unsafe extern "C" fn(*mut std::ffi::c_void, *const u8, usize) -> bool,
    ) -> bool;
}

// Called synchronously by the PNG writer. The codec returns an error only
// after the Rust callback has returned, so no libpng jump crosses Rust.
unsafe extern "C" fn append(out: *mut std::ffi::c_void, data: *const u8, len: usize) -> bool {
    if len == 0 {
        return true;
    }
    // SAFETY: libpng owns len bytes during this call. The encoder has the
    // exclusive borrow of the writer for its entire lifetime.
    unsafe {
        (*out.cast::<BufWriter<fs::File>>())
            .write_all(std::slice::from_raw_parts(data, len))
            .is_ok()
    }
}

impl ExportTarget {
    pub fn save_png(&self, width: u32, height: u32, stride: usize, rgb: &[u8]) -> Result<()> {
        self.write(width, height, stride, rgb)
            .map_err(|_| format!("No se pudo guardar: {}", self.output_path()))
    }
    fn write(&self, width: u32, height: u32, stride: usize, rgb: &[u8]) -> io::Result<()> {
        if width == 0
            || height == 0
            || (width as usize).checked_mul(3).is_none_or(|n| n > stride)
            || stride.checked_mul(height as usize) != Some(rgb.len())
        {
            return Err(io::Error::other("Imagen RGB inválida"));
        }
        self.write_with(|writer| {
            // SAFETY: each of the height rows has at least 3*width bytes. The codec
            // does not retain any pointer after returning.
            if !unsafe {
                probraw_png_rgb(
                    rgb.as_ptr(),
                    width,
                    height,
                    stride,
                    std::ptr::from_mut(writer).cast(),
                    append,
                )
            } {
                return Err(io::Error::other("Error del codificador PNG"));
            }
            Ok(())
        })
    }
}
