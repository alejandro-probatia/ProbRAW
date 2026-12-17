use core_rs::port::*;
use sha2::{Digest, Sha256};
use std::path::Path;

fn fixture() -> Raster {
    read_tiff(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../fixtures/images/ramp.tiff")).unwrap()
}

#[test]
fn byte_exact_tiff() {
    let reference: serde_json::Value =
        serde_json::from_str(include_str!("../../fixtures/tiff.json")).unwrap();
    let mut image = fixture();
    for (dst, src) in image
        .rgb
        .iter_mut()
        .zip([-1., 0., 0.5, 1.5, 2.5, 32767.5, 65534.5, 65535., 70000.])
    {
        *dst = src / 65535.;
    }
    for mode in ["none", "zip", "lzw", "zstd"] {
        let data = tiff16_bytes(
            &image,
            Some(b"ProbRAW test tag\x00\xff"),
            Some(mode.into()),
            image.software.as_deref().unwrap(),
        )
        .unwrap();
        let sha = format!("{:x}", Sha256::digest(data));
        assert_eq!(sha, reference["tiff"][mode]["sha256"], "{mode}");
    }
}

#[test]
fn sample_rounding() {
    let reference: serde_json::Value =
        serde_json::from_str(include_str!("../../fixtures/tiff.json")).unwrap();
    for (h, w) in [(2000, 2000), (2001, 2000), (2049, 2048)] {
        let data: Vec<_> = (0..h * w)
            .flat_map(|i| quantize(((i % 65535) as f32 + 0.5) / 65535.).to_le_bytes())
            .collect();
        assert_eq!(
            format!("{:x}", Sha256::digest(data)),
            reference["quantization"][format!("{h}x{w}")]
        );
    }
}

#[test]
fn transfer_laws() {
    let mut mismatches = Vec::new();
    for (ev, curve, expected) in [
        (
            0.0,
            Curve::Linear,
            "fd597e918f8533a47d99a4bc0f4a086c701970eb8bd7b4736b413227819a70e4",
        ),
        (
            -1.,
            Curve::Linear,
            "52e3d50c1c681ac177957277f1c589b3d07333f462dcd31014c19910d5b6bb42",
        ),
        (
            -3.5,
            Curve::Linear,
            "8a17848cfbd3ebd134afccfa9e3e0a128a213444be6ca4f07a04d39867724ad2",
        ),
        (
            0.5,
            Curve::Srgb,
            "4387b17e0b803c40799931a52c609db89b5f999a51733976451ee9370d935fbd",
        ),
        (
            0.,
            Curve::Gamma((1_f64 / 2.2) as f32),
            "afc17f94729dad81eb001dc690ea49700a05c38857354667ff3bf869d6e7b2e6",
        ),
    ] {
        let mut image = fixture();
        for v in &mut image.rgb {
            *v = render_sample(*v, 2_f64.powf(ev) as f32, curve);
        }
        let data = tiff16_bytes(&image, None, None, image.software.as_deref().unwrap()).unwrap();
        let sha = format!("{:x}", Sha256::digest(data));
        if sha != expected {
            mismatches.push((ev, sha));
        }
    }
    assert!(mismatches.is_empty(), "{mismatches:?}");
}
