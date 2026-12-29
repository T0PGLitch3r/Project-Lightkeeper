// See menu_font.h. stb_truetype draws the letters of a font that is inside the program (menu_font.S), so this needs nothing of Windows.
#include "menu_font.h"
#include <stdlib.h>
#include <string.h>
#define STBTT_STATIC
#define STB_TRUETYPE_IMPLEMENTATION
#include "../third_party/stb_truetype.h"

extern const unsigned char menu_font_regular[], menu_font_strong[];
static stbtt_fontinfo g_font[2];

static float step(const stbtt_fontinfo *f, float scale, wchar_t c, wchar_t next) {
    int wide, left;
    stbtt_GetCodepointHMetrics(f, c, &wide, &left);
    return scale * (float)(wide + (next ? stbtt_GetCodepointKernAdvance(f, c, next) : 0));
}

void font_text(const font_page *to, const wchar_t *s, float x, float y, float w, float h, float size, bool strong, uint32_t argb, int align) {
    static int ready;
    if (!ready) ready = stbtt_InitFont(&g_font[0], menu_font_regular, 0) && stbtt_InitFont(&g_font[1], menu_font_strong, 0) ? 1 : -1;
    if (ready < 0) return;
    const stbtt_fontinfo *f = &g_font[strong];
    const float scale = stbtt_ScaleForMappingEmToPixels(f, size);
    wchar_t line[256];
    int n = 0;
    float wide = 0;
    for (; s[n] && n < 250; n++) wide += step(f, scale, line[n] = s[n], s[n + 1]);
    if (wide > w + 0.5f) {
        const float dots = 3 * step(f, scale, L'.', 0);
        while (n && wide + dots > w) { n--; wide -= step(f, scale, s[n], s[n + 1]); }
        for (int k = 0; k < 3; k++) line[n++] = L'.';
        wide += dots;
    }
    line[n] = 0;
    int up, down, gap;
    stbtt_GetFontVMetrics(f, &up, &down, &gap);
    float at = x + (align == 1 ? (w - wide) / 2 : align == 2 ? w - wide : 0);
    const int base = (int)(y + (h + scale * (float)(up + down)) / 2 + 0.5f);
    const uint32_t part[4] = { argb & 255, argb >> 8 & 255, argb >> 16 & 255, 255 };
    for (int i = 0; i < n; at += step(f, scale, line[i], line[i + 1]), i++) {
        int gw, gh, gx, gy;
        const float whole = (float)(int)at;
        unsigned char *shape = stbtt_GetCodepointBitmapSubpixel(f, scale, scale, at - whole, 0, line[i], &gw, &gh, &gx, &gy);
        if (!shape) continue;
        for (int row = 0; row < gh; row++) {
            const int py = base + gy + row;
            if (py < to->top || py >= to->bottom || py < 0 || py >= to->h) continue;
            for (int col = 0; col < gw; col++) {
                const int px = (int)whole + gx + col;
                const uint32_t a = shape[row * gw + col] * (argb >> 24) / 255;
                if (!a || px < 0 || px >= to->w) continue;
                uint8_t *p = to->bits + ((size_t)py * to->w + px) * 4;
                for (int k = 0; k < 4; k++) p[k] = (uint8_t)((part[k] * a + p[k] * (255 - a) + 127) / 255);
            }
        }
        stbtt_FreeBitmap(shape, NULL);
    }
}
