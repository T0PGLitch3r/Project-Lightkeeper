// LB+R3 / L1+R3 and what a controller does in the mod menu, without the game: the real window and menu, and made-up controllers. The reports of those of
// PlayStation too. It needs no server: the menu is open or closed, and has rows if one answers.
#include <windows.h>
static volatile LONG g_flying_test;
#define menu_flying menu_flying_really
#include "../src/menu.h"
#undef menu_flying
static bool menu_flying(void) { return g_flying_test; }
#include "../src/input.c"
#include "../src/menu_vk.h"
options_t g_opt;
bool window_open(int, int, bool);
#define CHECK(e) do { if (!(e)) { printf("failed line %d: %s\n", __LINE__, #e); exit(1); } } while (0)
enum { A = XINPUT_GAMEPAD_A, LB = XINPUT_GAMEPAD_LEFT_SHOULDER, RB = XINPUT_GAMEPAD_RIGHT_SHOULDER, R3 = XINPUT_GAMEPAD_RIGHT_THUMB, B = XINPUT_GAMEPAD_B };
static pad_state p;
static ULONGLONG t = 1000;
static XINPUT_GAMEPAD now_(WORD b, BYTE rt) {
    XINPUT_GAMEPAD g = { .wButtons = b, .bRightTrigger = rt, .sThumbLX = 5000 };
    pad_menu(&p, &g, false, t += 8);
    return g;
}
static bool opens(bool to) { for (int i = 0; i < 200 && menu_is_open() != to; i++) Sleep(5); Sleep(20); return menu_is_open() == to; }

static void reports(void) {
    XINPUT_GAMEPAD g;
    BYTE r[78] = { 0x01, 128, 0, 255, 128, 200, 7, 0, 0x08 | 0x20, 0x01 | 0x80 };  // USB: left stick up, right one right, L2, R2, Cross, L1 and R3
    CHECK(sony_pad_report(r, 64, true, &g) && g.wButtons == (A | LB | R3) && g.bLeftTrigger == 200 && g.bRightTrigger == 7);
    CHECK(g.sThumbLX == 0 && g.sThumbLY == 32767 && g.sThumbRX > 32000 && g.sThumbRY == 0);
    BYTE full[78] = { 0x31, 0, 128, 128, 128, 128, 1, 2, 0, 0x02 | 0x40, 0x02 };  // Bluetooth: right on the D-pad, Circle, R1
    CHECK(sony_pad_report(full, 78, true, &g) && g.wButtons == (XINPUT_GAMEPAD_DPAD_RIGHT | B | RB) && g.bLeftTrigger == 1 && g.bRightTrigger == 2);
    BYTE small[78] = { 0x01, 128, 255, 128, 128, 0x07 | 0x80, 0x01 | 0x80, 0, 9, 10 };  // Bluetooth before anybody asks for more, and DualShock 4
    for (int k = 0; k < 2; k++)
        CHECK(sony_pad_report(small, k ? 64 : 78, !k, &g) && g.wButtons == (XINPUT_GAMEPAD_DPAD_UP | XINPUT_GAMEPAD_DPAD_LEFT | XINPUT_GAMEPAD_Y | LB | R3) && g.sThumbLY == -32639 && g.bLeftTrigger == 9 && g.bRightTrigger == 10);
    CHECK(!sony_pad_report(r, 9, true, &g) && !sony_pad_report((BYTE[78]){ 0x05 }, 78, true, &g));
    puts("reports: right");
}

int main(int argc, char **argv) {
    g_log_level = LOG_WARN;
    reports();
    g_menu_in_picture = true;  // no mouse, no other window
    CHECK(window_open(1280, 720, false));
    Sleep(300);
    CHECK(now_(LB, 0).wButtons == LB && now_(0, 0).sThumbLX == 5000 && now_(R3, 0).wButtons == R3 && now_(0, 0).wButtons == 0 && !menu_is_open());  // alone they are the game's
    now_(LB, 0);
    CHECK(now_(LB | R3, 0).wButtons == 0 && now_(LB | R3, 0).wButtons == 0);
    CHECK(opens(true));
    for (int i = 0; i < 50; i++) CHECK(now_(LB | R3, 0).wButtons == 0);  // held: it does not close again
    CHECK(opens(true) && now_(0, 0).sThumbLX == 0 && now_(A, 200).wButtons == 0 && now_(0, 200).bRightTrigger == 0);
    now_(LB, 0); now_(LB | R3, 0);
    CHECK(opens(false));
    CHECK(now_(LB | R3, 200).wButtons == 0 && now_(R3 | A, 200).wButtons == A && now_(0, 200).bRightTrigger == 0 && now_(0, 0).wButtons == 0);  // what was held stays out, what is new does not
    CHECK(now_(LB | R3, 200).bRightTrigger == 0 && opens(true));  // both at once
    now_(0, 0); now_(B, 0);
    CHECK(opens(false) && now_(B, 0).wButtons == 0 && now_(0, 0).wButtons == 0 && now_(B, 0).wButtons == B);
    now_(0, 0);
    InterlockedExchange(&g_flying_test, 1);
    XINPUT_GAMEPAD g = { .wButtons = XINPUT_GAMEPAD_DPAD_UP | A | XINPUT_GAMEPAD_LEFT_THUMB };
    pad_fly(&p, &g);
    CHECK(g.wButtons == A && p.lift == 1 && p.fast);
    g = (XINPUT_GAMEPAD){ .wButtons = XINPUT_GAMEPAD_DPAD_DOWN }; pad_fly(&p, &g);
    CHECK(!g.wButtons && p.lift == -1 && !p.fast);
    InterlockedExchange(&g_flying_test, 0);
    g = (XINPUT_GAMEPAD){ .wButtons = XINPUT_GAMEPAD_DPAD_DOWN }; pad_fly(&p, &g);
    CHECK(g.wButtons == XINPUT_GAMEPAD_DPAD_DOWN && !p.lift);
    puts("controller in the menu: ok");
    return 0;
}
