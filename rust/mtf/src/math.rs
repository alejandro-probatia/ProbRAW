//! Match CPython/NumPy's UCRT math functions on Windows GNU. MinGW's default
//! msvcrt can differ on cos, atan2 and fused multiply-add rounding.
#[cfg(all(windows, target_env = "gnu"))]
mod crt {
    #[link(name = "ucrtbase", kind = "raw-dylib")]
    unsafe extern "C" {
        pub(super) fn powf(x: f32, y: f32) -> f32;
        pub(super) fn fmaf(x: f32, y: f32, z: f32) -> f32;
        pub(super) fn fma(x: f64, y: f64, z: f64) -> f64;
        pub(super) fn sin(x: f64) -> f64;
        pub(super) fn cos(x: f64) -> f64;
        pub(super) fn atan2(y: f64, x: f64) -> f64;
    }
}

pub fn madd(x: f32, y: f32, z: f32) -> f32 {
    #[cfg(all(windows, target_env = "gnu"))]
    // SAFETY: UCRT functions operate on finite scalar arguments only.
    unsafe {
        crt::fmaf(x, y, z)
    }
    #[cfg(not(all(windows, target_env = "gnu")))]
    x.mul_add(y, z)
}
pub fn squared_plus_one(x: f64) -> f64 {
    #[cfg(all(windows, target_env = "gnu"))]
    // SAFETY: no pointer arguments.
    unsafe {
        crt::fma(x, x, 1.)
    }
    #[cfg(not(all(windows, target_env = "gnu")))]
    x.mul_add(x, 1.)
}
pub fn cos(x: f64) -> f64 {
    #[cfg(all(windows, target_env = "gnu"))]
    // SAFETY: no pointer arguments.
    unsafe {
        crt::cos(x)
    }
    #[cfg(not(all(windows, target_env = "gnu")))]
    x.cos()
}
pub fn direction(y: f64, x: f64) -> f64 {
    #[cfg(all(windows, target_env = "gnu"))]
    // SAFETY: no pointer arguments.
    unsafe {
        crt::atan2(y, x)
    }
    #[cfg(not(all(windows, target_env = "gnu")))]
    y.atan2(x)
}

#[cfg(all(windows, target_env = "gnu"))]
#[unsafe(no_mangle)]
extern "C" fn probraw_fft_cos(x: f64) -> f64 {
    cos(x)
}
#[cfg(all(windows, target_env = "gnu"))]
#[unsafe(no_mangle)]
extern "C" fn probraw_fft_sin(x: f64) -> f64 {
    // SAFETY: finite scalar angle supplied by the FFT plan.
    unsafe { crt::sin(x) }
}

pub fn gamma(x: f32) -> f32 {
    let power = (1.0_f64 / 2.4) as f32;
    #[cfg(all(windows, target_env = "gnu"))]
    // SAFETY: two scalar float values. The first is a clamped RGB sample.
    unsafe {
        crt::powf(x, power)
    }
    #[cfg(not(all(windows, target_env = "gnu")))]
    x.powf(power)
}
