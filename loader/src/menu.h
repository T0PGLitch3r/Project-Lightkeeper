// The mod menu over the game's window. What is in it comes from the local server (server/mods.py); this only draws it. See menu.c.
#pragma once
#include "common.h"
#include <windows.h>

void menu_start(HWND game);  // from the window's thread
bool menu_message(HWND game, UINT msg, WPARAM wp, LPARAM lp, LRESULT *res);  // true: not for the game
bool menu_is_open(void);
void menu_follow(void);      // the game's window has moved
// Of a controller (input.c, on another thread). PAD_MENU opens and closes it; the others count only while it is open
enum { PAD_MENU, PAD_UP, PAD_DOWN, PAD_LEFT, PAD_RIGHT, PAD_USE, PAD_BACK, PAD_LAST_PAGE, PAD_NEXT_PAGE, PAD_PAGE_UP, PAD_PAGE_DOWN, PAD_ERASE, PAD_TYPED };
void menu_pad(int what, bool playstation);
bool menu_flying(void);  // one of the two switches for flying is on
void menu_tell(const char *id, const char *value);  // a change that is not in the menu
bool menu_typing(wchar_t *text, int n);  // in the search, with a controller: what is in it. PAD_TYPED ends that
extern bool g_menu_in_picture;  // --menu-in-picture: drawn into the picture of the game (menu_vk.c) and not as a window over it
void menu_game_input(bool on);  // window.c: gives the keys and the mouse back to the game, or takes them
