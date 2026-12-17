//! File and pixel utilities used by the native developer.
#![forbid(unsafe_code)]

use unicode_general_category::{GeneralCategory as G, get_general_category};

/// Match repr(str) in Python 3.12, including its Unicode 15 printable categories.
pub fn quoted(value: &str) -> String {
    let quote = if value.contains('\'') && !value.contains('"') {
        '"'
    } else {
        '\''
    };
    let mut s = String::with_capacity(value.len() + 2);
    s.push(quote);
    for c in value.chars() {
        match c {
            '\t' => s.push_str("\\t"),
            '\n' => s.push_str("\\n"),
            '\r' => s.push_str("\\r"),
            ' ' => s.push(' '),
            '\\' => s.push_str("\\\\"),
            c if c == quote => {
                s.push('\\');
                s.push(c);
            }
            c if matches!(
                get_general_category(c),
                G::Control
                    | G::Format
                    | G::PrivateUse
                    | G::Unassigned
                    | G::SpaceSeparator
                    | G::LineSeparator
                    | G::ParagraphSeparator
                    | G::Surrogate
            ) =>
            {
                let n = c as u32;
                s.push_str(&match n {
                    0..=255 => format!("\\x{n:02x}"),
                    256..=65535 => format!("\\u{n:04x}"),
                    _ => format!("\\U{n:08x}"),
                });
            }
            _ => s.push(c),
        }
    }
    s.push(quote);
    s
}

pub fn normalize_tiff_compression(compression: Option<String>) -> Result<Option<String>, String> {
    let Some(original) = compression.filter(|s| !s.is_empty()) else {
        return Ok(None);
    };
    let key = original
        .trim_matches(|c: char| c.is_whitespace() || ('\u{1c}'..='\u{1f}').contains(&c))
        .to_lowercase()
        .replace([' ', '-'], "_");
    let name = match key.as_str() {
        "none" | "uncompressed" | "sin_compresion" => return Ok(None),
        "zip" | "deflate" | "adobe_deflate" | "zlib" => "adobe_deflate",
        "lzw" => "lzw",
        "jpeg" | "jpg" => "jpeg",
        "zstd" | "zfs" => "zstd",
        _ => {
            return Err(format!(
                "ValueError: Compresion TIFF no soportada: {}. Valores: none, zip, lzw, jpeg, zstd",
                quoted(&original)
            ));
        }
    };
    Ok(Some(name.into()))
}

pub fn tiff_compression_for_metadata(compression: Option<String>) -> Result<String, String> {
    Ok(normalize_tiff_compression(compression)?.unwrap_or_else(|| "none".into()))
}

#[cfg(test)]
mod compression_tests {
    use super::*;
    #[test]
    fn aliases_and_white_space() {
        assert_eq!(
            normalize_tiff_compression(Some("\u{1c}Adobe Deflate\u{a0}".into())),
            Ok(Some("adobe_deflate".into()))
        );
        assert_eq!(normalize_tiff_compression(Some("".into())), Ok(None));
        assert!(normalize_tiff_compression(Some(" ".into())).is_err());
        assert_eq!(tiff_compression_for_metadata(None), Ok("none".into()));
    }
    #[test]
    fn repr_uses_printable_unicode() {
        assert_eq!(quoted("l'été\u{200b}\r\n📷"), "\"l'été\\u200b\\r\\n📷\"");
        assert_eq!(
            quoted("\u{e000}\u{10ffff}\u{7f}"),
            "'\\ue000\\U0010ffff\\x7f'"
        );
    }
}
use sha2::{Digest, Sha256};
use std::{
    fs,
    io::{self, BufReader, Read},
    path::{Path, PathBuf},
};
use tiff::{
    ColorType,
    decoder::{Decoder, DecodingResult},
    tags::Tag,
};

pub fn sha256_file(path: &Path) -> io::Result<String> {
    let mut file = fs::File::open(path)?;
    let mut hash = Sha256::new();
    let mut buf = [0_u8; 65536];
    loop {
        let n = file.read(&mut buf)?;
        if n == 0 {
            break;
        }
        hash.update(&buf[..n]);
    }
    Ok(format!("{:x}", hash.finalize()))
}

pub fn versioned_output_path(path: &Path, separator: &str, width: usize) -> io::Result<PathBuf> {
    if !path.try_exists()? {
        return Ok(path.into());
    }
    let stem = path.file_stem().ok_or(io::ErrorKind::InvalidInput)?;
    for index in 2_u64.. {
        let mut name = stem.to_owned();
        name.push(format!("{separator}{index:0width$}"));
        if let Some(ext) = path.extension() {
            name.push(".");
            name.push(ext);
        }
        let candidate = path.with_file_name(name);
        if !candidate.try_exists()? {
            return Ok(candidate);
        }
    }
    Err(io::Error::other(
        "No se pudo generar una ruta versionada de salida",
    ))
}

pub fn resolve_tiff_maxworkers(
    explicit: Option<i32>,
    compression: Option<String>,
) -> Result<Option<usize>, String> {
    if normalize_tiff_compression(compression)?.is_none() {
        return Ok(None);
    }
    let n = explicit.or_else(|| {
        std::env::var("PROBRAW_TIFF_MAXWORKERS")
            .ok()?
            .trim()
            .parse()
            .ok()
    });
    Ok(n.filter(|v| *v > 0).map(|v| v as usize))
}

#[derive(Debug)]
pub struct Raster {
    pub width: u32,
    pub height: u32,
    pub rgb: Vec<f32>,
    pub icc: Option<Vec<u8>>,
    pub software: Option<String>,
}

fn rgb_samples<T: Copy>(samples: &[T], step: usize, convert: impl Fn(T) -> f32) -> Vec<f32> {
    let mut rgb = Vec::with_capacity(samples.len() / step * 3);
    for pixel in samples.chunks_exact(step) {
        if step < 3 {
            rgb.extend([convert(pixel[0]); 3]);
        } else {
            rgb.extend(pixel[..3].iter().copied().map(&convert));
        }
    }
    rgb
}

/// Convert the first frame to RGB as in Pillow.convert("RGB"). Transparency
/// is discarded without compositing. Do not silently rescale a 16-bit gray.
pub fn read_png(path: &Path) -> Result<Raster, String> {
    use png::{BitDepth, ColorType as PngColor};
    let file = fs::File::open(path).map_err(|e| e.to_string())?;
    let mut decoder = png::Decoder::new(BufReader::new(file));
    decoder.set_transformations(png::Transformations::EXPAND);
    let mut reader = decoder.read_info().map_err(|e| e.to_string())?;
    let size = reader.output_buffer_size();
    if size > 256 * 1024 * 1024 || reader.info().animation_control.is_some() {
        return Err("PNG demasiado grande o animado".into());
    }
    let mut data = vec![0; size];
    let info = reader.next_frame(&mut data).map_err(|e| e.to_string())?;
    let channels = match info.color_type {
        PngColor::Grayscale => 1,
        PngColor::GrayscaleAlpha => 2,
        PngColor::Rgb => 3,
        PngColor::Rgba => 4,
        _ => return Err("PNG sin expandir".into()),
    };
    if info.bit_depth != BitDepth::Eight {
        return Err("Se requiere PNG de 8 bits por canal".into());
    }
    let rgb = rgb_samples(&data[..info.buffer_size()], channels, |v| {
        f32::from(v) / 255.
    });
    Ok(Raster {
        width: info.width,
        height: info.height,
        rgb,
        icc: None,
        software: None,
    })
}

// The 0.80 SDK appends an IFD containing only tag 52545. It is not
// a second image. Check structure and JUMBF header without loading the
// manifest or making any claims about the validity of the signature.
fn manifest_directory<R: Read + io::Seek>(decoder: &mut Decoder<R>) -> Option<bool> {
    let next = decoder.image_ifd().directory().next()?;
    let directory = decoder.read_directory(next).ok()?;
    let tag = Tag::from_u16_exhaustive(52545);
    let entry = directory.get(tag)?;
    if directory.next().is_some()
        || directory.len() != 1
        || entry.field_type() != tiff::tags::Type::UNDEFINED
        || entry.count() < 8
    {
        return Some(false);
    }
    let mut header = [0u8; 8];
    let read = decoder
        .read_directory_tags(&directory)
        .find_tag_bytes(tag, &mut header, 0)
        .ok()??;
    Some(read == 8 && &header[4..] == b"jumb")
}

pub fn read_tiff(path: &Path) -> Result<Raster, String> {
    let file = fs::File::open(path).map_err(|e| e.to_string())?;
    let mut decoder = Decoder::new(BufReader::new(file)).map_err(|e| e.to_string())?;
    let (width, height) = decoder.dimensions().map_err(|e| e.to_string())?;
    let channels = match (
        decoder.colortype().ok(),
        decoder.get_tag_u32(Tag::PhotometricInterpretation).ok(),
    ) {
        (Some(ColorType::Gray(8 | 16 | 32)), Some(1)) => 1,
        (Some(ColorType::RGB(8 | 16 | 32)), Some(2)) => 3,
        (Some(ColorType::RGBA(8 | 16 | 32)), Some(2)) => 4,
        _ => return Err("Se requiere un TIFF en gris, RGB o RGBA".into()),
    };
    if (decoder.more_images() && manifest_directory(&mut decoder) != Some(true))
        || decoder.get_tag_u32(Tag::PlanarConfiguration).unwrap_or(1) != 1
        || !matches!(
            decoder.get_tag_u32(Tag::Compression).unwrap_or(1),
            1 | 5 | 8 | 32946 | 50000
        )
        || u64::from(width) * u64::from(height) > 100_000_000
    {
        return Err("TIFF multipágina, tamaño, organización o compresión no admitidos".into());
    }
    let mut limits = tiff::decoder::Limits::default();
    limits.decoding_buffer_size = 512 * 1024 * 1024;
    // The linear writer emits one strip per page, also for full-size NEF output.
    limits.intermediate_buffer_size = limits.decoding_buffer_size;
    let mut decoder = decoder.with_limits(limits);
    let icc = decoder.get_tag_u8_vec(Tag::IccProfile).ok();
    let software = decoder.get_tag_ascii_string(Tag::Software).ok();
    let data = decoder.read_image().map_err(|e| e.to_string())?;

    let rgb = match data {
        DecodingResult::U8(values) => rgb_samples(&values, channels, |v| f32::from(v) / 255.),
        DecodingResult::U16(values) => rgb_samples(&values, channels, |v| f32::from(v) / 65535.),
        DecodingResult::F32(values) if values.iter().all(|v| v.is_finite()) => {
            rgb_samples(&values, channels, |v| v.clamp(0., 1.))
        }
        _ => return Err("Se requieren muestras u8, u16 o float32 finitas".into()),
    };
    if rgb.len() as u64 != u64::from(width) * u64::from(height) * 3 {
        return Err("Longitud de muestras TIFF incorrecta".into());
    }
    Ok(Raster {
        width,
        height,
        rgb,
        icc,
        software,
    })
}

pub fn quantize(sample: f32) -> u16 {
    (sample.clamp(0., 1.) * 65535.).round_ties_even() as u16
}

pub fn render_sample(x: f32, exposure: f32, curve: Curve) -> f32 {
    let v = (x.clamp(0., 1.) * exposure).clamp(0., 1.);
    match curve {
        Curve::Linear => v,
        Curve::Srgb if v <= 0.0031308 => 12.92 * v,
        Curve::Srgb => (v.powf((1.0_f64 / 2.4) as f32) * 1.055 - 0.055).clamp(0., 1.),
        Curve::Gamma(inverse) => v.powf(inverse).clamp(0., 1.),
    }
}

#[derive(Clone, Copy)]
pub enum Curve {
    Linear,
    Srgb,
    Gamma(f32),
}

// TIFF 6.0, section 13. Match imagecodecs 2026.5.10, including the byte
// after an EOI that ends on a byte boundary. Other encoders clear early.
fn lzw_strip(input: &[u8]) -> Vec<u8> {
    use std::collections::HashMap;
    let mut bytes = Vec::new();
    let (mut buffer, mut pending) = (0u32, 0u32);
    let mut push = |code: u16, width: u32| {
        buffer = (buffer << width) | u32::from(code);
        pending += width;
        while pending >= 8 {
            pending -= 8;
            bytes.push((buffer >> pending) as u8);
        }
    };
    let mut table = HashMap::with_capacity(4096);
    let mut width = 9;
    push(256, width);
    if let Some((&first, rest)) = input.split_first() {
        let mut prefix = u16::from(first);
        for &byte in rest {
            if let Some(&code) = table.get(&(prefix, byte)) {
                prefix = code;
                continue;
            }
            push(prefix, width);
            table.insert((prefix, byte), 258 + table.len() as u16);
            prefix = u16::from(byte);
            match table.len() + 258 {
                512 | 1024 | 2048 => width += 1,
                4096 => {
                    push(256, width);
                    table.clear();
                    width = 9;
                }
                _ => {}
            }
        }
        push(prefix, width);
        if matches!(table.len() + 258, 511 | 1023 | 2047) {
            width += 1;
        }
    }
    push(257, width);
    bytes.push((buffer << (8 - pending)) as u8);
    bytes
}

fn encode_strip(buf: Vec<u8>, codec: u16) -> io::Result<Vec<u8>> {
    match codec {
        1 => Ok(buf),
        5 => Ok(lzw_strip(&buf)),
        8 => {
            let level =
                libdeflater::CompressionLvl::new(6).map_err(|_| io::ErrorKind::InvalidInput)?;
            let mut coder = libdeflater::Compressor::new(level);
            let mut data = vec![0; coder.zlib_compress_bound(buf.len())];
            let size = coder
                .zlib_compress(&buf, &mut data)
                .map_err(|_| io::Error::other("deflate"))?;
            data.truncate(size);
            Ok(data)
        }
        50000 => zstd::bulk::compress(&buf, 3),
        _ => Err(io::ErrorKind::Unsupported.into()),
    }
}

fn longs(values: &[u32]) -> Vec<u8> {
    values.iter().flat_map(|n| n.to_le_bytes()).collect()
}

/// Classic little-endian TIFF, contiguous RGB strips. Write values after the IFD
/// in tag order and align the first strip to 16 bytes as in the reference.
pub fn tiff16_bytes(
    image: &Raster,
    icc: Option<&[u8]>,
    compression: Option<String>,
    software: &str,
) -> io::Result<Vec<u8>> {
    tiff16_with_encoder(image, icc, compression, software, None)
}

/// A local application can provide a native 12-bit strip encoder. The
/// TIFF container stays independent of both the codec and the Python module.
pub type JpegEncoder = fn(&[i16], u32) -> io::Result<Vec<u8>>;
pub fn tiff16_with_encoder(
    image: &Raster,
    icc: Option<&[u8]>,
    compression: Option<String>,
    software: &str,
    jpeg: Option<JpegEncoder>,
) -> io::Result<Vec<u8>> {
    tiff16_with_workers(image, icc, compression, software, jpeg, None)
}

/// Split on strip boundaries. Each worker owns a contiguous range and
/// joins in source order so the IFD, offsets and payload are deterministic.
fn strips(
    samples: &[f32],
    stride: usize,
    limit: Option<usize>,
    encode: impl Fn(&[f32]) -> io::Result<Vec<u8>> + Sync,
) -> io::Result<Vec<Vec<u8>>> {
    let count = samples.len().div_ceil(stride);
    let auto = || {
        std::env::var("TIFFFILE_NUM_THREADS")
            .ok()
            .and_then(|n| n.trim().parse::<i32>().ok())
            .map(|n| n.max(1) as usize)
            .unwrap_or_else(|| {
                (std::thread::available_parallelism()
                    .map(usize::from)
                    .unwrap_or(1)
                    / 2)
                .clamp(1, 32)
            })
    };
    let workers = limit.filter(|&n| n > 0).unwrap_or_else(auto).min(count);
    let run = |part: &[f32]| {
        part.chunks(stride)
            .map(&encode)
            .collect::<io::Result<Vec<_>>>()
    };
    if workers < 2 {
        return run(samples);
    }
    std::thread::scope(|scope| {
        let mut jobs = Vec::with_capacity(workers - 1);
        let mut remaining = samples;
        // The calling thread participates and counts towards the limit.
        for worker in 0..workers - 1 {
            let n = count / workers + usize::from(worker < count % workers);
            let (part, tail) = remaining.split_at(n * stride);
            remaining = tail;
            let run = &run;
            jobs.push(std::thread::Builder::new().spawn_scoped(scope, move || run(part))?);
        }
        let last = run(remaining);
        let mut output = Vec::with_capacity(count);
        for job in jobs {
            output.extend(
                job.join()
                    .map_err(|_| io::Error::other("TIFF strip worker failed"))??,
            );
        }
        output.extend(last?);
        Ok(output)
    })
}

/// The thread count is a per-image upper bound. An uncompressed image
/// forms a single strip, independent of the requested limit.
pub fn tiff16_with_workers(
    image: &Raster,
    icc: Option<&[u8]>,
    compression: Option<String>,
    software: &str,
    jpeg: Option<JpegEncoder>,
    maxworkers: Option<usize>,
) -> io::Result<Vec<u8>> {
    let Raster {
        width, height, rgb, ..
    } = image;
    let size = u64::from(*width) * u64::from(*height);
    if size == 0
        || size > (u32::MAX / 6) as u64
        || size * 3 != rgb.len() as u64
        || software.contains('\0')
    {
        return Err(io::ErrorKind::InvalidInput.into());
    }
    let codec: u16 = match normalize_tiff_compression(compression)
        .map_err(io::Error::other)?
        .as_deref()
    {
        None => 1,
        Some("adobe_deflate") => 8,
        Some("lzw") => 5,
        Some("jpeg") if jpeg.is_some() => 7,
        Some("zstd") => 50000,
        _ => return Err(io::ErrorKind::Unsupported.into()),
    };
    let rows = if codec == 1 {
        *height
    } else {
        let n = 262144 / (*width * 6);
        if codec == 7 {
            if n > *height {
                *height
            } else {
                n.max(1).next_multiple_of(16)
            }
        } else {
            n.clamp(1, *height)
        }
    };
    let strips = strips(
        rgb,
        rows as usize * *width as usize * 3,
        maxworkers,
        |chunk| {
            if codec == 7 {
                // imagecodecs retains the low 12 bits of uint16 input.
                let samples: Vec<i16> =
                    chunk.iter().map(|&x| (quantize(x) & 4095) as i16).collect();
                let encode = jpeg.ok_or(io::ErrorKind::Unsupported)?;
                return encode(&samples, *width);
            }
            let raw = chunk
                .iter()
                .flat_map(|&v| quantize(v).to_le_bytes())
                .collect();
            encode_strip(raw, codec)
        },
    )?;
    let counts: Vec<_> = strips
        .iter()
        .map(|strip| u32::try_from(strip.len()).map_err(io::Error::other))
        .collect::<io::Result<_>>()?;
    let bits = if codec == 7 { 12 } else { 16 };
    let mut tags: Vec<(u16, u16, Vec<u8>)> = vec![
        (256, 4, longs(&[*width])),
        (257, 4, longs(&[*height])),
        (258, 3, vec![bits, 0, bits, 0, bits, 0]),
        (259, 3, codec.to_le_bytes().to_vec()),
        (262, 3, vec![if codec == 7 { 6 } else { 2 }, 0]),
        (273, 4, vec![0; 4 * strips.len()]),
        (277, 3, vec![3, 0]),
        (278, 4, longs(&[rows])),
        (279, 4, longs(&counts)),
        (282, 5, longs(&[1, 1])),
        (283, 5, longs(&[1, 1])),
        (284, 3, vec![1, 0]),
        (296, 3, vec![1, 0]),
        (305, 2, format!("{software}\0").into_bytes()),
    ];
    if codec == 7 {
        tags.push((530, 3, vec![2, 0, 2, 0]));
        tags.push((
            532,
            5,
            longs(&[0, 1, 255, 1, 128, 1, 255, 1, 128, 1, 255, 1]),
        ));
    }
    if let Some(profile) = icc.filter(|b| !b.is_empty()) {
        tags.push((34675, 1, profile.into()));
    }
    let ifd_end = 8 + 2 + tags.len() * 12 + 4;
    let strip_start = (ifd_end
        + tags
            .iter()
            .filter(|(_, _, b)| b.len() > 4)
            .map(|(_, _, b)| b.len().next_multiple_of(2))
            .sum::<usize>())
    .next_multiple_of(16);
    let mut pos = u32::try_from(strip_start).map_err(io::Error::other)?;
    let mut offsets = Vec::with_capacity(strips.len());
    for bytes in counts {
        offsets.push(pos);
        pos = pos.checked_add(bytes).ok_or(io::ErrorKind::InvalidInput)?;
    }
    let mut result = Vec::with_capacity(pos as usize);
    result.extend_from_slice(b"II\x2a\x00\x08\x00\x00\x00");
    result.extend_from_slice(&(tags.len() as u16).to_le_bytes());
    let mut extra = Vec::new();
    for (tag, typ, mut bytes) in tags {
        if tag == 273 {
            bytes = longs(&offsets);
        }
        result.extend_from_slice(&tag.to_le_bytes());
        result.extend_from_slice(&typ.to_le_bytes());
        let unit = match typ {
            3 => 2,
            4 => 4,
            5 => 8,
            _ => 1,
        };
        result.extend_from_slice(&((bytes.len() / unit) as u32).to_le_bytes());
        if bytes.len() <= 4 {
            bytes.resize(4, 0);
            result.extend_from_slice(&bytes);
        } else {
            result.extend_from_slice(&((ifd_end + extra.len()) as u32).to_le_bytes());
            extra.extend_from_slice(&bytes);
            if extra.len() % 2 != 0 {
                extra.push(0);
            }
        }
    }
    result.extend_from_slice(&0u32.to_le_bytes());
    result.extend_from_slice(&extra);
    result.resize(strip_start, 0);
    for strip in strips {
        result.extend_from_slice(&strip);
    }
    Ok(result)
}

#[cfg(test)]
mod manifest_tests {
    use super::*;
    use std::io::Cursor;

    #[test]
    fn only_a_terminal_manifest_is_not_a_second_image() {
        let base =
            fs::read(Path::new(env!("CARGO_MANIFEST_DIR")).join("../fixtures/images/ramp.tiff"))
                .unwrap();
        assert_eq!(&base[..4], b"II*\0");
        let u32_at = |bytes: &[u8]| u32::from_le_bytes(bytes[..4].try_into().unwrap()) as usize;
        let first = u32_at(&base[4..]);
        let count = u16::from_le_bytes(base[first..first + 2].try_into().unwrap()) as usize;
        let pointer = first + 2 + count * 12;
        let mut bytes = base.to_vec();
        let offset = bytes.len() as u32;
        bytes[pointer..pointer + 4].copy_from_slice(&offset.to_le_bytes());
        bytes.extend(1u16.to_le_bytes());
        bytes.extend(52545u16.to_le_bytes());
        bytes.extend(7u16.to_le_bytes());
        bytes.extend(8u32.to_le_bytes());
        bytes.extend((offset + 18).to_le_bytes());
        bytes.extend(0u32.to_le_bytes());
        bytes.extend(b"\x00\x00\x00\x08jumb");
        let accepted = |bytes: &[u8]| {
            let mut decoder = Decoder::new(Cursor::new(bytes)).unwrap();
            assert!(decoder.more_images());
            manifest_directory(&mut decoder) == Some(true)
        };
        assert!(accepted(&bytes));
        for index in [2, 4, 14, 25] {
            let mut altered = bytes.clone();
            altered[offset as usize + index] ^= 1;
            assert!(!accepted(&altered));
        }
        // An actual second image directory is never treated as metadata.
        bytes.truncate(offset as usize);
        bytes.extend_from_slice(&base[first..]);
        assert!(!accepted(&bytes));
    }
}
