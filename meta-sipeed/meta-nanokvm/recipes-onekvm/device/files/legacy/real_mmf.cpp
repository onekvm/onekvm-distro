//go:build cgo && !mmf_stub

#include <stdbool.h>
#include <stdint.h>

struct mmf_stream_t {
    uint8_t *data[8];
    int data_size[8];
    int count;
};

struct mmf_venc_cfg_t {
    uint8_t type;
    int w;
    int h;
    int fmt;
    uint8_t jpg_quality;
    int gop;
    int intput_fps;
    int output_fps;
    int bitrate;
};

extern int real_mmf_init() asm("_Z8mmf_initv");
extern int real_mmf_deinit() asm("_Z10mmf_deinitv");
extern bool real_mmf_is_init() asm("_Z11mmf_is_initv");
extern int real_mmf_vi_init() asm("_Z11mmf_vi_initv");
extern int real_mmf_vi_deinit() asm("_Z13mmf_vi_deinitv");
extern int real_mmf_get_vi_unused_channel() asm("_Z25mmf_get_vi_unused_channelv");
extern int real_mmf_add_vi_channel(int, int, int, int) asm("_Z18mmf_add_vi_channeliiii");
extern int real_mmf_del_vi_channel(int) asm("_Z18mmf_del_vi_channeli");
extern int real_mmf_reset_vi_channel(int, int, int, int) asm("_Z20mmf_reset_vi_channeliiii");
extern bool real_mmf_vi_chn_is_open(int) asm("_Z18mmf_vi_chn_is_openi");
extern void real_mmf_set_vi_hmirror(int, bool) asm("_Z18mmf_set_vi_hmirrorib");
extern void real_mmf_set_vi_vflip(int, bool) asm("_Z16mmf_set_vi_vflipib");
extern int real_mmf_vi_frame_pop(int, void **, int *, int *, int *, int *)
    asm("_Z16mmf_vi_frame_popiPPvPiS1_S1_S1_");
extern void real_mmf_vi_frame_free(int) asm("_Z17mmf_vi_frame_freei");
extern int real_mmf_add_venc_channel(int, mmf_venc_cfg_t *)
    asm("_Z20mmf_add_venc_channeliP14mmf_venc_cfg_t");
extern int real_mmf_del_venc_channel(int) asm("_Z20mmf_del_venc_channeli");
extern int real_mmf_venc_push(int, uint8_t *, int, int, int)
    asm("_Z13mmf_venc_pushiPhiii");
extern int real_mmf_venc_pop(int, mmf_stream_t *)
    asm("_Z12mmf_venc_popiP12mmf_stream_t");
extern int real_mmf_venc_pop_into(int, uint8_t *, int)
    asm("_Z17mmf_venc_pop_intoiPhi");
extern int real_mmf_venc_free(int) asm("_Z13mmf_venc_freei");
extern "C" int CVI_VENC_RequestIDR(int, bool);
extern int real_mmf_enc_jpg_init(int, int, int, int, int)
    asm("_Z16mmf_enc_jpg_initiiiii");
extern int real_mmf_enc_jpg_deinit(int) asm("_Z18mmf_enc_jpg_deiniti");
extern int real_mmf_enc_jpg_push_with_quality(int, uint8_t *, int, int, int, int)
    asm("_Z29mmf_enc_jpg_push_with_qualityiPhiiii");
extern int real_mmf_enc_jpg_pop(int, uint8_t **, int *)
    asm("_Z15mmf_enc_jpg_popiPPhPi");
extern int real_mmf_enc_jpg_pop_into(int, uint8_t *, int)
    asm("_Z20mmf_enc_jpg_pop_intoiPhi");
extern int real_mmf_enc_jpg_free(int) asm("_Z16mmf_enc_jpg_freei");

extern "C" {
int mmf_init(void) { return real_mmf_init(); }
int mmf_deinit(void) { return real_mmf_deinit(); }
bool mmf_is_init(void) { return real_mmf_is_init(); }
int mmf_vi_init(void) { return real_mmf_vi_init(); }
int mmf_vi_deinit(void) { return real_mmf_vi_deinit(); }
int mmf_get_vi_unused_channel(void) { return real_mmf_get_vi_unused_channel(); }
int mmf_add_vi_channel(int ch, int width, int height, int format) {
    return real_mmf_add_vi_channel(ch, width, height, format);
}
int mmf_del_vi_channel(int ch) { return real_mmf_del_vi_channel(ch); }
int mmf_reset_vi_channel(int ch, int width, int height, int format) {
    return real_mmf_reset_vi_channel(ch, width, height, format);
}
bool mmf_vi_chn_is_open(int ch) { return real_mmf_vi_chn_is_open(ch); }
void mmf_set_vi_hmirror(int ch, bool en) { real_mmf_set_vi_hmirror(ch, en); }
void mmf_set_vi_vflip(int ch, bool en) { real_mmf_set_vi_vflip(ch, en); }
int mmf_vi_frame_pop(int ch, void **data, int *len, int *width, int *height, int *format) {
    return real_mmf_vi_frame_pop(ch, data, len, width, height, format);
}
void mmf_vi_frame_free(int ch) { real_mmf_vi_frame_free(ch); }
int mmf_add_venc_channel(int ch, mmf_venc_cfg_t *cfg) {
    return real_mmf_add_venc_channel(ch, cfg);
}
int mmf_del_venc_channel(int ch) { return real_mmf_del_venc_channel(ch); }
int mmf_venc_push(int ch, uint8_t *data, int width, int height, int format) {
    return real_mmf_venc_push(ch, data, width, height, format);
}
int mmf_venc_pop(int ch, mmf_stream_t *stream) { return real_mmf_venc_pop(ch, stream); }
int mmf_venc_pop_into(int ch, uint8_t *dst, int capacity) {
    return real_mmf_venc_pop_into(ch, dst, capacity);
}
int mmf_venc_free(int ch) { return real_mmf_venc_free(ch); }
int mmf_venc_request_idr(int ch) { return CVI_VENC_RequestIDR(ch, true); }
int mmf_enc_jpg_init(int ch, int width, int height, int format, int quality) {
    return real_mmf_enc_jpg_init(ch, width, height, format, quality);
}
int mmf_enc_jpg_deinit(int ch) { return real_mmf_enc_jpg_deinit(ch); }
int mmf_enc_jpg_push_with_quality(int ch, uint8_t *data, int width, int height,
                                  int format, int quality) {
    return real_mmf_enc_jpg_push_with_quality(ch, data, width, height, format, quality);
}
int mmf_enc_jpg_pop(int ch, uint8_t **data, int *size) {
    return real_mmf_enc_jpg_pop(ch, data, size);
}
int mmf_enc_jpg_pop_into(int ch, uint8_t *dst, int capacity) {
    return real_mmf_enc_jpg_pop_into(ch, dst, capacity);
}
int mmf_enc_jpg_free(int ch) { return real_mmf_enc_jpg_free(ch); }
}
