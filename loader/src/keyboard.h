// A keyboard for a controller, in the picture of the game: where there is no other (docs/text_input.md). See keyboard.c.
#pragma once
#include <stdbool.h>
#include <wchar.h>

enum { KEYS_UP, KEYS_DOWN, KEYS_LEFT, KEYS_RIGHT, KEYS_PRESS, KEYS_ERASE, KEYS_SPACE, KEYS_CAPITALS, KEYS_SIGNS, KEYS_DONE, KEYS_CLOSE };
enum { TYPED_NOTHING = 0, TYPED_ERASE = -1, TYPED_DONE = -2, TYPED_CLOSE = -3 };  // or a character

void keyboard_open(const wchar_t *text);  // a new field with this in it
int keyboard_press(int what);
// Shows it for a window of this size; right: at the right side, as the menu is on the left. NULL: not any more
void keyboard_show(const wchar_t *text, int w, int h, bool right, bool playstation);
