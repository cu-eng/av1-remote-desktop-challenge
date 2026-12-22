// Encodes raw yuv420p from stdin strictly one frame at a time and logs, per frame: bytes, wall ms, CPU ms.
// bench WIDTH HEIGHT FPS KBPS OUT.ivf LOG.csv [key=value ...]   (key=value goes to the encoder)
#include "EbSvtAv1Enc.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <sys/resource.h>
#ifdef __linux__
#include <sched.h>
#endif
static double wall(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1e3 + t.tv_nsec / 1e6; }
static double cpu(void) { struct rusage r; getrusage(RUSAGE_SELF, &r); return (r.ru_utime.tv_sec + r.ru_stime.tv_sec) * 1e3 + (r.ru_utime.tv_usec + r.ru_stime.tv_usec) / 1e3; }
static void le(unsigned char* p, unsigned long long v, int n) { while (n--) { *p++ = v & 255; v >>= 8; } }
#define CHECK(x) do { int e_ = (x); if (e_) { fprintf(stderr, "error %x: %s\n", e_, #x); return 1; } } while (0)
int main(int c, char** a) {
    if (c < 7) return 2;
#ifdef __linux__
    { cpu_set_t s; CPU_ZERO(&s); int n = getenv("CORES") ? atoi(getenv("CORES")) : 4; for (int i = 0; i < n; i++) CPU_SET(i, &s); CHECK(sched_setaffinity(0, sizeof s, &s)); }
#endif
    int w = atoi(a[1]), h = atoi(a[2]), fps = atoi(a[3]), kbps = atoi(a[4]); size_t fs = (size_t)w * h * 3 / 2, cap = 0, len = 0, n; unsigned char* in = NULL;
    do { if (len + fs > cap) in = realloc(in, cap = cap ? cap * 2 : fs * 64); if (!in) return 1; n = fread(in + len, 1, fs, stdin); len += n; } while (n);
    int frames = len / fs; if (!frames) return 1;
    EbComponentType* e = NULL; EbSvtAv1EncConfiguration g; CHECK(svt_av1_enc_init_handle(&e, &g));
    g.source_width = w; g.source_height = h; g.frame_rate_numerator = fps; g.frame_rate_denominator = 1; g.encoder_bit_depth = 8; g.encoder_color_format = EB_YUV420;
    g.pred_structure = LOW_DELAY; g.rate_control_mode = SVT_AV1_RC_MODE_CBR; g.target_bit_rate = kbps * 1000; g.rtc = true; g.intra_period_length = -1;
    for (int i = 7; i < c; i++) { char* v = strchr(a[i], '='); if (!v) return 2; *v++ = 0; CHECK(svt_av1_enc_parse_parameter(&g, a[i], v)); }
    // these are not negotiable, whatever the parameters say
    if (g.pred_structure != LOW_DELAY || g.source_width != (unsigned)w || g.source_height != (unsigned)h || g.look_ahead_distance > 0 && g.look_ahead_distance != (uint32_t)~0) { fprintf(stderr, "forbidden parameter\n"); return 3; }
    CHECK(svt_av1_enc_set_parameter(e, &g)); CHECK(svt_av1_enc_init(e));
    FILE *o = fopen(a[5], "wb"), *l = fopen(a[6], "w"); if (!o || !l) return 1; unsigned char H[32] = "DKIF"; le(H + 6, 32, 2); memcpy(H + 8, "AV01", 4); le(H + 12, w, 2); le(H + 14, h, 2); le(H + 16, fps, 4); le(H + 20, 1, 4); le(H + 24, frames, 4); fwrite(H, 1, 32, o);
    for (int i = 0; i < frames; i++) {
        unsigned char* y = in + i * fs; EbSvtIOFormat p = {0}; p.luma = y; p.cb = y + (size_t)w * h; p.cr = p.cb + (size_t)w * h / 4; p.y_stride = w; p.cb_stride = p.cr_stride = w / 2;
        EbBufferHeaderType b = {0}; b.size = sizeof b; b.p_buffer = (uint8_t*)&p; b.n_filled_len = fs; b.pts = i; b.pic_type = EB_AV1_INVALID_PICTURE;
        double t = wall(), k = cpu(); CHECK(svt_av1_enc_send_picture(e, &b)); EbBufferHeaderType* q = NULL; CHECK(svt_av1_enc_get_packet(e, &q, 0)); t = wall() - t; k = cpu() - k;
        if (q->pts != i) { fprintf(stderr, "frame %d came out as %lld: encoder is delaying\n", i, (long long)q->pts); return 3; }
        unsigned char F[12]; le(F, q->n_filled_len, 4); le(F + 4, i, 8); fwrite(F, 1, 12, o); fwrite(q->p_buffer, 1, q->n_filled_len, o); fprintf(l, "%u,%.3f,%.3f\n", q->n_filled_len, t, k); svt_av1_enc_release_out_buffer(&q);
    }
    fclose(o); fclose(l); _Exit(0);
}
