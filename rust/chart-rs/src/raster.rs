//! Shared full-resolution input for development, sampling, MTF and the editor.
//! Match read_image: TIFF keeps its precision, other images become 8-bit RGB.
#![forbid(unsafe_code)]
use core_rs::port::{self, Raster};
use std::{fs, io, path::Path};

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Format {
    Png,
    Tiff,
    Jpeg,
}

pub fn format(path: &Path) -> Option<Format> {
    match path.extension()?.to_str()?.to_ascii_lowercase().as_str() {
        "tiff" | "tif" => Some(Format::Tiff),
        "png" => Some(Format::Png),
        "jpg" | "jpeg" => Some(Format::Jpeg),
        _ => None,
    }
}

// TIFF errors distinguish a missing signature from a short version or
// offset field. Preserve Python's bytes repr, including embedded quotes.
fn tiff_header_error(header: &[u8]) -> Option<String> {
    let little = match header.get(..2) {
        Some(b"II" | b"EP") => true,
        Some(b"MM") => false,
        _ => {
            let first = &header[..header.len().min(4)];
            let delimiter = if first.contains(&b'\'') && !first.contains(&b'"') {
                '"'
            } else {
                '\''
            };
            let mut escaped = String::new();
            for &b in first {
                if b == delimiter as u8 || b == b'\\' {
                    escaped.push('\\');
                    escaped.push(b as char);
                } else if b.is_ascii_graphic() || b == b' ' {
                    escaped.push(b as char);
                } else {
                    escaped.push_str(&match b {
                        9 => "\\t".into(),
                        10 => "\\n".into(),
                        13 => "\\r".into(),
                        _ => format!("\\x{b:02x}"),
                    });
                }
            }
            return Some(format!(
                "not a TIFF file: header=b{delimiter}{escaped}{delimiter}"
            ));
        }
    };
    if header.len() < 4 {
        return Some("unpack requires a buffer of 2 bytes".into());
    }
    let word = if little {
        u16::from_le_bytes
    } else {
        u16::from_be_bytes
    };
    let version = word([header[2], header[3]]);
    match version {
        42 | 43 | 85 if header.len() < 8 => Some("unpack requires a buffer of 4 bytes".into()),
        43 => {
            let size = word([header[4], header[5]]);
            let reserved = word([header[6], header[7]]);
            if (size, reserved) != (8, 0) {
                Some(format!("invalid BigTIFF offset size ({size}, {reserved})"))
            } else if header.len() < 16 {
                Some("unpack requires a buffer of 8 bytes".into())
            } else {
                None
            }
        }
        42 | 85 => None,
        _ => Some(format!("invalid TIFF version={version}")),
    }
}

/// Read only what is needed to classify malformed TIFF and BigTIFF headers.
pub fn tiff_diagnostic(path: &Path) -> Option<String> {
    use io::Read;
    let mut header = Vec::new();
    fs::File::open(path)
        .ok()?
        .take(16)
        .read_to_end(&mut header)
        .ok()?;
    tiff_header_error(&header)
}

pub fn read(path: &Path) -> Result<Raster, String> {
    match format(path) {
        Some(Format::Tiff) => {
            if let Some(reason) = tiff_diagnostic(path) {
                return Err(reason);
            }
            port::read_tiff(path)
        }
        Some(Format::Png | Format::Jpeg) => read_encoded(path),
        None => Err("Formato de imagen no compatible".into()),
    }
}

/// The CLI accepts extensionless images too. Directory enumeration uses
/// format() separately so this does not add arbitrary files to a batch.
pub fn read_encoded(path: &Path) -> Result<Raster, String> {
    // Pillow identifies these formats from the contents, independent
    // of case or a swapped .png / .jpg suffix.
    use io::Read;
    let name: std::path::PathBuf = path
        .components()
        .filter(|c| !matches!(c, std::path::Component::CurDir))
        .collect();
    let invalid = || {
        format!(
            "cannot identify image file {}",
            port::quoted(&name.to_string_lossy())
        )
    };
    let mut file = fs::File::open(path).map_err(|e| e.to_string())?;
    let mut bytes = Vec::new();
    file.by_ref()
        .take(8)
        .read_to_end(&mut bytes)
        .map_err(|e| e.to_string())?;
    if bytes == b"\x89PNG\r\n\x1a\n" {
        // At this stage the reference is still identifying the image.
        // Once it has a chunk header, short image data is an I/O error.
        let mut chunk = [0; 8];
        file.read_exact(&mut chunk).map_err(|_| invalid())?;
        if &chunk[4..] == b"IHDR" {
            let size = u32::from_be_bytes(chunk[..4].try_into().unwrap());
            if size == 13 && file.metadata().is_ok_and(|m| m.len() < 29) {
                return Err("Truncated File Read".into());
            }
        }
        return port::read_png(path);
    }
    if bytes.starts_with(b"II*\x00") || bytes.starts_with(b"MM\x00*") {
        // With a non-TIFF filename the reference opens this with Pillow
        // and converts it to byte RGB, including the high byte of RGB16.
        let mut image = port::read_tiff(path).map_err(|_| invalid())?;
        for v in &mut image.rgb {
            *v = f32::from(((*v * 65535.).round() as u16 >> 8) as u8) / 255.;
        }
        return Ok(image);
    }
    if !bytes.starts_with(&[255, 216, 255]) {
        return Err(invalid());
    }
    file.read_to_end(&mut bytes).map_err(|e| e.to_string())?;
    let decoded = probraw_jpeg12::decode(&bytes).map_err(|e| match e.kind() {
        io::ErrorKind::InvalidData => invalid(),
        io::ErrorKind::Unsupported if e.get_ref().is_none() => invalid(),
        _ => e.to_string(),
    })?;
    let rgb = decoded
        .rgb
        .into_iter()
        .map(|x| f32::from(x) / 255.)
        .collect();
    Ok(Raster {
        width: decoded.width,
        height: decoded.height,
        rgb,
        icc: None,
        software: None,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn short_tiff_headers_match_diagnostics() {
        for (header, expected) in [
            (b"tif".as_slice(), "not a TIFF file: header=b'tif'"),
            (b"PE*\0", "not a TIFF file: header=b'PE*\\x00'"),
            (
                b"'\n\x7f\xff",
                "not a TIFF file: header=b\"'\\n\\x7f\\xff\"",
            ),
            (b"MM\0", "unpack requires a buffer of 2 bytes"),
            (b"II*\0", "unpack requires a buffer of 4 bytes"),
            (b"MM\0+", "unpack requires a buffer of 4 bytes"),
            (b"MM\0+\0\x08\0\x01", "invalid BigTIFF offset size (8, 1)"),
            (b"II+\0\x08\0\0\0", "unpack requires a buffer of 8 bytes"),
            (b"II\x01\x01", "invalid TIFF version=257"),
        ] {
            assert_eq!(tiff_header_error(header).as_deref(), Some(expected));
        }
        assert!(tiff_header_error(b"II*\0\x08\0\0\0").is_none());
        assert!(tiff_header_error(b"MM\0+\0\x08\0\0\0\0\0\0\0\0\0\x10").is_none());
    }
    #[test]
    fn raster_extensions_are_case_insensitive() {
        for name in ["x.JpEg", "índice.JPG", "lote/uno.jpeg"] {
            assert!(format(Path::new(name)) == Some(Format::Jpeg));
        }
        assert!(format(Path::new("x.JPEG.NEF")).is_none());
        assert!(format(Path::new("test.tIFF")) == Some(Format::Tiff));
        assert!(format(Path::new("test.png")) == Some(Format::Png));
    }
}
