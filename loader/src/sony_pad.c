// See sony_pad.h. Read as a HID device, and given out as if it was one of Xbox: Cross is A, Circle B, Square X, Triangle Y, Create BACK, Options START.
// Nothing is ever sent to it, so it does not rumble. input.c asks only while XInput has no controller: Steam, DS4Windows and Playden make one of it there.
#include "sony_pad.h"
#include "common.h"

static HANDLE g_dev = INVALID_HANDLE_VALUE;
static OVERLAPPED g_over;
static BYTE g_report[1024];
static bool g_dualsense, g_waiting;
static XINPUT_GAMEPAD g_now;
static ULONGLONG g_look;

static SHORT axis(BYTE v, bool up) { int n = (v - 128) * 257; return (SHORT)(up ? max(-32767, min(32767, -n)) : max(-32767, min(32767, n))); }

bool sony_pad_report(const BYTE *r, DWORD n, bool dualsense, XINPUT_GAMEPAD *g) {
    const BYTE *s, *b;  // the four sticks and then, for a full report of a DualSense, the triggers; the buttons
    BYTE l2, r2;
    if (n < 10) return false;
    if (dualsense && ((r[0] == 0x01 && n == 64) || (r[0] == 0x31 && n >= 13))) {
        s = r + (r[0] == 0x01 ? 1 : 2);
        b = s + 7; l2 = s[4]; r2 = s[5];
    } else if (r[0] == 0x01 || (r[0] == 0x11 && n >= 12 && !dualsense)) {  // DualShock 4, and what both send by Bluetooth before anybody asks for more
        s = r + (r[0] == 0x01 ? 1 : 3);
        b = s + 4; l2 = s[7]; r2 = s[8];
    } else return false;
    static const WORD hat[9] = { XINPUT_GAMEPAD_DPAD_UP, XINPUT_GAMEPAD_DPAD_UP | XINPUT_GAMEPAD_DPAD_RIGHT, XINPUT_GAMEPAD_DPAD_RIGHT, XINPUT_GAMEPAD_DPAD_RIGHT | XINPUT_GAMEPAD_DPAD_DOWN,
        XINPUT_GAMEPAD_DPAD_DOWN, XINPUT_GAMEPAD_DPAD_DOWN | XINPUT_GAMEPAD_DPAD_LEFT, XINPUT_GAMEPAD_DPAD_LEFT, XINPUT_GAMEPAD_DPAD_LEFT | XINPUT_GAMEPAD_DPAD_UP, 0 };
    WORD w = hat[min(b[0] & 15, 8)];
    static const struct { BYTE at, bit; WORD is; } map[] = {
        { 0, 0x20, XINPUT_GAMEPAD_A }, { 0, 0x40, XINPUT_GAMEPAD_B }, { 0, 0x10, XINPUT_GAMEPAD_X }, { 0, 0x80, XINPUT_GAMEPAD_Y },
        { 1, 0x01, XINPUT_GAMEPAD_LEFT_SHOULDER }, { 1, 0x02, XINPUT_GAMEPAD_RIGHT_SHOULDER }, { 1, 0x10, XINPUT_GAMEPAD_BACK }, { 1, 0x20, XINPUT_GAMEPAD_START },
        { 1, 0x40, XINPUT_GAMEPAD_LEFT_THUMB }, { 1, 0x80, XINPUT_GAMEPAD_RIGHT_THUMB } };
    for (size_t i = 0; i < _countof(map); i++) if (b[map[i].at] & map[i].bit) w |= map[i].is;
    *g = (XINPUT_GAMEPAD){ w, l2, r2, axis(s[0], false), axis(s[1], true), axis(s[2], false), axis(s[3], true) };
    return true;
}

static bool open_one(void) {
    static RAWINPUTDEVICELIST list[64];
    UINT n = 64;
    if ((n = GetRawInputDeviceList(list, &n, sizeof *list)) == (UINT)-1) return false;
    for (UINT i = 0; i < n; i++) {
        RID_DEVICE_INFO d = { sizeof d };
        UINT size = sizeof d, chars = 512;
        wchar_t path[512];
        if (list[i].dwType != RIM_TYPEHID || GetRawInputDeviceInfoW(list[i].hDevice, RIDI_DEVICEINFO, &d, &size) == (UINT)-1) continue;
        DWORD id = d.hid.dwProductId;
        bool dualsense = id == 0x0CE6 || id == 0x0DF2;  // and that with paddles
        if (d.hid.dwVendorId != 0x054C || d.hid.usUsagePage != 1 || d.hid.usUsage != 5 || !(dualsense || id == 0x05C4 || id == 0x09CC || id == 0x0BA0)) continue;
        if (GetRawInputDeviceInfoW(list[i].hDevice, RIDI_DEVICENAME, path, &chars) == (UINT)-1) continue;
        g_dev = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_EXISTING, FILE_FLAG_OVERLAPPED, NULL);
        if (g_dev == INVALID_HANDLE_VALUE) continue;
        g_dualsense = dualsense;
        g_now = (XINPUT_GAMEPAD){ 0 };
        LOGI("input: a PlayStation controller (%04lX) without XInput", id);
        return true;
    }
    return false;
}
void sony_pad_close(void) {
    if (g_dev == INVALID_HANDLE_VALUE) return;
    DWORD n;
    if (g_waiting) { CancelIoEx(g_dev, &g_over); GetOverlappedResult(g_dev, &g_over, &n, TRUE); }
    CloseHandle(g_dev);
    g_dev = INVALID_HANDLE_VALUE;
    g_waiting = false;
}
bool sony_pad_read(XINPUT_GAMEPAD *g) {
    if (g_dev == INVALID_HANDLE_VALUE) {
        ULONGLONG now = GetTickCount64();
        if (now < g_look) return false;
        g_look = now + 2000;
        if (!g_over.hEvent) g_over.hEvent = CreateEventW(NULL, TRUE, FALSE, NULL);
        if (!open_one()) return false;
    }
    for (int i = 0; i < 64; i++) {  // all that have come since the last time; the last one counts
        DWORD n = 0;
        BOOL done = g_waiting ? GetOverlappedResult(g_dev, &g_over, &n, FALSE) : ReadFile(g_dev, g_report, sizeof g_report, NULL, &g_over) && GetOverlappedResult(g_dev, &g_over, &n, FALSE);
        if (!done) {
            DWORD e = GetLastError();
            if (e == ERROR_IO_PENDING || e == ERROR_IO_INCOMPLETE) { g_waiting = true; break; }
            g_waiting = false;
            sony_pad_close();
            return false;
        }
        g_waiting = false;
        sony_pad_report(g_report, n, g_dualsense, &g_now);
    }
    *g = g_now;
    return true;
}
