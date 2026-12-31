#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include <errno.h>
#include <fcntl.h>
#include <linux/fb.h>
#include <math.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>

#include "early_boot_logo_4k.h"

static volatile sig_atomic_t g_stop = 0;

static void handle_sig(int sig)
{
    (void)sig;
    g_stop = 1;
}

static inline float clampf(float v, float lo, float hi)
{
    return v < lo ? lo : (v > hi ? hi : v);
}

static inline uint32_t pack_rgb(const struct fb_var_screeninfo *v, uint8_t r, uint8_t g, uint8_t b)
{
    uint32_t px = ((uint32_t)r << v->red.offset) |
                  ((uint32_t)g << v->green.offset) |
                  ((uint32_t)b << v->blue.offset);
    if (v->transp.length > 0) {
        px |= (0xFFu << v->transp.offset);
    }
    return px;
}

static uint64_t monotonic_ms(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000ULL + (uint64_t)(ts.tv_nsec / 1000000ULL);
}

static int open_fb_with_retry(void)
{
    const char *paths[] = {"/dev/graphics/fb0", "/dev/fb0"};
    for (int attempt = 0; attempt < 60 && !g_stop; attempt++) {
        for (size_t i = 0; i < 2; i++) {
            int fd = open(paths[i], O_RDWR);
            if (fd >= 0) {
                return fd;
            }
        }
        usleep(50000);
    }
    return -1;
}

static uint8_t *decode_rle_rgb(const uint8_t *rle, size_t rle_len, int w, int h)
{
    size_t total = (size_t)w * (size_t)h;
    uint8_t *buf = (uint8_t *)calloc(total, 3);
    if (!buf) {
        return NULL;
    }
    size_t out = 0;
    for (size_t i = 0; i + 3 < rle_len && out < total; i += 4) {
        uint8_t cnt = rle[i];
        uint8_t r = rle[i + 1];
        uint8_t g = rle[i + 2];
        uint8_t b = rle[i + 3];
        for (uint8_t k = 0; k < cnt && out < total; k++) {
            buf[out * 3 + 0] = r;
            buf[out * 3 + 1] = g;
            buf[out * 3 + 2] = b;
            out++;
        }
    }
    return buf;
}

static inline void sample_area(const uint8_t *img, int w, int h,
                               float x0f, float y0f, float x1f, float y1f,
                               uint8_t *or_, uint8_t *og_, uint8_t *ob_)
{
    float total_area = (x1f - x0f) * (y1f - y0f);
    if (total_area <= 0.0f) {
        *or_ = *og_ = *ob_ = 0;
        return;
    }
    int ix0 = (int)floorf(x0f);
    int iy0 = (int)floorf(y0f);
    int ix1 = (int)ceilf(x1f) - 1;
    int iy1 = (int)ceilf(y1f) - 1;
    if (ix0 < 0) ix0 = 0;
    if (iy0 < 0) iy0 = 0;
    if (ix1 >= w) ix1 = w - 1;
    if (iy1 >= h) iy1 = h - 1;
    float sr = 0.0f, sg = 0.0f, sb = 0.0f;
    for (int iy = iy0; iy <= iy1; iy++) {
        float y_lo = (float)iy > y0f ? (float)iy : y0f;
        float y_hi = (float)(iy + 1) < y1f ? (float)(iy + 1) : y1f;
        float wy = y_hi - y_lo;
        if (wy <= 0.0f) continue;
        const uint8_t *row = img + (size_t)iy * (size_t)w * 3;
        for (int ix = ix0; ix <= ix1; ix++) {
            float x_lo = (float)ix > x0f ? (float)ix : x0f;
            float x_hi = (float)(ix + 1) < x1f ? (float)(ix + 1) : x1f;
            float wx = x_hi - x_lo;
            if (wx <= 0.0f) continue;
            float area = wx * wy;
            sr += (float)row[(size_t)ix * 3 + 0] * area;
            sg += (float)row[(size_t)ix * 3 + 1] * area;
            sb += (float)row[(size_t)ix * 3 + 2] * area;
        }
    }
    float inv_area = 1.0f / total_area;
    *or_ = (uint8_t)clampf(sr * inv_area + 0.5f, 0.0f, 255.0f);
    *og_ = (uint8_t)clampf(sg * inv_area + 0.5f, 0.0f, 255.0f);
    *ob_ = (uint8_t)clampf(sb * inv_area + 0.5f, 0.0f, 255.0f);
}

static inline void sample_bilinear(const uint8_t *img, int w, int h, float sx, float sy,
                                   uint8_t *or_, uint8_t *og_, uint8_t *ob_)
{
    if (sx < 0.0f) sx = 0.0f;
    if (sy < 0.0f) sy = 0.0f;
    int x0 = (int)sx;
    int y0 = (int)sy;
    int x1 = x0 + 1 < w ? x0 + 1 : w - 1;
    int y1 = y0 + 1 < h ? y0 + 1 : h - 1;
    if (x0 >= w) x0 = w - 1;
    if (y0 >= h) y0 = h - 1;
    float fx = sx - (float)x0;
    float fy = sy - (float)y0;
    const uint8_t *p00 = img + ((size_t)y0 * w + x0) * 3;
    const uint8_t *p10 = img + ((size_t)y0 * w + x1) * 3;
    const uint8_t *p01 = img + ((size_t)y1 * w + x0) * 3;
    const uint8_t *p11 = img + ((size_t)y1 * w + x1) * 3;
    float w00 = (1.0f - fx) * (1.0f - fy);
    float w10 = fx * (1.0f - fy);
    float w01 = (1.0f - fx) * fy;
    float w11 = fx * fy;
    *or_ = (uint8_t)clampf(p00[0] * w00 + p10[0] * w10 + p01[0] * w01 + p11[0] * w11 + 0.5f, 0.0f, 255.0f);
    *og_ = (uint8_t)clampf(p00[1] * w00 + p10[1] * w10 + p01[1] * w01 + p11[1] * w11 + 0.5f, 0.0f, 255.0f);
    *ob_ = (uint8_t)clampf(p00[2] * w00 + p10[2] * w10 + p01[2] * w01 + p11[2] * w11 + 0.5f, 0.0f, 255.0f);
}

int main(void)
{
    struct sigaction sa;
    memset(&sa, 0, sizeof(sa));
    sa.sa_handler = handle_sig;
    sigaction(SIGTERM, &sa, NULL);
    sigaction(SIGINT, &sa, NULL);

    int fd = open_fb_with_retry();
    if (fd < 0) {
        return 0;
    }

    struct fb_var_screeninfo vinfo;
    struct fb_fix_screeninfo finfo;
    if (ioctl(fd, FBIOGET_VSCREENINFO, &vinfo) < 0 ||
        ioctl(fd, FBIOGET_FSCREENINFO, &finfo) < 0) {
        close(fd);
        return 0;
    }
    if (vinfo.bits_per_pixel != 32 || vinfo.xres == 0 || vinfo.yres == 0) {
        close(fd);
        return 0;
    }

    size_t fb_size = (size_t)finfo.line_length * (size_t)vinfo.yres;
    uint8_t *fb = (uint8_t *)mmap(NULL, fb_size, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    if (fb == MAP_FAILED) {
        close(fd);
        return 0;
    }

    const int portrait = (vinfo.yres > vinfo.xres);
    const int real = portrait ? (int)vinfo.xres : (int)vinfo.yres;
    const int off_x = portrait ? 0 : ((int)vinfo.xres - real) / 2;
    const int off_y = portrait ? ((int)vinfo.yres - real) / 2 : 0;
    const uint32_t black_px = pack_rgb(&vinfo, 0, 0, 0);

    // Clear entire screen to pure black
    for (uint32_t y = 0; y < vinfo.yres; y++) {
        uint32_t *row = (uint32_t *)(fb + (size_t)y * finfo.line_length);
        for (uint32_t x = 0; x < vinfo.xres; x++) {
            row[x] = black_px;
        }
    }

    // Decode unified 2560x2560 4K master logo for both portrait (LCD2, 90° CCW) and landscape (HDMI)
    uint8_t *logo4k = decode_rle_rgb(g_logo4k_rle, LOGO4K_RLE_LEN, LOGO4K_W, LOGO4K_H);
    if (!logo4k) {
        munmap(fb, fb_size);
        close(fd);
        return 0;
    }

    const float inv = (float)LOGO4K_SQ_SIZE / (float)real;
    if (portrait) {
        // LCD2 portrait path: 90° CCW mapping from 2560x2560 master with area-averaged downsampling
        int dx0 = (int)((float)LOGO4K_Y0 / inv) - 1;
        int dx1 = (int)((float)(LOGO4K_Y0 + LOGO4K_H) / inv) + 1;
        int dy0 = off_y + (int)((float)(LOGO4K_SQ_SIZE - (LOGO4K_X0 + LOGO4K_W)) / inv) - 1;
        int dy1 = off_y + (int)((float)(LOGO4K_SQ_SIZE - LOGO4K_X0) / inv) + 1;
        if (dx0 < 0) dx0 = 0;
        if (dy0 < off_y) dy0 = off_y;
        if (dx1 >= (int)vinfo.xres) dx1 = (int)vinfo.xres - 1;
        if (dy1 >= off_y + real) dy1 = off_y + real - 1;
        for (int fy = dy0; fy <= dy1; fy++) {
            float u0 = (float)LOGO4K_SQ_SIZE - (float)(fy - off_y + 1) * inv - (float)LOGO4K_X0;
            float u1 = (float)LOGO4K_SQ_SIZE - (float)(fy - off_y) * inv - (float)LOGO4K_X0;
            if (u1 <= 0.0f || u0 >= (float)LOGO4K_W) continue;
            uint32_t *row = (uint32_t *)(fb + (size_t)fy * finfo.line_length);
            for (int fx = dx0; fx <= dx1; fx++) {
                float v0 = (float)fx * inv - (float)LOGO4K_Y0;
                float v1 = (float)(fx + 1) * inv - (float)LOGO4K_Y0;
                if (v1 <= 0.0f || v0 >= (float)LOGO4K_H) continue;
                uint8_t r, g, b;
                if (inv > 1.0f) {
                    sample_area(logo4k, LOGO4K_W, LOGO4K_H, u0, v0, u1, v1, &r, &g, &b);
                } else {
                    sample_bilinear(logo4k, LOGO4K_W, LOGO4K_H, 0.5f * (u0 + u1) - 0.5f, 0.5f * (v0 + v1) - 0.5f, &r, &g, &b);
                }
                if (r | g | b) {
                    row[fx] = pack_rgb(&vinfo, r, g, b);
                }
            }
        }
    } else if (real == LOGO4K_SQ_SIZE) {
        for (int ly = 0; ly < LOGO4K_H; ly++) {
            int fy = LOGO4K_Y0 + ly;
            if (fy < 0 || fy >= (int)vinfo.yres) continue;
            uint32_t *row = (uint32_t *)(fb + (size_t)fy * finfo.line_length);
            const uint8_t *src = logo4k + (size_t)ly * LOGO4K_W * 3;
            for (int lx = 0; lx < LOGO4K_W; lx++) {
                int fx = off_x + LOGO4K_X0 + lx;
                if (fx < 0 || fx >= (int)vinfo.xres) continue;
                uint8_t r = src[lx * 3 + 0];
                uint8_t g = src[lx * 3 + 1];
                uint8_t b = src[lx * 3 + 2];
                if (r | g | b) {
                    row[fx] = pack_rgb(&vinfo, r, g, b);
                }
            }
        }
    } else {
        int dy0 = (int)((float)LOGO4K_Y0 / inv) - 1;
        int dy1 = (int)((float)(LOGO4K_Y0 + LOGO4K_H) / inv) + 1;
        int dx0 = off_x + (int)((float)LOGO4K_X0 / inv) - 1;
        int dx1 = off_x + (int)((float)(LOGO4K_X0 + LOGO4K_W) / inv) + 1;
        if (dy0 < 0) dy0 = 0;
        if (dx0 < 0) dx0 = 0;
        if (dy1 >= (int)vinfo.yres) dy1 = (int)vinfo.yres - 1;
        if (dx1 >= (int)vinfo.xres) dx1 = (int)vinfo.xres - 1;
        for (int fy = dy0; fy <= dy1; fy++) {
            float sy0 = (float)fy * inv - (float)LOGO4K_Y0;
            float sy1 = (float)(fy + 1) * inv - (float)LOGO4K_Y0;
            if (sy1 <= 0.0f || sy0 >= (float)LOGO4K_H) continue;
            uint32_t *row = (uint32_t *)(fb + (size_t)fy * finfo.line_length);
            for (int fx = dx0; fx <= dx1; fx++) {
                float sx0 = (float)(fx - off_x) * inv - (float)LOGO4K_X0;
                float sx1 = (float)(fx - off_x + 1) * inv - (float)LOGO4K_X0;
                if (sx1 <= 0.0f || sx0 >= (float)LOGO4K_W) continue;
                uint8_t r, g, b;
                if (inv > 1.0f) {
                    sample_area(logo4k, LOGO4K_W, LOGO4K_H, sx0, sy0, sx1, sy1, &r, &g, &b);
                } else {
                    sample_bilinear(logo4k, LOGO4K_W, LOGO4K_H, 0.5f * (sx0 + sx1) - 0.5f, 0.5f * (sy0 + sy1) - 0.5f, &r, &g, &b);
                }
                if (r | g | b) {
                    row[fx] = pack_rgb(&vinfo, r, g, b);
                }
            }
        }
    }
    free(logo4k);
    ioctl(fd, FBIOPAN_DISPLAY, &vinfo);

    // Unified concentric rounded-cap ring geometry matching BootPicturePlayer in both portrait and landscape
    const float SQ = (float)LOGO4K_SQ_SIZE;
    const float CX = 1280.0f;
    const float CY = 1738.0f;
    const float R = 64.0f;
    const float HW = 5.25f;
    const float HALF_BOX = 90.0f;
    const float ARC_SPAN = 235.0f;
    const float AA_HALF = 0.75f * (SQ / (float)real);
    const float TRACK_R = 34.0f;
    const float TRACK_G = 46.0f;
    const float TRACK_B = 64.0f;

    int rx0, rx1, ry0, ry1;
    if (portrait) {
        rx0 = (int)((CY - HALF_BOX) * real / SQ) - 1;
        rx1 = (int)((CY + HALF_BOX) * real / SQ) + 1;
        ry0 = off_y + (int)((SQ - (CX + HALF_BOX)) * real / SQ) - 1;
        ry1 = off_y + (int)((SQ - (CX - HALF_BOX)) * real / SQ) + 1;
    } else {
        rx0 = off_x + (int)((CX - HALF_BOX) * real / SQ) - 1;
        rx1 = off_x + (int)((CX + HALF_BOX) * real / SQ) + 1;
        ry0 = (int)((CY - HALF_BOX) * real / SQ) - 1;
        ry1 = (int)((CY + HALF_BOX) * real / SQ) + 1;
    }
    if (rx0 < 0) rx0 = 0;
    if (ry0 < 0) ry0 = 0;
    if (rx1 >= (int)vinfo.xres) rx1 = (int)vinfo.xres - 1;
    if (ry1 >= (int)vinfo.yres) ry1 = (int)vinfo.yres - 1;

    const uint64_t t_start = monotonic_ms();
    const uint64_t MAX_RUN_MS = 15000ULL;
    const int REV_FRAMES = 35;
    int frame = 0;

    while (!g_stop) {
        uint64_t now = monotonic_ms();
        if (now - t_start >= MAX_RUN_MS) {
            break;
        }
        float phase = (float)(frame % REV_FRAMES) / (float)REV_FRAMES;
        float eased = phase + 0.06f * sinf(6.2831853f * phase) / 6.2831853f;
        float head_deg = -90.0f + 360.0f * eased;
        float head_rad = head_deg * 0.0174532925f;
        float hx = R * cosf(head_rad);
        float hy = R * sinf(head_rad);

        for (int fy = ry0; fy <= ry1; fy++) {
            uint32_t *row = (uint32_t *)(fb + (size_t)fy * finfo.line_length);
            for (int fx = rx0; fx <= rx1; fx++) {
                float u, v;
                if (portrait) {
                    v = (((float)fx + 0.5f) * SQ) / (float)real;
                    u = SQ - (((float)(fy - off_y) + 0.5f) * SQ) / (float)real;
                } else {
                    u = (((float)(fx - off_x) + 0.5f) * SQ) / (float)real;
                    v = (((float)fy + 0.5f) * SQ) / (float)real;
                }
                float dx = u - CX;
                float dy = v - CY;
                float dist = sqrtf(dx * dx + dy * dy);
                float edge = fabsf(dist - R);
                float cov = clampf((HW + AA_HALF - edge) / (2.0f * AA_HALF), 0.0f, 1.0f);
                float hdx = dx - hx;
                float hdy = dy - hy;
                float hdist = sqrtf(hdx * hdx + hdy * hdy);
                float cap_cov = clampf((HW + AA_HALF - hdist) / (2.0f * AA_HALF), 0.0f, 1.0f);
                float final_cov = cov > cap_cov ? cov : cap_cov;
                if (final_cov <= 0.0f) {
                    row[fx] = black_px;
                    continue;
                }
                float deg = atan2f(dy, dx) * 57.2957795f;
                float behind = head_deg - deg;
                while (behind < 0.0f) behind += 360.0f;
                while (behind >= 360.0f) behind -= 360.0f;

                float r = TRACK_R, g = TRACK_G, b = TRACK_B;
                if (behind <= ARC_SPAN) {
                    float t = 1.0f - (behind / ARC_SPAN); // 0 = tail, 1 = head
                    float op = powf(t, 1.45f);
                    if (t < 0.84f) {
                        float w = t / 0.84f;
                        float ar = 28.0f * (1.0f - w) + 52.0f * w;
                        float ag = 145.0f * (1.0f - w) + 232.0f * w;
                        float ab = 255.0f * (1.0f - w) + 184.0f * w;
                        r = ar * op + TRACK_R * (1.0f - op);
                        g = ag * op + TRACK_G * (1.0f - op);
                        b = ab * op + TRACK_B * (1.0f - op);
                    } else {
                        float w = (t - 0.84f) / 0.16f;
                        r = (52.0f * (1.0f - w) + 225.0f * w) * op + TRACK_R * (1.0f - op);
                        g = (232.0f * (1.0f - w) + 255.0f * w) * op + TRACK_G * (1.0f - op);
                        b = (184.0f * (1.0f - w) + 248.0f * w) * op + TRACK_B * (1.0f - op);
                    }
                }
                if (cap_cov > 0.01f) {
                    float cr = 225.0f * cap_cov;
                    float cg = 255.0f * cap_cov;
                    float cb = 248.0f * cap_cov;
                    if (cr > r) r = cr;
                    if (cg > g) g = cg;
                    if (cb > b) b = cb;
                }
                row[fx] = pack_rgb(&vinfo,
                    (uint8_t)clampf(r * final_cov, 0.0f, 255.0f),
                    (uint8_t)clampf(g * final_cov, 0.0f, 255.0f),
                    (uint8_t)clampf(b * final_cov, 0.0f, 255.0f));
            }
        }
        ioctl(fd, FBIOPAN_DISPLAY, &vinfo);
        frame++;
        usleep(33333);
    }

    munmap(fb, fb_size);
    close(fd);
    return 0;
}
