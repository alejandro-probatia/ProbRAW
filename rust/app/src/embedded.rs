//! Private desktop worker. Decode camera previews in a separate process,
//! without entering the sensor, recipe, measurement or export pipelines.
use probraw_jpeg12::Decoded;
use std::{
    ffi::OsString,
    io::Write,
    path::Path,
    process::{ExitCode, Stdio},
};

#[path = "../../shared/lanczos.rs"]
mod lanczos;

pub(crate) const LIMIT: u32 = 64 * 1024 * 1024;
pub(crate) enum Source {
    Jpeg(Vec<u8>),
    Bitmap(Decoded),
}

/// Only the primary EXIF orientation is relevant. Never follow offsets into
/// a thumbnail IFD, another JPEG segment or another file.
fn orientation(mut bytes: &[u8]) -> Option<u8> {
    bytes = bytes.strip_prefix(b"\xff\xd8")?;
    while bytes.first() == Some(&0xff) {
        let marker = *bytes.get(1)?;
        if marker == 0xda || marker == 0xd9 {
            break;
        }
        let n = u16::from_be_bytes(bytes.get(2..4)?.try_into().ok()?) as usize;
        let payload = bytes.get(4..2 + n)?;
        bytes = bytes.get(2 + n..)?;
        if marker != 0xe1 {
            continue;
        }
        let Some(ifd) = payload.strip_prefix(b"Exif\0\0") else {
            continue;
        };
        let le = match ifd.get(..4)? {
            b"II*\0" => true,
            b"MM\0*" => false,
            _ => return None,
        };
        let short = |data: &[u8]| {
            if le {
                u16::from_le_bytes([data[0], data[1]])
            } else {
                u16::from_be_bytes([data[0], data[1]])
            }
        };
        let long = |data: &[u8]| {
            let b = [data[0], data[1], data[2], data[3]];
            if le {
                u32::from_le_bytes(b)
            } else {
                u32::from_be_bytes(b)
            }
        };
        let p = long(ifd.get(4..8)?) as usize;
        let entries = ifd.get(p..)?;
        let count = short(entries.get(..2)?) as usize;
        for tag in entries[2..].chunks_exact(12).take(count) {
            if short(tag) == 274 && short(&tag[2..]) == 3 && long(&tag[4..]) == 1 {
                return u8::try_from(short(&tag[8..])).ok();
            }
        }
        break;
    }
    None
}

fn oriented(src: Decoded, tag: u8) -> Decoded {
    if !(2..=8).contains(&tag) {
        return src;
    }
    let (w, h) = (src.width, src.height);
    let (width, height) = if tag >= 5 { (h, w) } else { (w, h) };
    let mut rgb = vec![0; src.rgb.len()];
    for y in 0..h {
        for x in 0..w {
            let a = if matches!(tag, 2 | 3 | 7 | 8) {
                w - 1 - x
            } else {
                x
            };
            let b = if matches!(tag, 3 | 4 | 6 | 7) {
                h - 1 - y
            } else {
                y
            };
            let (u, v) = if tag >= 5 { (b, a) } else { (a, b) };
            let i = (y * w + x) as usize * 3;
            let j = (v * width + u) as usize * 3;
            rgb[j..j + 3].copy_from_slice(&src.rgb[i..i + 3]);
        }
    }
    Decoded { width, height, rgb }
}

fn convert(source: Source, flip: u8, side: u32) -> Option<Decoded> {
    let (src, tag) = match source {
        Source::Jpeg(data) => {
            let tag = orientation(&data).filter(|v| *v > 1).unwrap_or(flip);
            (probraw_jpeg12::decode_draft(&data, side).ok()?, tag)
        }
        Source::Bitmap(image) => (image, flip),
    };
    let image = if side == 220 { oriented(src, tag) } else { src };
    if image.width.max(image.height) <= side {
        return Some(image);
    }
    Some(lanczos::resize(
        &image.rgb,
        image.width as usize,
        image.height as usize,
        side as usize,
    ))
}

fn from_tags(path: &Path, side: u32) -> Option<Decoded> {
    let tags = if side > 512 {
        [
            "-OtherImage",
            "-JpgFromRaw",
            "-PreviewImage",
            "-ThumbnailImage",
        ]
    } else {
        [
            "-PreviewImage",
            "-ThumbnailImage",
            "-OtherImage",
            "-JpgFromRaw",
        ]
    };
    tags.into_iter().find_map(|tag| {
        let bytes =
            crate::raw::read_tags(path, &["-b", tag], Stdio::null(), u64::from(LIMIT) + 1, 4)?;
        if !(16..=LIMIT as usize).contains(&bytes.len()) {
            return None;
        }
        convert(Source::Jpeg(bytes), 0, side)
    })
}

fn extract(path: &Path, side: u32) -> Option<Decoded> {
    if !path.is_absolute() || !path.is_file() || path.metadata().ok()?.len() < 16 {
        return None;
    }
    let camera = || {
        let (data, flip) = crate::libraw::thumbnail(path)?;
        convert(data, flip, side)
    };
    // The pinned Windows rawpy lacks extract_thumb. Prefer the same EXIF
    // tags there, retaining a native fallback on installations without it.
    if cfg!(windows) {
        from_tags(path, side).or_else(camera)
    } else {
        camera().or_else(|| from_tags(path, side))
    }
}

// An internal protocol with a fixed shape, separate from public subcommands.
pub(crate) fn worker(args: &[OsString]) -> Option<ExitCode> {
    let [_, marker, file] = args else { return None };
    if marker != "--probraw-desktop-thumbnail"
        || std::env::var("PROBRAW_NATIVE_ONLY").as_deref() != Ok("1")
    {
        return None;
    }
    let side = match std::env::var("PROBRAW_DESKTOP_THUMB").ok()?.as_str() {
        "strip" => 220,
        "provisional" => 2600,
        _ => return None,
    };
    let Some(image) = extract(Path::new(file), side) else {
        return Some(ExitCode::FAILURE);
    };
    let mut out = std::io::stdout().lock();
    let result = out
        .write_all(&image.width.to_le_bytes())
        .and_then(|_| out.write_all(&image.height.to_le_bytes()))
        .and_then(|_| out.write_all(&image.rgb));
    Some(if result.is_ok() {
        ExitCode::SUCCESS
    } else {
        ExitCode::FAILURE
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn strip_rotates_exactly_once_and_viewer_keeps_camera_axes() {
        let image = || {
            Source::Bitmap(Decoded {
                width: 3,
                height: 2,
                rgb: (1..=6).flat_map(|i| [i; 3]).collect(),
            })
        };
        for (tag, expected) in [
            (1, [1, 2, 3, 4, 5, 6]),
            (2, [3, 2, 1, 6, 5, 4]),
            (3, [6, 5, 4, 3, 2, 1]),
            (4, [4, 5, 6, 1, 2, 3]),
            (5, [1, 4, 2, 5, 3, 6]),
            (6, [4, 1, 5, 2, 6, 3]),
            (7, [6, 3, 5, 2, 4, 1]),
            (8, [3, 6, 2, 5, 1, 4]),
        ] {
            let tile = convert(image(), tag, 220).unwrap();
            assert_eq!(
                tile.rgb,
                expected
                    .into_iter()
                    .flat_map(|n| [n; 3])
                    .collect::<Vec<_>>()
            );
            assert_eq!(tile.width, if tag > 4 { 2 } else { 3 });
            assert_eq!(convert(image(), tag, 2600).unwrap().width, 3);
        }
    }
    #[test]
    fn exif_is_limited_to_its_segment() {
        let data=b"\xff\xd8\xff\xe1\x00\x1eExif\0\0II*\0\x08\0\0\0\x01\0\x12\x01\x03\0\x01\0\0\0\x06\0\0\0";
        assert_eq!(orientation(data), Some(6));
        for n in 0..data.len() {
            assert_eq!(orientation(&data[..n]), None);
        }
    }
}
