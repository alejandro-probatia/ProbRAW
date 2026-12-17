//! Static TurboJPEG support for JPEG input and the native TIFF writer. Python bindings
//! for the normalization functions do not need a native codec.
#[cfg(probraw_jpeg12)]
mod encoder;
#[cfg(probraw_jpeg12)]
pub use encoder::encode;

#[cfg(not(probraw_jpeg12))]
pub fn encode(_samples: &[i16], _width: u32) -> std::io::Result<Vec<u8>> {
    Err(std::io::ErrorKind::Unsupported.into())
}

#[derive(Debug)]
pub struct Decoded {
    pub width: u32,
    pub height: u32,
    pub rgb: Vec<u8>,
}

#[cfg(probraw_jpeg12)]
mod decoder;
#[cfg(probraw_jpeg12)]
pub use decoder::{decode, decode_draft};

#[cfg(not(probraw_jpeg12))]
pub fn decode_draft(bytes: &[u8], _side: u32) -> std::io::Result<Decoded> {
    decode(bytes)
}

#[cfg(not(probraw_jpeg12))]
pub fn decode(_bytes: &[u8]) -> std::io::Result<Decoded> {
    Err(std::io::Error::new(
        std::io::ErrorKind::Unsupported,
        "JPEG de 8 bits no disponible",
    ))
}

#[cfg(test)]
mod tests {
    #[cfg(probraw_jpeg12)]
    #[test]
    fn reject_invalid_pixels_and_incomplete_rows() {
        assert!(super::encode(&[0, 0, 0], 2).is_err());
        assert!(super::encode(&[-1, 0, 0], 1).is_err());
        assert!(super::encode(&[0, 4096, 0], 1).is_err());
        assert!(
            super::encode(&[0, 4095, 0], 1)
                .unwrap()
                .starts_with(&[255, 216])
        );
    }
}
