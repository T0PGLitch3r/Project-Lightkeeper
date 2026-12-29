// The text of the mod menu without the fonts of the system: a console has none. See menu_font.c.
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <wchar.h>

typedef struct { uint8_t *bits; int w, h, top, bottom; } font_page;  // rows of B, G, R, A, premultiplied; nothing is drawn above top or from bottom on
// One line, in the middle of the height of the box. size: of the letters in pixels. align: 0 left, 1 middle, 2 right. What is too long ends in "..."
void font_text(const font_page *to, const wchar_t *s, float x, float y, float w, float h, float size, bool strong, uint32_t argb, int align);
