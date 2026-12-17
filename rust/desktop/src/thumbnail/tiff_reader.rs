//! Packed TIFF thumbnails. Decode in strips, including large RGB16 camera
//! exports. Do not use these display values in the linear image pipeline.
use super::{Frame, frame, lanczos, resize};
use std::{
    fs::File,
    io::{BufReader, Read},
    path::Path,
};
use tiff::{
    decoder::{ChunkType, Decoder},
    tags::{ByteOrder, Tag},
};

type Reader = Decoder<BufReader<File>>;
const MAX_PIXELS: u64 = 100_000_000;
const MAX_CHUNK: usize = 256 * 1024 * 1024;

fn tag(src: &mut Reader, name: Tag, default: u16) -> Option<u16> {
    Some(src.find_tag_unsigned(name).ok()?.unwrap_or(default))
}

struct Layout {
    channels: usize,
    bytes: usize,
    alpha: u16,
}

impl Layout {
    fn from(src: &mut Reader) -> Option<Self> {
        let colors = match src.get_tag_u32(Tag::PhotometricInterpretation).ok()? {
            0 | 1 => 1,
            2 => 3,
            _ => return None,
        };
        let channels = usize::from(tag(src, Tag::SamplesPerPixel, 1)?);
        let alpha = match channels.checked_sub(colors)? {
            0 => 0,
            1 => match tag(src, Tag::ExtraSamples, 0)? {
                mode @ (1 | 2) => mode,
                _ => return None,
            },
            _ => return None,
        };
        let bits = src.get_tag_u16_vec(Tag::BitsPerSample).ok()?;
        let &depth = bits.first()?;
        if !matches!(depth, 8 | 16)
            || !(bits.len() == 1 || bits.len() == channels)
            || bits.iter().any(|&n| n != depth)
            || tag(src, Tag::PlanarConfiguration, 1)? != 1
            || tag(src, Tag::FillOrder, 1)? != 1
            || src
                .find_tag_unsigned_vec::<u16>(Tag::SampleFormat)
                .ok()?
                .is_some_and(|v| v.iter().any(|&n| n != 1))
        {
            return None;
        }
        Some(Self {
            channels,
            bytes: usize::from(depth / 8),
            alpha,
        })
    }

    fn convert(&self, row: &[u8], order: ByteOrder, dest: &mut [u8]) {
        let high = usize::from(self.bytes == 2 && order == ByteOrder::LittleEndian);
        for (s, d) in row
            .chunks_exact(self.channels * self.bytes)
            .zip(dest.chunks_exact_mut(3))
        {
            let sample = |i: usize| s[i * self.bytes + high];
            if self.channels < 3 {
                d.fill(sample(0));
            } else {
                d.copy_from_slice(&[sample(0), sample(1), sample(2)]);
            }
            if self.alpha != 0 {
                let a = sample(self.channels - 1);
                for c in d {
                    *c = if self.alpha == 1 {
                        c.saturating_add(255 - a)
                    } else {
                        ((u32::from(*c) * u32::from(a) + 255 * u32::from(255 - a) + 127) / 255)
                            as u8
                    };
                }
            }
        }
    }
}

pub(super) fn rgb_tiff(path: &Path, side: usize) -> Option<Frame> {
    let mut src = Decoder::new(BufReader::new(File::open(path).ok()?)).ok()?;
    let (w, h) = src.dimensions().ok()?;
    if w == 0 || h == 0 || w.max(h) > 100_000 || u64::from(w) * u64::from(h) > MAX_PIXELS {
        return None;
    }
    let (w, h) = (w as usize, h as usize);
    let layout = Layout::from(&mut src)?;
    let rotation = tag(&mut src, Tag::Orientation, 1)?;
    let stride = w * layout.channels * layout.bytes;
    let strips = src.get_chunk_type() == ChunkType::Strip;
    // An uncompressed RGB16 photograph can be one strip exceeding 256 MiB.
    // Only bypass the decoder for a verified, contiguous unsigned raster.
    if strips
        && src.strip_count().ok()? == 1
        && tag(&mut src, Tag::Compression, 1)? == 1
        && tag(&mut src, Tag::Predictor, 1)? == 1
        && src.get_tag_u32(Tag::PhotometricInterpretation).ok()? != 0
    {
        let offset = src.get_tag_u64(Tag::StripOffsets).ok()?;
        let size = src.get_tag_u64(Tag::StripByteCounts).ok()?;
        if size != (stride * h) as u64
            || offset.checked_add(size)? > src.inner().get_ref().metadata().ok()?.len()
        {
            return None;
        }
        let order = src.byte_order();
        src.goto_offset_u64(offset).ok()?;
        let mut row = vec![0; stride];
        return thumbnail(w, h, side, rotation, |dest| {
            src.inner().read_exact(&mut row).ok()?;
            layout.convert(&row, order, dest);
            Some(())
        });
    }
    // Compressed strips use the TIFF decoder (predictor, endian conversion,
    // WhiteIsZero, etc). For tiled inputs retain the bounded whole-image path.
    let mut buffer = Vec::new();
    let mut pos = 0;
    let mut index = 0;
    let count = if strips { src.strip_count().ok()? } else { 1 };
    thumbnail(w, h, side, rotation, |dest| {
        if pos == buffer.len() {
            if index >= count {
                return None;
            }
            let rows = if strips {
                let (cols, rows) = src.chunk_data_dimensions(index);
                if cols as usize != w {
                    return None;
                }
                rows as usize
            } else {
                h
            };
            let len = stride.checked_mul(rows)?;
            if len > MAX_CHUNK || rows == 0 {
                return None;
            }
            buffer.resize(len, 0);
            if strips {
                src.read_chunk_bytes(index, &mut buffer).ok()?;
            } else {
                src.read_image_bytes(&mut buffer).ok()?;
            }
            index += 1;
            pos = 0;
        }
        layout.convert(buffer.get(pos..pos + stride)?, ByteOrder::native(), dest);
        pos += stride;
        Some(())
    })
}

fn thumbnail(
    w: usize,
    h: usize,
    side: usize,
    rotation: u16,
    mut read: impl FnMut(&mut [u8]) -> Option<()>,
) -> Option<Frame> {
    if rotation == 1 {
        return Some(frame(lanczos::resize_rows(w, h, side, read)?));
    }
    if !(2..=8).contains(&rotation) {
        return None;
    }
    // Transform before area reduction. Rotating the small picture afterwards
    // changes the sampling of the last, partially covered block.
    let (width, height) = if rotation >= 5 { (h, w) } else { (w, h) };
    let mut rgb = vec![0; 3 * width * height];
    let mut row = vec![0; 3 * w];
    for y in 0..h {
        read(&mut row)?;
        let b = if matches!(rotation, 3 | 4 | 6 | 7) {
            h - 1 - y
        } else {
            y
        };
        for (x, pixel) in row.chunks_exact(3).enumerate() {
            let a = if matches!(rotation, 2 | 3 | 7 | 8) {
                w - 1 - x
            } else {
                x
            };
            let (u, v) = if rotation >= 5 { (b, a) } else { (a, b) };
            let i = 3 * (v * width + u);
            rgb[i..i + 3].copy_from_slice(pixel);
        }
    }
    Some(resize(&rgb, width, height, side))
}

#[cfg(test)]
mod tests {
    use super::*;
    use tiff::encoder::{TiffEncoder, colortype};

    #[test]
    fn gray16_and_both_alpha_modes() {
        let gray = Layout {
            channels: 1,
            bytes: 2,
            alpha: 0,
        };
        let mut pixels = [0; 9];
        let row = [1, 0, 0, 128, 255, 255];
        gray.convert(&row, ByteOrder::LittleEndian, &mut pixels);
        assert_eq!(pixels, [0, 0, 0, 128, 128, 128, 255, 255, 255]);
        gray.convert(&[0, 1, 128, 0, 255, 255], ByteOrder::BigEndian, &mut pixels);
        assert_eq!(pixels, [0, 0, 0, 128, 128, 128, 255, 255, 255]);
        for (alpha, red) in [(1, 100), (2, 200)] {
            let layout = Layout {
                channels: 4,
                bytes: 1,
                alpha,
            };
            layout.convert(
                &[0, 0, 0, 0, red, 0, 0, 128, 1, 2, 3, 255],
                ByteOrder::native(),
                &mut pixels,
            );
            assert_eq!(pixels, [255, 255, 255, 227, 127, 127, 1, 2, 3]);
        }
    }

    #[test]
    fn orientations_and_short_rows() {
        for (i, values) in [
            [1, 2, 3, 4, 5, 6],
            [2, 1, 4, 3, 6, 5],
            [6, 5, 4, 3, 2, 1],
            [5, 6, 3, 4, 1, 2],
            [1, 3, 5, 2, 4, 6],
            [5, 3, 1, 6, 4, 2],
            [6, 4, 2, 5, 3, 1],
            [2, 4, 6, 1, 3, 5],
        ]
        .iter()
        .enumerate()
        {
            let mut rows = (1..=6).flat_map(|n| [n; 3]);
            let tile = thumbnail(2, 3, 220, i as u16 + 1, |dest| {
                for x in dest {
                    *x = rows.next()?;
                }
                Some(())
            })
            .unwrap();
            assert_eq!(
                (tile.width, tile.height),
                if i < 4 { (2, 3) } else { (3, 2) }
            );
            assert_eq!(
                tile.rgb,
                values.iter().flat_map(|&v| [v; 3]).collect::<Vec<_>>()
            );
            assert!(thumbnail(2, 3, 220, i as u16 + 1, |_| None).is_none());
        }
    }

    #[test]
    fn strips_and_truncation() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("bandas.tif");
        let samples: Vec<_> = (0..45).map(|n| n * 1001u16).collect();
        for rows in [2, 5] {
            let mut f = File::create(&path).unwrap();
            let mut out = TiffEncoder::new(&mut f).unwrap();
            let mut image = out.new_image::<colortype::RGB16>(3, 5).unwrap();
            image.rows_per_strip(rows).unwrap();
            image.write_data(&samples).unwrap();
            let actual = rgb_tiff(&path, 220).unwrap();
            assert_eq!(
                actual.rgb,
                samples.iter().map(|&n| (n >> 8) as u8).collect::<Vec<_>>()
            );
            f.set_len(20).unwrap();
            assert!(rgb_tiff(&path, 220).is_none());
        }
    }
}
