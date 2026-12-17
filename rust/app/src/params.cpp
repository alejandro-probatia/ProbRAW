// Public output parameters of the matching LibRaw build only. The caller
// pins both the shared object digest and version before using this adapter.
#define NO_LCMS
#include "libraw_version.h"
#include "libraw_types.h"

extern "C" int pr_raw_params(void *raw,int algorithm,int color,
                             const int *opt,const double *values) noexcept {
    auto &p=static_cast<libraw_data_t*>(raw)->params;
    // Confirm values just written by the public C API before changing anything.
    if(p.user_qual!=algorithm || p.output_color!=color || p.output_bps!=16 ||
       p.no_auto_bright!=1 || p.gamm[0]!=1. || p.gamm[1]!=1.) return 0;
    p.user_flip=0;
    p.four_color_rgb=opt[0];
    if(opt[1]>=0)p.user_black=opt[1];
    if(opt[2]>=0)p.user_sat=opt[2];
    p.med_passes=opt[3];
    p.no_auto_bright=opt[4];
    p.no_auto_scale=opt[5];
    p.highlight=opt[6];
    if(opt[7]){
        p.use_camera_wb=opt[7]==1;
        p.use_auto_wb=opt[7]==2;
        for(float &v:p.user_mul)v=0.f;
    }
    p.auto_bright_thr=static_cast<float>(values[0]);
    p.adjust_maximum_thr=static_cast<float>(values[1]);
    p.bright=static_cast<float>(values[2]);
    p.exp_correc=values[3]!=1.;
    p.exp_shift=static_cast<float>(values[3]);
    p.exp_preser=static_cast<float>(values[4]);
    p.gamm[0]=1./values[5];
    p.gamm[1]=values[6];
    p.aber[0]=values[7];
    p.aber[2]=values[8];
    return 1;
}

// Read the same sizes.flip value as the reference's RAW thumbnail reader.
extern "C" int pr_raw_flip(const void *raw) noexcept {
    return static_cast<const libraw_data_t*>(raw)->sizes.flip;
}

// Only the private desktop overview may request the reduced LibRaw grid.
// The public camera pipeline, audits and cache entries always use the full sensor.
extern "C" int pr_raw_overview(void *raw) noexcept {
    auto &data = *static_cast<libraw_data_t*>(raw);
    const auto &s = data.sizes;
    if (s.raw_width < 5200 && s.raw_height < 5200 && s.width < 5200 &&
        s.height < 5200 && s.iwidth < 5200 && s.iheight < 5200) return 0;
    data.params.half_size = 1;
    return 1;
}

#if defined(_WIN32) && LIBRAW_MINOR_VERSION == 18
// 0.18 saves these public fields at unpack and restores them in raw2image.
// Preserve any calibration the decoder actually found. For a three-channel
// Bayer image raw_color means that conversion to the requested RGB is skipped.
extern "C" int pr_missing_matrix(void *raw, int *size) noexcept {
    const auto &d = *static_cast<const libraw_data_t*>(raw);
    const auto &saved = d.rawdata;
    if (!saved.ioparams.raw_color || saved.iparams.colors != 3 ||
        saved.iparams.filters < 1000 || saved.iparams.is_foveon) return 0;
    size[0] = d.sizes.raw_width;
    size[1] = d.sizes.raw_height;
    return 1;
}
extern "C" void pr_restore_matrix(void *raw, const float *matrix) noexcept {
    auto &d = *static_cast<libraw_data_t*>(raw);
    for (int i = 0; i < 3; ++i)
        for (int j = 0; j < 4; ++j)
            d.rawdata.color.rgb_cam[i][j] = matrix[4*i+j];
    d.rawdata.ioparams.raw_color = 0;
}
#endif
