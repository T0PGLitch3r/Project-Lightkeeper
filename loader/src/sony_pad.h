// The controllers of a PlayStation on a PC, by USB or Bluetooth. Windows gives them to XInput only through another program. See sony_pad.c.
#pragma once
#include <windows.h>
#include <xinput.h>
#include <stdbool.h>

bool sony_pad_read(XINPUT_GAMEPAD *g);  // false: there is none
void sony_pad_close(void);
bool sony_pad_report(const BYTE *r, DWORD n, bool dualsense, XINPUT_GAMEPAD *g);  // one report of a controller; false: not one with its buttons
