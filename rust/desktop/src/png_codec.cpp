// Only the C codec sees libpng's setjmp boundary. Rust owns the file and
// validates dimensions and row stride before calling this synchronous writer.
#include <cstddef>
#include <cstdint>
#include <png.h>
#include <zlib.h>

namespace {
using Sink = bool (*)(void *,const std::uint8_t *,std::size_t);
struct Output { void *context; Sink append; };
void PNGCBAPI push(png_structp png, png_bytep data, png_size_t len){
    const auto *out = static_cast<Output *>(png_get_io_ptr(png));
    if(!out->append(out->context,data,len))png_error(png,"PNG output failed");
}
}

extern "C" bool probraw_png_rgb(const std::uint8_t *rgb, std::uint32_t width,
                                std::uint32_t height, std::size_t stride,
                                void *context, Sink append){
    auto *png=png_create_write_struct(PNG_LIBPNG_VER_STRING,nullptr,nullptr,nullptr);
    if(!png)return false;
    auto *info=png_create_info_struct(png);
    if(!info){
        png_destroy_write_struct(&png,nullptr);
        return false;
    }
    Output out{context,append};
    if(setjmp(png_jmpbuf(png))){
        png_destroy_write_struct(&png,&info);
        return false;
    }
    png_set_write_fn(png,&out,push,nullptr);
    // The reference uses the OpenCV defaults for an 8-bit RGB preview.
    png_set_filter(png,PNG_FILTER_TYPE_BASE,PNG_FILTER_SUB);
    png_set_compression_level(png,Z_BEST_SPEED);
    png_set_compression_strategy(png,Z_RLE);
    png_set_IHDR(png,info,width,height,8,PNG_COLOR_TYPE_RGB,PNG_INTERLACE_NONE,
                 PNG_COMPRESSION_TYPE_DEFAULT,PNG_FILTER_TYPE_DEFAULT);
    png_write_info(png,info);
    for(std::uint32_t row=0; row<height; ++row)
        png_write_row(png,rgb+stride*row);
    png_write_end(png,info);
    png_destroy_write_struct(&png,&info);
    return true;
}
