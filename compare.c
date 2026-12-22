// compare WIDTH HEIGHT ORIGINAL.yuv DECODED.yuv -> per frame: weighted PSNR (6Y+U+V)/8 from MSE, luma SSIM (8x8), worst-64x64-block PSNR,
// text clarity = SSIM of only those 8x8 blocks whose original contains sharp, high-contrast edges (letters, lines)
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
typedef unsigned char u8;
static double sse(const u8* a, const u8* b, int s, int w, int h) { long long t = 0; for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) { int d = a[y * s + x] - b[y * s + x]; t += d * d; } return t; }
static double psnr(double m) { return m < .01 ? 68.13 : 10 * log10(65025 / m); }
int main(int c, char** v) {
    int w = atoi(v[1]), h = atoi(v[2]); size_t n = (size_t)w * h * 3 / 2; u8 *a = malloc(n), *b = malloc(n); FILE *f = fopen(v[3], "rb"), *g = fopen(v[4], "rb"); if (!f || !g) return 1;
    for (;;) {
        size_t r = fread(a, 1, n, f), q = fread(b, 1, n, g); if (r != q) { fprintf(stderr, "frame count differs\n"); return 1; } if (r != n) return 0;
        size_t L = (size_t)w * h, C = L / 4; double m = (6 * sse(a, b, w, w, h) / L + sse(a + L, b + L, w / 2, w / 2, h / 2) / C + sse(a + L + C, b + L + C, w / 2, w / 2, h / 2) / C) / 8, worst = 0, S = 0, X = 0; int k = 0, kx = 0;
        for (int y = 0; y + 64 <= h; y += 64) for (int x = 0; x + 64 <= w; x += 64) worst = fmax(worst, sse(a + y * w + x, b + y * w + x, w, 64, 64) / 4096);
        for (int y = 0; y + 8 <= h; y += 8) for (int x = 0; x + 8 <= w; x += 8, k++) { int lo = 255, hi = 0, e = 0; long sa = 0, sb = 0, aa = 0, bb = 0, ab = 0; for (int j = 0; j < 8; j++) for (int i = 0; i < 8; i++) { int p = a[(y + j) * w + x + i], z = b[(y + j) * w + x + i]; if (p < lo) lo = p; if (p > hi) hi = p; if (i && abs(p - a[(y + j) * w + x + i - 1]) > 40) e++; sa += p; sb += z; aa += p * p; bb += z * z; ab += p * z; }
            double ma = sa / 64., mb = sb / 64., va = aa / 64. - ma * ma, vb = bb / 64. - mb * mb, co = ab / 64. - ma * mb; double s = (2 * ma * mb + 6.5025) * (2 * co + 58.5225) / ((ma * ma + mb * mb + 6.5025) * (va + vb + 58.5225)); S += s; if (hi - lo > 80 && e >= 6) { X += s; kx++; } }
        printf("%.4f,%.6f,%.4f,%.6f\n", psnr(m), S / k, psnr(worst), kx ? X / kx : 1.0);
    }
}
