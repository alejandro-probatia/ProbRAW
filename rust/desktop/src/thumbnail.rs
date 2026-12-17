//! Browser thumbnails, never used to develop or measure a photograph.
//! Match the reference RGB conversion, area reduction, then separable Lanczos-3.
mod badges;
use crate::ffi::Frame;
pub use badges::thumbnail_badges;
use std::path::Path;
mod tiff_reader;
use tiff_reader::rgb_tiff;

#[path = "../../shared/lanczos.rs"]
mod lanczos;

fn resize(pixels: &[u8], w: usize, h: usize, side: usize) -> Frame {
    frame(lanczos::resize(pixels, w, h, side))
}

fn frame(image: probraw_jpeg12::Decoded) -> Frame {
    Frame {
        width: image.width,
        height: image.height,
        rgb: image.rgb,
        ..Frame::default()
    }
}

// The browser first generates a 220 px cache entry, then computes each
// displayed sample from the overlap with its source pixels (INTER_AREA).
pub(crate) fn area_taps(input: usize, output: usize) -> Vec<Vec<(usize, f32)>> {
    let scale = 1. / (output as f64 / input as f64);
    (0..output)
        .map(|p| {
            let lo = p as f64 * scale;
            let hi = (lo + scale).min(input as f64);
            let width = scale.min(input as f64 - lo);
            (lo.floor() as usize..hi.ceil() as usize)
                .filter_map(|i| {
                    let overlap = hi.min((i + 1) as f64) - lo.max(i as f64);
                    (overlap > 0.001).then_some((i, (overlap / width) as f32))
                })
                .collect()
        })
        .collect()
}

// The first thumbnail is rendered at the requested size, even if the source
// is smaller. OpenCV's 8-bit linear resize uses 11 fractional bits per axis
// and discards low bits between the horizontal and vertical passes.
fn linear_axis(input: usize, output: usize, horizontal: bool) -> Vec<(usize, usize, i32, i32)> {
    let factor = input as f64 / output as f64;
    let last = (input - 1) as isize;
    (0..output)
        .map(|p| {
            let v = ((p as f64 + 0.5) * factor - 0.5) as f32;
            let i = v.floor() as isize;
            let t = if horizontal && (i < 0 || i >= last) {
                0.0
            } else {
                v - i as f32
            };
            (
                i.clamp(0, last) as usize,
                (i + 1).clamp(0, last) as usize,
                ((1. - t) * 2048.).round_ties_even() as i32,
                (t * 2048.).round_ties_even() as i32,
            )
        })
        .collect()
}

fn enlarge(frame: &Frame, nx: usize, ny: usize) -> Vec<u8> {
    let w = frame.width as usize;
    let horizontal = linear_axis(w, nx, true);
    let mut dst = Vec::with_capacity(nx * ny * 3);
    for (a, b, top, bottom) in linear_axis(frame.height as usize, ny, false) {
        for &(x, z, left, right) in &horizontal {
            for c in 0..3 {
                let row = |y: usize| {
                    let sample = |i: usize| i32::from(frame.rgb[3 * (w * y + i) + c]);
                    (sample(x) * left + sample(z) * right) >> 4
                };
                dst.push(((((row(a) * top) >> 16) + ((row(b) * bottom) >> 16) + 2) >> 2) as u8);
            }
        }
    }
    dst
}

fn fit(frame: Frame, side: usize) -> Frame {
    let (w, h) = (frame.width as usize, frame.height as usize);
    if w.max(h) == side || w == 0 || h == 0 {
        return frame;
    }
    let scale = side as f64 / w.max(h) as f64;
    let nx = ((w as f64 * scale).round_ties_even() as usize).max(1);
    let ny = ((h as f64 * scale).round_ties_even() as usize).max(1);
    let mut rgb = Vec::with_capacity(nx * ny * 3);
    if w.max(h) < side {
        rgb = enlarge(&frame, nx, ny);
    } else if w == nx * 2 && h == ny * 2 {
        for y in 0..ny {
            for x in 0..nx {
                for c in 0..3 {
                    let i = 3 * (2 * y * w + 2 * x) + c;
                    let values = [i, i + 3, i + w * 3, i + w * 3 + 3];
                    let sum = values
                        .into_iter()
                        .map(|pos| u16::from(frame.rgb[pos]))
                        .sum::<u16>();
                    rgb.push(((sum + 2) >> 2) as u8);
                }
            }
        }
    } else {
        let horizontal = area_taps(w, nx);
        let vertical = area_taps(h, ny);
        let mut rows = vec![[0f32; 3]; nx * h];
        for (src, dst) in frame.rgb.chunks_exact(3 * w).zip(rows.chunks_exact_mut(nx)) {
            for (p, taps) in dst.iter_mut().zip(&horizontal) {
                for &(x, fraction) in taps {
                    for c in 0..3 {
                        p[c] += f32::from(src[3 * x + c]) * fraction;
                    }
                }
            }
        }
        for taps in vertical {
            for x in 0..nx {
                let mut sums = [0f32; 3];
                for &(y, k) in &taps {
                    for (sum, sample) in sums.iter_mut().zip(rows[y * nx + x]) {
                        *sum += sample * k;
                    }
                }
                rgb.extend(sums.map(|sum| sum.round_ties_even() as u8));
            }
        }
    }
    Frame {
        width: nx as u32,
        height: ny as u32,
        rgb,
        ..Frame::default()
    }
}

mod cache;

// Both caches hold the same sRGB master (at most 220px), independent of the
// slider and monitor. A worker fits a private copy for the current request.
type Tile = (std::path::PathBuf, Frame);
static TILES: std::sync::Mutex<std::collections::VecDeque<Tile>> =
    std::sync::Mutex::new(std::collections::VecDeque::new());

pub fn clear_memory() {
    TILES.lock().unwrap_or_else(|e| e.into_inner()).clear();
}

fn copy_pixels(source: &Frame) -> Frame {
    Frame {
        width: source.width,
        height: source.height,
        rgb: source.rgb.clone(),
        ..Frame::default()
    }
}

fn unpack(data: &[u8], side: u32) -> Option<Frame> {
    let width = u32::from_le_bytes(data.get(..4)?.try_into().ok()?);
    let height = u32::from_le_bytes(data.get(4..8)?.try_into().ok()?);
    if width.min(height) == 0
        || width.max(height) > side
        || width.checked_mul(height)?.checked_mul(3)? as usize != data.len() - 8
    {
        return None;
    }
    Some(Frame {
        width,
        height,
        rgb: data[8..].to_vec(),
        ..Frame::default()
    })
}

fn camera(path: &str, strip: bool) -> Option<Frame> {
    use std::process::Stdio;
    let output = crate::editor::native_cli()
        .ok()?
        .env(
            "PROBRAW_DESKTOP_THUMB",
            if strip { "strip" } else { "provisional" },
        )
        .arg("--probraw-desktop-thumbnail")
        .arg(path)
        .stdin(Stdio::null())
        .stderr(Stdio::null())
        .output()
        .ok()?;
    if !output.status.success() {
        return None;
    }
    unpack(&output.stdout, if strip { 220 } else { 2600 })
}

pub fn embedded_preview(path: &str) -> Frame {
    let Some(mut frame) = camera(path, false) else {
        return Frame::default();
    };
    crate::screen::display_embedded(&mut frame);
    frame
}

pub fn thumbnail_raster(path: &str, side: u32, session: &str, work: &str) -> Frame {
    if !(72..=220).contains(&side) {
        return Frame::default();
    }
    let mut frame = master(path, session, work);
    if !frame.rgb.is_empty() {
        crate::screen::display_thumbnail(&mut frame);
    }
    fit(frame, side as usize)
}

fn master(path: &str, session: &str, work: &str) -> Frame {
    let file = Path::new(path);
    let paths = cache::locations(file, Path::new(session), Path::new(work));
    if let Some(key) = paths.first()
        && let Some((_, frame)) = TILES
            .lock()
            .unwrap_or_else(|e| e.into_inner())
            .iter()
            .find(|(k, _)| k == key)
    {
        return copy_pixels(frame);
    }
    let cached = paths.iter().find_map(|p| cache::read(p));
    let from_disk = cached.is_some();
    let frame = cached.unwrap_or_else(|| decode_master(path, file));
    if !frame.rgb.is_empty()
        && let Some(key) = paths.first()
        && cache::locations(file, Path::new(session), Path::new(work)) == paths
    {
        if !from_disk {
            let _ = cache::store(key, &frame);
        }
        let mut tiles = TILES.lock().unwrap_or_else(|e| e.into_inner());
        if !tiles.iter().any(|(path, _)| path == key) {
            if tiles.len() >= 512 {
                tiles.pop_front();
            }
            tiles.push_back((key.clone(), copy_pixels(&frame)));
        }
    }
    frame
}

fn decode_master(path: &str, file: &Path) -> Frame {
    use chart_rs::raster::{self, Format};
    match raster::format(file) {
        None => return camera(path, true).unwrap_or_default(),
        Some(Format::Tiff) => {
            if let Some(frame) = rgb_tiff(file, 220) {
                return frame;
            }
        }
        Some(Format::Jpeg | Format::Png) => {}
    }
    // Unusual TIFFs can still use the Qt reader. All raster formats pass
    // through the same cache, profile conversion and final sampling.
    let Ok(source) = crate::ffi::browser_rgb(path) else {
        return Frame::default();
    };
    let (w, h) = (source.width as usize, source.height as usize);
    if w == 0 || h == 0 || w.checked_mul(h).and_then(|n| n.checked_mul(3)) != Some(source.rgb.len())
    {
        return Frame::default();
    }
    resize(&source.rgb, w, h, 220)
}

#[cfg(test)]
mod tests {
    #[test]
    fn never_accept_a_short_or_oversized_preview() {
        let one = [1, 0, 0, 0, 1, 0, 0, 0, 20, 17, 90];
        for n in 0..one.len() {
            assert!(super::unpack(&one[..n], 220).is_none());
        }
        assert!(super::unpack(&one, 0).is_none());
        assert!(super::unpack(&[255; 12], 2600).is_none());
        let valid = super::unpack(&one, 220).unwrap();
        assert_eq!(valid.rgb, [20, 17, 90]);
        assert!(valid.histogram.is_empty() && valid.colorimetric.is_empty());
    }

    use super::*;
    use sha2::{Digest, Sha256};
    #[test]
    fn chart_at_three_browser_scales() {
        let file = Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("../../testdata/charts/synthetic_colorchecker.tiff");
        for (side, height, expected) in [
            (
                72,
                48,
                "9e9d6e961f812a24be499ee8694d98b8c1daa1b3462db0d88ba809b25ccf4187",
            ),
            (
                132,
                88,
                "cd7ecdd31127f4c9efc9bca9a498f109bb6ef8f8782483bec8da1e0153b5debf",
            ),
            (
                220,
                147,
                "dbccf09a4d9572e76987c8fa5fdd3e97390579d970e6e971586e6a8355acca31",
            ),
        ] {
            let frame = rgb_tiff(&file, side).unwrap();
            assert_eq!(frame.height, height);
            assert_eq!(
                format!("{:x}", Sha256::digest(frame.rgb)),
                expected,
                "side={side}"
            );
        }
    }
    #[test]
    fn cold_thumbnail_matches_area_sampling() {
        let file = Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("../../testdata/charts/synthetic_colorchecker.tiff");
        for (side, expected) in [
            (
                72,
                "45b0ac8748fb15145b215a355fbc16437e26826e781a23405c69edfdb3c63025",
            ),
            (
                110,
                "f799288ae769b29c3878343a2231933724f74542397e52639ce0372010af6eac",
            ),
            (
                132,
                "0d7f0c214c0bfb353fd4d93439d81be1d097899dc7fd8696eb1ea03c3d8192a1",
            ),
            (
                161,
                "e60fc97118562f2c244a70df0674db33c4e788efa6c8df17b3c7a80087167d5b",
            ),
            (
                219,
                "3dc22a39a1495687f23bfcee70f486393dabb5fa768a8c1517d2c3d0ea4627cb",
            ),
        ] {
            let actual = fit(rgb_tiff(&file, 220).unwrap(), side);
            assert_eq!(
                format!("{:x}", Sha256::digest(actual.rgb)),
                expected,
                "side={side}"
            );
        }
    }

    #[test]
    fn small_rgb_tiles_match_the_first_linear_resize() {
        // RGB byte n is (n*29+7) mod 256. The expected digests are produced
        // by cv2.resize(..., interpolation=cv2.INTER_LINEAR).
        for (width, height, side, expected) in [
            (
                96,
                72,
                132,
                "4c079b7d812a4ce7f8a1881454330f3bd84397ef89d6a1f920246f9f4e3a9d26",
            ),
            (
                31,
                16,
                130,
                "6c4fa5d12911b03d33e68db1a516491cd7460541e48f97ce1392aea8ec9da1e1",
            ),
            (
                2,
                1,
                77,
                "ad9141fea19167b5db07a8dde65dc06d138bf50b8eaca444417077dd32982de4",
            ),
            (
                1,
                3,
                155,
                "36dbe1b0d299a7034ce91e903aa1d0ca8fbedc156440c145929b32add57670e3",
            ),
            (
                17,
                35,
                142,
                "235529456590a5bb3dd018f1bc8e039b4a5ea8ce9915eaf09e973705ff24785a",
            ),
        ] {
            let frame = Frame {
                width,
                height,
                rgb: (0..3 * width * height)
                    .map(|i| (i * 29 + 7) as u8)
                    .collect(),
                ..Frame::default()
            };
            assert_eq!(
                format!("{:x}", Sha256::digest(fit(frame, side).rgb)),
                expected,
                "{width}x{height}"
            );
        }
    }

    #[test]
    fn slider_and_reopen_use_the_same_master_at_every_size() {
        let dir = tempfile::tempdir().unwrap();
        let base = dir.path();
        let file = base.join("á ñ.tiff");
        let work = base.join("work");
        std::fs::copy(
            Path::new(env!("CARGO_MANIFEST_DIR"))
                .join("../../testdata/charts/synthetic_colorchecker.tiff"),
            &file,
        )
        .unwrap();
        let read = |side| {
            let src = master(
                file.to_str().unwrap(),
                base.to_str().unwrap(),
                work.to_str().unwrap(),
            );
            fit(src, side)
        };
        // Compare the pixels, not just the label on the size slider. An icon
        // first requested at 72 must regain all detail at 220, even from disk.
        for _ in 0..2 {
            for side in [72, 132, 220, 161, 132, 72] {
                let actual = read(side);
                let expected = fit(rgb_tiff(&file, 220).unwrap(), side);
                assert_eq!(
                    (actual.width, actual.height),
                    (expected.width, expected.height)
                );
                assert_eq!(Sha256::digest(&actual.rgb), Sha256::digest(&expected.rgb));
            }
            clear_memory();
        }
        let entry = cache::locations(&file, base, &work).remove(0);
        assert!(entry.starts_with(work.join("cache/thumbnails")));
        assert_eq!(cache::read(&entry).unwrap().width, 220);
        std::fs::write(&entry, b"bad-png").unwrap();
        assert_eq!(read(132).width, 132);
        std::fs::write(&file, b"invalid").unwrap();
        assert_ne!(entry, cache::locations(&file, base, &work)[0]);
        assert!(read(132).rgb.is_empty());
    }
    #[test]
    fn narrow_or_undersized() {
        let output = resize(&[40, 0, 200], 1, 1, 132);
        assert_eq!(output.rgb, [40, 0, 200]);
        let output = resize(&[128; 1200], 1, 400, 72);
        assert_eq!(output.rgb, [128; 72 * 3]);
    }
}
