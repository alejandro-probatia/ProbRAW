// The Rust caller owns the buffers. The C boundary only exposes library operations.
extern "C" double probraw_fft_sin(double);
extern "C" double probraw_fft_cos(double);
#define POCKETFFT_NO_MULTITHREADING
#include <pocketfft/pocketfft_hdronly.h>

extern "C" bool probraw_real_fft(double *signal, size_t count) noexcept {
    try {
        pocketfft::detail::pocketfft_r<double> plan(count);
        plan.exec(signal,1.,true);
        return true;
    } catch (...) { return false; }
}
