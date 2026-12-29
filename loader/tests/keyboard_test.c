// The keyboard for a controller, without the game: the real window, text field (loader/src/text_input.c), menu and controller code, and a made-up controller.
// keyboard_test PORT: with a server that has /mods there (one page with a search), the search of the menu too.
#include "../src/input.c"
#define on_wake on_wake_text
#include "../src/text_input.c"
options_t g_opt;
extern int g_net_server_port;
bool window_open(int, int, bool);
#define CHECK(e) do { if (!(e)) { printf("failed line %d: %s\n", __LINE__, #e); exit(1); } } while (0)
enum { A = XINPUT_GAMEPAD_A, B = XINPUT_GAMEPAD_B, X = XINPUT_GAMEPAD_X, Y = XINPUT_GAMEPAD_Y, LB = XINPUT_GAMEPAD_LEFT_SHOULDER, RB = XINPUT_GAMEPAD_RIGHT_SHOULDER,
    R3 = XINPUT_GAMEPAD_RIGHT_THUMB, UP = XINPUT_GAMEPAD_DPAD_UP, DOWN = XINPUT_GAMEPAD_DPAD_DOWN, LEFT = XINPUT_GAMEPAD_DPAD_LEFT, RIGHT = XINPUT_GAMEPAD_DPAD_RIGHT };
static pad_state p;
static ULONGLONG t = 1000;
static WORD poll_(WORD b, BYTE rt) {
    XINPUT_GAMEPAD g = { .wButtons = b, .bRightTrigger = rt };
    t += 8;
    if (!pad_keyboard(&p, &g, true, t)) pad_menu(&p, &g, true, t);
    return g.wButtons;
}
static void press(WORD b) { poll_(b, 0); poll_(b, 0); poll_(0, 0); Sleep(15); }
static void field(const char *text) {
    AcquireSRWLockExclusive(&g_lock);
    set_text_locked(text);
    g_active = true; g_session++;
    if (!g_finish) g_finish = malloc(sizeof *g_finish + TEXT_MAX);
    ReleaseSRWLockExclusive(&g_lock);
}
static bool has(const char *text) { for (int i = 0; i < 100 && strcmp(g_text, text); i++) Sleep(5); if (strcmp(g_text, text)) printf("it has \"%s\" and not \"%s\"\n", g_text, text); return !strcmp(g_text, text); }

int main(int argc, char **argv) {
    g_log_level = LOG_WARN;
    g_menu_in_picture = true;
    if (argc > 1) g_net_server_port = atoi(argv[1]);
    CHECK(window_open(1280, 720, false));
    Sleep(500);
    CHECK(poll_(A, 0) == A);  // the press that opens the field
    field("Yoren");
    CHECK(poll_(A, 0) == 0 && poll_(A, 0) == 0 && poll_(0, 0) == 0 && has("Yoren"));
    press(A); CHECK(has("Yorenq"));                              // it begins on Q, and small after a text
    press(RIGHT); press(LB); press(A); press(A); CHECK(has("YorenqWw"));
    press(X); press(Y); press(DOWN); press(A); CHECK(has("YorenqW s"));
    for (int i = 0; i < 200; i++) { poll_(X, 0); if (i % 10 == 0) Sleep(2); }  // held
    poll_(0, 0); CHECK(has(""));
    press(LB); press(LB); press(A); press(A); CHECK(has("SS")); press(RB); press(LEFT); press(A); CHECK(has("SS}"));
    press(RB); press(DOWN); press(DOWN); press(A);               // the wide keys: Shift, off again
    press(RIGHT); press(RIGHT); press(A); CHECK(has("SS} "));    // Space
    press(RIGHT); press(A); CHECK(has("SS}"));                   // Delete
    CHECK(text_input_active());
    press(RIGHT); press(A);                                      // Done
    for (int i = 0; i < 100 && text_input_active(); i++) Sleep(5);
    CHECK(!text_input_active() && poll_(A, 0) == A && poll_(0, 0) == 0);
    field("");
    poll_(0, 200); poll_(0, 200); CHECK(text_input_active()); poll_(0, 0);  // held since before: not yet
    press(A); CHECK(has("Q"));                                   // a new text begins large
    press(A); CHECK(has("Qq"));
    poll_(0, 200); Sleep(50); CHECK(!text_input_active());
    field("x"); press(0); poll_(B, 0); Sleep(50); CHECK(!text_input_active() && poll_(B, 0) == 0 && has("x") && poll_(0, 0) == 0);
    puts("a text field: right");
    if (argc > 1) {
        wchar_t s[40];
        poll_(LB | R3, 0); Sleep(500); poll_(0, 0);
        CHECK(menu_is_open());
        press(RB); press(RB); Sleep(100); press(A); Sleep(100);
        CHECK(menu_typing(s, 40) && !s[0]);
        poll_(0, 0); press(RB); press(RB); press(DOWN); press(A); Sleep(50); CHECK(menu_typing(s, 40) && !wcscmp(s, L"A"));
        press(X); Sleep(50); CHECK(menu_typing(s, 40) && !s[0]);
        press(B); Sleep(50); CHECK(!menu_typing(s, 40) && menu_is_open());
        press(B); Sleep(50); CHECK(!menu_is_open());
        puts("the search of the menu: right");
    }
    puts("keyboard for a controller: ok");
    return 0;
}
