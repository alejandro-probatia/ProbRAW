use core_rs::port::{Raster, tiff16_with_workers};
use std::collections::HashSet;
use std::io;
use std::sync::Mutex;
use std::thread::{self, ThreadId};

static THREADS: Mutex<Option<HashSet<ThreadId>>> = Mutex::new(None);

fn record(samples: &[i16], width: u32) -> io::Result<Vec<u8>> {
    THREADS
        .lock()
        .unwrap()
        .get_or_insert_with(HashSet::new)
        .insert(thread::current().id());
    Ok([
        samples[0].to_le_bytes().as_slice(),
        width.to_le_bytes().as_slice(),
    ]
    .concat())
}

fn fixture() -> Raster {
    let (width, height) = (521, 517);
    Raster {
        width,
        height,
        icc: None,
        software: None,
        rgb: (0..width * height * 3)
            .map(|i| (i % 617) as f32 / 616.)
            .collect(),
    }
}

#[test]
fn configured_concurrency_and_strip_order() {
    let image = fixture();
    let mut baseline = None;
    // 96 lines per JPEG strip, including one short final strip.
    for (workers, threads) in [(1, 1), (3, 3), (2, 2), (64, 6)] {
        THREADS.lock().unwrap().take();
        let data = tiff16_with_workers(
            &image,
            None,
            Some("jpeg".into()),
            "test",
            Some(record),
            Some(workers),
        )
        .unwrap();
        assert_eq!(THREADS.lock().unwrap().as_ref().unwrap().len(), threads);
        assert_eq!(baseline.get_or_insert_with(|| data.clone()), &data);
    }
}

#[test]
fn lossless_outputs_identical_across_thread_counts() {
    let image = fixture();
    for codec in ["zip", "lzw", "zstd", "none"] {
        let encode = |n| {
            tiff16_with_workers(&image, Some(b"test"), Some(codec.into()), "test", None, n).unwrap()
        };
        let one = encode(Some(1));
        for n in [Some(3), Some(64), None] {
            assert_eq!(one, encode(n));
        }
    }
}

#[test]
fn partial_codec_failure_is_not_published() {
    fn fail(_: &[i16], _: u32) -> io::Result<Vec<u8>> {
        Err(io::Error::new(io::ErrorKind::InvalidData, "test"))
    }
    let error = tiff16_with_workers(
        &fixture(),
        None,
        Some("jpeg".into()),
        "test",
        Some(fail),
        Some(2),
    )
    .unwrap_err();
    assert_eq!(error.kind(), io::ErrorKind::InvalidData);
}
