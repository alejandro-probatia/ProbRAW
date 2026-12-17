//! Decode an 8-bit JPEG using the scanline API. Keep the
//! original's distinction between a short marker, a partial scan and a
//! decoder error. EXIF orientation is not applied on this path.
use super::Decoded;
use std::io::{
    self,
    ErrorKind::{InvalidData, UnexpectedEof, Unsupported},
};

unsafe extern "C" {
    fn probraw_read_jpeg(
        data: *const u8,
        size: usize,
        width: usize,
        height: usize,
        channels: usize,
        denominator: u32,
        dst: *mut u8,
        pending: *mut usize,
    ) -> i32;
}

// Image.open parses segments up to the first SOS before constructing the
// decoder. Once a length is present, its payload must be entirely readable.
fn frame(data: &[u8]) -> io::Result<(u32, u32, usize)> {
    if !data.starts_with(&[255, 216, 255]) {
        return Err(InvalidData.into());
    }
    let mut frame = None;
    let mut tail = &data[2..];
    while let Some(i) = tail.iter().position(|&b| b == 255) {
        tail = &tail[i + 1..];
        while let Some(next) = tail.strip_prefix(&[255]) {
            tail = next;
        }
        let Some((&marker, rest)) = tail.split_first() else {
            break;
        };
        tail = rest;
        match marker {
            0 | 1 | 0xd0..=0xd9 => continue,
            0xc0..=0xcf | 0xda..=0xfe => {}
            _ => return Err(InvalidData.into()),
        }
        let &[a, b, ..] = tail else {
            return Err(InvalidData.into());
        };
        let length = u16::from_be_bytes([a, b]) as usize;
        if length < 2 {
            return Err(InvalidData.into());
        }
        let Some(payload) = tail.get(2..length) else {
            return Err(io::Error::new(UnexpectedEof, "Truncated File Read"));
        };
        tail = &tail[length..];
        if marker == 0xda {
            return frame.ok_or_else(|| InvalidData.into());
        }
        if matches!(marker,0xc0..=0xc3|0xc5..=0xc7|0xc9..=0xcb|0xcd..=0xcf) {
            let &[bits, h1, h2, w1, w2, n, ..] = payload else {
                return Err(InvalidData.into());
            };
            if bits != 8 {
                return Err(Unsupported.into());
            }
            let width = u32::from(u16::from_be_bytes([w1, w2]));
            let height = u32::from(u16::from_be_bytes([h1, h2]));
            if width == 0
                || height == 0
                || !matches!(n, 1 | 3 | 4)
                || payload.len() < 6 + 3 * n as usize
            {
                return Err(InvalidData.into());
            }
            frame = Some((width, height, if n == 4 { 4 } else { 3 }));
        }
    }
    if frame.is_some() && cfg!(pillow13) {
        return Err(io::Error::other("cannot load this image"));
    }
    Err(InvalidData.into())
}

pub fn decode(data: &[u8]) -> io::Result<Decoded> {
    decode_draft(data, 0)
}

/// JPEG draft decoding for a square preview, matching Image.draft("RGB", (side, side)).
/// Full-resolution callers always use a 1:1 IDCT. Check the original size first.
pub fn decode_draft(data: &[u8], side: u32) -> io::Result<Decoded> {
    let (width, height, channels) = frame(data)?;
    let count = width.checked_mul(height).ok_or(InvalidData)?;
    // The limit is twice the reference's MAX_IMAGE_PIXELS.
    if count > 178_956_970 {
        return Err(InvalidData.into());
    }
    let limit = width.min(height).checked_div(side).unwrap_or(1);
    let denominator = [8, 4, 2].into_iter().find(|&d| d <= limit).unwrap_or(1);
    let width = width.div_ceil(denominator);
    let height = height.div_ceil(denominator);
    let count = width * height;
    let mut rgb = vec![0; count as usize * channels];
    let mut pending = 0;
    // SAFETY: data and the destination live for the complete call. The C
    // shim checks output geometry and channels before writing any scanline.
    let status = unsafe {
        probraw_read_jpeg(
            data.as_ptr(),
            data.len(),
            width as usize,
            height as usize,
            channels,
            denominator,
            rgb.as_mut_ptr(),
            &mut pending,
        )
    };
    match status {
        0 => {}
        1 => {
            return Err(io::Error::new(
                UnexpectedEof,
                format!("image file is truncated ({pending} bytes not processed)"),
            ));
        }
        _ => {
            return Err(io::Error::other(
                "broken data stream when reading image file",
            ));
        }
    }
    if channels == 4 {
        // Pillow opens Adobe JPEG as CMYK;I. The complement of each ink
        // channel is multiplied by the complement of black, rounded to u8.
        for i in 0..count as usize {
            let k = u16::from(rgb[4 * i + 3]);
            for c in 0..3 {
                rgb[3 * i + c] = ((u16::from(rgb[4 * i + c]) * k + 127) / 255) as u8;
            }
        }
        rgb.truncate(count as usize * 3);
    }
    Ok(Decoded { width, height, rgb })
}

#[cfg(test)]
mod tests {
    #[test]
    fn short_marker_payload_is_a_read_error() {
        let err = super::decode(b"\xff\xd8\xff\xe0\x00\x10").unwrap_err();
        assert_eq!(err.kind(), std::io::ErrorKind::UnexpectedEof);
        assert_eq!(err.to_string(), "Truncated File Read");
    }

    #[test]
    fn oversized_frame_does_not_allocate_a_raster() {
        let data = b"\xff\xd8\xff\xc0\x00\x0b\x08\xff\xff\xff\xff\x01\x01\x11\x00\xff\xda\x00\x02";
        assert!(super::frame(data).is_ok());
        assert_eq!(
            super::decode(data).unwrap_err().kind(),
            std::io::ErrorKind::InvalidData
        );
    }

    #[test]
    fn reject_empty_invalid_and_incomplete_headers() {
        for data in [&[][..], b"xyz", &[255, 216, 255], &[255, 216, 255, 217]] {
            assert!(super::decode(data).is_err());
        }
        let jpeg12 = crate::encode(&[0, 2048, 4095], 1).unwrap();
        assert_eq!(
            super::decode(&jpeg12).unwrap_err().kind(),
            std::io::ErrorKind::Unsupported
        );
    }
}
