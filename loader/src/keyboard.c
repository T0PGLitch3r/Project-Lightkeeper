// See keyboard.h. input.c says what the controller does and passes on what is typed as key messages of the window, so the text field of the game and the
// search of the mod menu need to know nothing of this. One thread only, that of the controllers.
#include "keyboard.h"
#include "menu_font.h"
#include "menu_vk.h"
#include <math.h>
#include <stdlib.h>
#include <string.h>

enum { ROWS = 5, KEYS = 10, WIDE = 700, KEY_H = 42, GAP = 6, SIDE = 14, LINE = 46, FOOT = 28, HIGH = LINE + ROWS * (KEY_H + GAP) + FOOT + 6 };
static const wchar_t *const LETTERS[2][4] = {
    { L"1234567890", L"qwertyuiop", L"asdfghjkl'", L"zxcvbnm,.-" },
    { L"!@#$%^&*()", L"+=/\\|<>[]{", L"}~`\"':;?_\x20AC", L"\x00A3\x00E9\x00E8\x00E1\x00F1\x00FC\x00F6\x00E4\x00DF\x00E7" } };
// The last row: capitals, signs, space, erase, done. Which key of a row above is over each
static const int WIDTH[5] = { 2, 2, 3, 1, 2 };
static int g_row, g_key, g_capitals;  // g_capitals: 1 for one letter, 2 until it is pressed again
static bool g_signs;

static int last_of(int key) { int i = 0, end = WIDTH[0]; while (key >= end) end += WIDTH[++i]; return i; }
static wchar_t letter(int row, int key) {
    wchar_t c = LETTERS[g_signs][row][key];
    return g_capitals && !g_signs && c >= L'a' && c <= L'z' ? (wchar_t)(c - 32) : c;
}

void keyboard_open(const wchar_t *text) {
    g_row = 1; g_key = 0; g_signs = false;
    g_capitals = !text[0];  // a name begins with one
}
int keyboard_press(int what) {
    switch (what) {
    case KEYS_UP: g_row = (g_row + ROWS - 1) % ROWS; break;
    case KEYS_DOWN: g_row = (g_row + 1) % ROWS; break;
    case KEYS_LEFT: case KEYS_RIGHT: {
        const int by = what == KEYS_LEFT ? KEYS - 1 : 1, was = last_of(g_key);
        do g_key = (g_key + by) % KEYS; while (g_row == ROWS - 1 && last_of(g_key) == was);
        break;
    }
    case KEYS_CAPITALS: g_capitals = (g_capitals + 1) % 3; g_signs = false; break;
    case KEYS_SIGNS: g_signs = !g_signs; break;
    case KEYS_ERASE: return TYPED_ERASE;
    case KEYS_SPACE: return L' ';
    case KEYS_DONE: return TYPED_DONE;
    case KEYS_CLOSE: return TYPED_CLOSE;
    case KEYS_PRESS: {
        if (g_row == ROWS - 1) { static const int is[5] = { KEYS_CAPITALS, KEYS_SIGNS, KEYS_SPACE, KEYS_ERASE, KEYS_DONE }; return keyboard_press(is[last_of(g_key)]); }
        const wchar_t c = letter(g_row, g_key);
        if (g_capitals == 1 && !g_signs) g_capitals = 0;
        return c;
    }
    }
    return TYPED_NOTHING;
}

// ---- how it looks ----
static font_page g_page;
static float g_s;
static void box(float x, float y, float w, float h, float round, uint32_t c) {
    x *= g_s; y *= g_s; w *= g_s; h *= g_s; round *= g_s;
    for (int py = max(0, (int)y); py < min(g_page.h, (int)(y + h) + 1); py++)
        for (int px = max(0, (int)x); px < min(g_page.w, (int)(x + w) + 1); px++) {
            // How far the middle of the pixel is outside of the box
            float dx = fabsf(px + 0.5f - x - w / 2) - w / 2 + round, dy = fabsf(py + 0.5f - y - h / 2) - h / 2 + round;
            float out = (dx > 0 && dy > 0 ? sqrtf(dx * dx + dy * dy) : max(dx, dy)) - round, a = out < -0.5f ? 1 : out > 0.5f ? 0 : 0.5f - out;
            uint8_t *p = g_page.bits + ((size_t)py * g_page.w + px) * 4;
            for (int k = 0; k < 3; k++) p[k] = (uint8_t)(p[k] * (1 - a) + (c >> 8 * k & 255) * a + 0.5f);
            p[3] = 255;
        }
}
static void say(const wchar_t *s, float x, float y, float w, float h, float size, bool strong, uint32_t c, int align) { font_text(&g_page, s, x * g_s, y * g_s, w * g_s, h * g_s, size * g_s, strong, c, align); }

void keyboard_show(const wchar_t *text, int w, int h, bool right, bool playstation) {
    static struct { wchar_t text[256]; int w, h, row, key, capitals; bool seen, right, signs; } was;
    if (!text || w <= 0 || h <= 0) { if (was.seen) menu_picture(2, 0, 0, 0, 0, NULL); was.seen = false; return; }
    if (was.seen && !wcsncmp(was.text, text, 255) && was.w == w && was.h == h && was.right == right && was.row == g_row && was.key == g_key && was.capitals == g_capitals && was.signs == g_signs) return;
    wcsncpy(was.text, text, 255);
    was.w = w; was.h = h; was.right = right; was.row = g_row; was.key = g_key; was.capitals = g_capitals; was.signs = g_signs; was.seen = true;

    g_s = min(h / 720.0f, w / 1280.0f);
    const int pw = (int)(WIDE * g_s), ph = (int)(HIGH * g_s);
    uint8_t *bits = calloc((size_t)pw * ph, 4);
    if (!bits) return;
    g_page = (font_page){ bits, pw, ph, 0, ph };
    box(0, 0, WIDE, HIGH, 0, 0x2A4270);
    box(1, 1, WIDE - 2, HIGH - 2, 0, 0x05080F);
    // The end of a long text is what counts
    const size_t n = wcslen(text), from = n > 60 ? n - 60 : 0;
    wchar_t line[64];
    _snwprintf(line, 64, L"%ls_", text + from);
    line[63] = 0;
    box(SIDE, 8, WIDE - 2 * SIDE, LINE - 12, 6, 0x0C172C);
    say(line, SIDE + 12, 8, WIDE - 2 * SIDE - 24, LINE - 12, 17, false, 0xFFF0F3F8, 0);
    const float one = (WIDE - 2.0f * SIDE + GAP) / KEYS;
    for (int r = 0; r < ROWS; r++) {
        const float y = LINE + 4 + (float)r * (KEY_H + GAP);
        for (int k = 0, i = 0; k < KEYS; i++) {
            const bool last = r == ROWS - 1;
            const int wide = last ? WIDTH[i] : 1;
            const bool on = g_row == r && (last ? last_of(g_key) == i : g_key == k);
            const bool lit = last && ((i == 0 && g_capitals) || (i == 1 && g_signs));
            const float x = SIDE + one * k, kw = one * wide - GAP;
            box(x, y, kw, KEY_H, 6, on ? 0x6F9BEA : lit ? 0x2A4270 : 0x15223D);
            static const wchar_t *const names[5] = { L"Shift", L"#+=", L"Space", L"Delete", L"Done" };
            wchar_t c[2] = { last ? 0 : letter(r, k), 0 };
            const wchar_t *name = last ? i == 0 && g_capitals == 2 ? L"SHIFT" : i == 1 && g_signs ? L"abc" : names[i] : c;
            say(name, x, y, kw, KEY_H, last ? 14 : 19, true, on ? 0xFF05080F : 0xFFF0F3F8, 1);
            k += wide;
        }
    }
    say(playstation ? L"Cross type   \x2022   Square delete   \x2022   Triangle space   \x2022   L1 shift   \x2022   R1 signs   \x2022   R2 done   \x2022   Circle close" :
                      L"A type   \x2022   X delete   \x2022   Y space   \x2022   LB shift   \x2022   RB signs   \x2022   RT done   \x2022   B close", SIDE, HIGH - FOOT - 2, WIDE - 2 * SIDE, FOOT, 12, false, 0xFFA3B0C6, 1);
    menu_picture(2, right ? w - pw - (int)(16 * g_s) : (w - pw) / 2, h - ph - (int)(12 * g_s), pw, ph, bits);
    free(bits);
}
