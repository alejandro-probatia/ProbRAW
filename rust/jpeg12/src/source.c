/* libjpeg's error callbacks use longjmp. Keep the jump target, decoder
 * state, and callbacks entirely inside C. Rust owns both byte slices. */
#include <stdio.h>
#include <stddef.h>
#include <stdint.h>
#include <setjmp.h>
#include <jpeglib.h>

struct stream {
    struct jpeg_decompress_struct image;
    struct jpeg_error_mgr errors;
    struct jpeg_source_mgr source;
    size_t unread, skipped;
    jmp_buf abort;
};

static void failed(j_common_ptr cinfo) {
    struct stream *state = (struct stream *)cinfo->client_data;
    longjmp(state->abort, 1);
}
static void silent(j_common_ptr cinfo) { (void)cinfo; }
static void noop(j_decompress_ptr image) { (void)image; }
/* Return a suspension at EOF. jpeg_mem_src would insert an EOI marker,
 * consuming a partial block and changing the truncation diagnostic. */
static boolean exhausted(j_decompress_ptr image) { (void)image; return FALSE; }
static void skip(j_decompress_ptr image, long count) {
    struct jpeg_source_mgr *src = image->src;
    if (count <= 0) return;
    size_t n = (size_t)count;
    if (n > src->bytes_in_buffer) {
        struct stream *state = (struct stream *)image->client_data;
        state->skipped = n - src->bytes_in_buffer;
        n = src->bytes_in_buffer;
    }
    src->next_input_byte += n;
    src->bytes_in_buffer -= n;
}

/* Reveal input in the reference reader's 64 KiB chunks. A suspended
 * entropy reader can rewind to its last restart point. Keep unconsumed
 * bytes (including a partial marker) in place before exposing more. */
static int more(struct stream *state) {
    if (!state->unread) return 0;
    size_t n = state->unread > 65536 ? 65536 : state->unread;
    state->unread -= n;
    state->source.bytes_in_buffer += n;
    size_t skip_now = state->skipped;
    if (skip_now > state->source.bytes_in_buffer) skip_now = state->source.bytes_in_buffer;
    state->skipped -= skip_now;
    state->source.next_input_byte += skip_now;
    state->source.bytes_in_buffer -= skip_now;
    return 1;
}

static int read_stream(struct stream *state, size_t width, size_t height,
                       size_t channels, unsigned int denominator, unsigned char *dst) {
    struct jpeg_decompress_struct *img = &state->image;
    img->err = jpeg_std_error(&state->errors);
    img->err->error_exit = failed;
    img->err->output_message = silent;
    img->client_data = state;
    if (setjmp(state->abort)) return -1;
    jpeg_create_decompress(img);
    img->src = &state->source;
    int header;
    do {
        if (!more(state)) return 1;
        header = jpeg_read_header(img, TRUE);
    } while (header == JPEG_SUSPENDED);
    if (header != JPEG_HEADER_OK) return -1;
    if (denominator != 1 && denominator != 2 && denominator != 4 && denominator != 8) return -1;
    img->scale_num = 1;
    img->scale_denom = denominator;
    if ((img->image_width + denominator - 1) / denominator != width ||
        (img->image_height + denominator - 1) / denominator != height ||
        img->data_precision != 8 || (channels != 3 && channels != 4)) return -1;
    img->out_color_space = channels == 4 ? JCS_CMYK : JCS_RGB;
    while (!jpeg_start_decompress(img))
        if (!more(state)) return 1;
    if (img->output_width != width || img->output_height != height ||
        (size_t)img->output_components != channels) return -1;
    while (img->output_scanline < img->output_height) {
        JSAMPROW row = dst + (size_t)img->output_scanline * width * channels;
        if (jpeg_read_scanlines(img, &row, 1) != 1 && !more(state)) return 1;
    }
    while (!jpeg_finish_decompress(img))
        if (!more(state)) return 1;
    return 0;
}

int probraw_read_jpeg(const unsigned char *data, size_t size, size_t width,
                      size_t height, size_t channels, unsigned int denominator, unsigned char *dst,
                      size_t *pending) {
    struct stream state = {0};
    state.source.next_input_byte = data;
    state.unread = size;
    state.source.init_source = noop;
    state.source.fill_input_buffer = exhausted;
    state.source.skip_input_data = skip;
    state.source.resync_to_restart = jpeg_resync_to_restart;
    state.source.term_source = noop;
    int result = read_stream(&state, width, height, channels, denominator, dst);
    *pending = state.source.bytes_in_buffer;
    if (state.image.mem) jpeg_destroy_decompress(&state.image);
    return result;
}
