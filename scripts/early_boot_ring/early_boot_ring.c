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

#include "early_boot_logo.h"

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

static uint8_t *decode_logo_rgb(void)
{
    size_t total = (size_t)LOGO_W * (size_t)LOGO_H;
    uint8_t *buf = (uint8_t *)calloc(total, 3);
    if (!buf) {
        return NULL;
    }
    size_t out = 0;
    for (size_t i = 0; i + 3 < LOGO_RLE_LEN && out < total; i += 4) {
        uint8_t cnt = g_logo_rle[i];
        uint8_t r = g_logo_rle[i + 1];
        uint8_t g = g_logo_rle[i + 2];
        uint8_t b = g_logo_rle[i + 3];
        for (uint8_t k = 0; k < cnt && out < total; k++) {
            buf[out * 3 + 0] = r;
            buf[out * 3 + 1] = g;
            buf[out * 3 + 2] = b;
            out++;
        }
    }
    return buf;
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

    uint8_t *logo = decode_logo_rgb();
    if (!logo) {
        munmap(fb, fb_size);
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

    // Draw full-color logo matching BootPicturePlayer exact coordinates
    for (int fy = off_y; fy < off_y + real; fy++) {
        uint32_t *row = (uint32_t *)(fb + (size_t)fy * finfo.line_length);
        for (int fx = off_x; fx < off_x + real; fx++) {
            int u, v;
            if (portrait) {
                v = (fx * 800) / real;
                u = 799 - ((fy - off_y) * 800) / real;
            } else {
                u = ((fx - off_x) * 800) / real;
                v = (fy * 800) / real;
            }
            if (u >= LOGO_X0 && u < LOGO_X0 + LOGO_W && v >= LOGO_Y0 && v < LOGO_Y0 + LOGO_H) {
                size_t idx = ((size_t)(v - LOGO_Y0) * LOGO_W + (size_t)(u - LOGO_X0)) * 3;
                uint8_t r = logo[idx + 0];
                uint8_t g = logo[idx + 1];
                uint8_t b = logo[idx + 2];
                if (r | g | b) {
                    row[fx] = pack_rgb(&vinfo, r, g, b);
                }
            }
        }
    }
    free(logo);
    ioctl(fd, FBIOPAN_DISPLAY, &vinfo);

    // Compute framebuffer bounding box for ring centered at upright (400, 585), half-box 42
    const float CX = 400.0f;
    const float CY = 585.0f;
    const float R = 26.0f;
    const float HW = 2.3f;
    const float ARC_SPAN = 235.0f;

    int rx0, rx1, ry0, ry1;
    if (portrait) {
        rx0 = (int)((CY - 44.0f) * real / 800.0f);
        rx1 = (int)((CY + 44.0f) * real / 800.0f);
        ry0 = off_y + (int)((799.0f - (CX + 44.0f)) * real / 800.0f);
        ry1 = off_y + (int)((799.0f - (CX - 44.0f)) * real / 800.0f);
    } else {
        rx0 = off_x + (int)((CX - 44.0f) * real / 800.0f);
        rx1 = off_x + (int)((CX + 44.0f) * real / 800.0f);
        ry0 = (int)((CY - 44.0f) * real / 800.0f);
        ry1 = (int)((CY + 44.0f) * real / 800.0f);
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

        for (int fy = ry0; fy <= ry1; fy++) {
            uint32_t *row = (uint32_t *)(fb + (size_t)fy * finfo.line_length);
            for (int fx = rx0; fx <= rx1; fx++) {
                float u, v;
                if (portrait) {
                    v = ((float)fx * 800.0f) / (float)real;
                    u = 799.0f - ((float)(fy - off_y) * 800.0f) / (float)real;
                } else {
                    u = ((float)(fx - off_x) * 800.0f) / (float)real;
                    v = ((float)fy * 800.0f) / (float)real;
                }
                float dx = u - CX;
                float dy = v - CY;
                float dist = sqrtf(dx * dx + dy * dy);
                float edge = fabsf(dist - R);
                if (edge > HW + 1.0f) {
                    row[fx] = black_px;
                    continue;
                }
                float cov = clampf((HW + 0.7f - edge) / 1.4f, 0.0f, 1.0f);
                float deg = atan2f(dy, dx) * 57.2957795f;
                float behind = head_deg - deg;
                while (behind < 0.0f) behind += 360.0f;
                while (behind >= 360.0f) behind -= 360.0f;

                float r = 36.0f, g = 48.0f, b = 66.0f;
                if (behind <= ARC_SPAN) {
                    float t = 1.0f - (behind / ARC_SPAN); // 0 = tail, 1 = head
                    float op = powf(t, 1.45f);
                    if (t < 0.84f) {
                        float w = t / 0.84f;
                        float ar = 28.0f * (1.0f - w) + 52.0f * w;
                        float ag = 145.0f * (1.0f - w) + 232.0f * w;
                        float ab = 255.0f * (1.0f - w) + 184.0f * w;
                        r = ar * op + 36.0f * (1.0f - op);
                        g = ag * op + 48.0f * (1.0f - op);
                        b = ab * op + 66.0f * (1.0f - op);
                    } else {
                        float w = (t - 0.84f) / 0.16f;
                        r = (52.0f * (1.0f - w) + 225.0f * w) * op;
                        g = (232.0f * (1.0f - w) + 255.0f * w) * op;
                        b = (184.0f * (1.0f - w) + 248.0f * w) * op;
                    }
                }
                row[fx] = pack_rgb(&vinfo,
                    (uint8_t)clampf(r * cov, 0.0f, 255.0f),
                    (uint8_t)clampf(g * cov, 0.0f, 255.0f),
                    (uint8_t)clampf(b * cov, 0.0f, 255.0f));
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
