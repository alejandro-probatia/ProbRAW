//! libjpeg-turbo 3.1.x, 12-bit packed RGB input, one encoder per strip.
use std::{ffi::c_void, io, ptr};

type Handle = *mut c_void;

// SAFETY: the pinned TurboJPEG 3 API uses the C ABI, 16-bit short and size_t.
unsafe extern "C" {
    fn tj3Init(init_type: i32) -> Handle;
    fn tj3Destroy(handle: Handle);
    fn tj3Free(data: *mut u8);
    fn tj3Set(handle: Handle, parameter: i32, value: i32) -> i32;
    fn tj3Compress12(
        handle: Handle,
        pixels: *const i16,
        width: i32,
        pitch: i32,
        height: i32,
        pixel_format: i32,
        dest: *mut *mut u8,
        bytes: *mut usize,
    ) -> i32;
}

struct Encoder(Handle, *mut u8);

impl Drop for Encoder {
    fn drop(&mut self) {
        // SAFETY: these objects belong to this call and each is freed exactly once.
        unsafe {
            if !self.1.is_null() {
                tj3Free(self.1);
            }
            tj3Destroy(self.0);
        }
    }
}

pub fn encode(samples: &[i16], width: u32) -> io::Result<Vec<u8>> {
    if width == 0
        || width > 65500
        || samples.is_empty()
        || !samples.len().is_multiple_of(width as usize * 3)
    {
        return Err(io::ErrorKind::InvalidInput.into());
    }
    let height = samples.len() / (width as usize * 3);
    if height > 65500 {
        return Err(io::ErrorKind::InvalidInput.into());
    }
    if samples.iter().any(|&x| !(0..=4095).contains(&x)) {
        return Err(io::ErrorKind::InvalidInput.into());
    }
    // SAFETY: TJINIT_COMPRESS returns null or a fresh handle.
    let handle = unsafe { tj3Init(0) };
    if handle.is_null() {
        return Err(io::Error::other("tj3Init"));
    }
    let mut encoder = Encoder(handle, ptr::null_mut());
    let mut n = 0;
    // SAFETY: packed TJPF_RGB with pitch zero reads exactly samples.len() elements.
    // The output pointer and length are written by the matching turbojpeg allocator.
    unsafe {
        const QUALITY: i32 = 3;
        const SUBSAMP: i32 = 4;
        const S420: i32 = 2;
        if tj3Set(handle, QUALITY, 95) != 0
            || tj3Set(handle, SUBSAMP, S420) != 0
            || tj3Compress12(
                handle,
                samples.as_ptr(),
                width as i32,
                0,
                height as i32,
                0,
                &mut encoder.1,
                &mut n,
            ) != 0
            || encoder.1.is_null()
            || n == 0
            || n > isize::MAX as usize
        {
            return Err(io::Error::other("Error de compresión JPEG de 12 bits"));
        }
        Ok(std::slice::from_raw_parts(encoder.1, n).to_vec())
    }
}
