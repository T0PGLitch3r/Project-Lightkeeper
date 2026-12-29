// The mod menu in the picture of the game, on the real driver and without the game: opened as a controller does it, and read from the images of the
// swapchain. menu_vk_test PORT: a server with /mods there. Pictures go to the folder in LIGHTKEEPER_PICTURES.
#define main draw_size_main
#include "draw_size_test.c"
#undef main
#include "../src/keyboard.h"
extern int g_net_server_port;
static VkExtent2D W;
static void look(const char *name) {
    Readback check = {0};
    uint32_t n = 16;
    PFN_vkGetDeviceProcAddr get = (PFN_vkGetDeviceProcAddr)GetProcAddress(GetModuleHandleW(L"vulkan-1.dll"), "vkGetDeviceProcAddr");
    OK(((PFN_vkGetSwapchainImagesKHR)get(dev, "vkGetSwapchainImagesKHR"))(dev, sc, &n, check.real));
    for (int i = 0; i < 40; i++) OK(frame((VkExtent2D){ (uint32_t)(g_draw_w ? g_draw_w : (int)W.width), (uint32_t)(g_draw_h ? g_draw_h : (int)W.height) }, &check, W));
    CHECK(check.copied);
    char path[600];
    const char *dir = getenv("LIGHTKEEPER_PICTURES");
    if (!dir) return;
    snprintf(path, sizeof path, "%s/%s.ppm", dir, name);
    FILE *f = fopen(path, "wb");
    fprintf(f, "P6 %u %u 255\n", W.width, W.height);
    for (uint32_t i = 0; i < W.width * W.height; i++) fwrite(down_px + i * 4, 1, 3, f);
    fclose(f);
}
static void press(int what) { menu_pad(what, true); Sleep(400); }
static bool covered(int x, int y) { uint8_t *p = down_px + (y * (int)W.width + x) * 4; return !(p[0] == 40 && p[1] == 90 && p[2] == 60); }

int main(int argc, char **argv) {
    g_log_level = LOG_WARN;
    g_menu_in_picture = true;
    if (argc > 1) g_net_server_port = atoi(argv[1]);
    if (argc > 2) CHECK(window_draw_size(argv[2]));
    CHECK(window_open(argc > 2 ? 0 : 1280, argc > 2 ? 0 : 720, false));
    int w, h;
    window_client_size(&w, &h);
    W = (VkExtent2D){ (uint32_t)w, (uint32_t)h };
    start();
    VkExtent2D e = swapchain();
    for (uint32_t i = 0; i < e.width * e.height; i++) ((uint32_t *)up_px)[i] = 0xFF3C5A28;
    Sleep(1000);
    look("closed");
    CHECK(!covered(60, 60) && !covered(w - 5, 5));
    press(PAD_MENU);
    CHECK(menu_is_open());
    look("open");
    CHECK(covered(60, 60) && covered(30, 200) && !covered(w - 5, 5) && !covered(10, h / 2));
    for (int i = 0; i < 2; i++) press(PAD_DOWN);
    press(PAD_USE);
    look("used");
    press(PAD_NEXT_PAGE); press(PAD_DOWN); press(PAD_RIGHT);
    look("next");
    keyboard_open(L"");
    keyboard_press(KEYS_PRESS);
    keyboard_show(L"Jiang", w, h, true, true);
    look("keyboard over the menu");
    CHECK(covered(60, 60) && covered(w - 40, h - 40));
    press(PAD_BACK);
    CHECK(!menu_is_open());
    look("closed again");
    CHECK(!covered(60, 60) && !covered(30, 200));
    keyboard_press(KEYS_DOWN);
    keyboard_show(L"Yoren", w, h, false, true);
    look("keyboard");
    CHECK(covered(w / 2, h - 40) && !covered(20, h - 200));
    keyboard_press(KEYS_SIGNS);
    keyboard_show(L"Yoren", w, h, false, false);
    look("signs");
    keyboard_show(NULL, 0, 0, false, false);
    look("no keyboard");
    CHECK(!covered(w / 2, h - 100));
    printf("%d complaints of the validation layer\nmenu in the picture: ok\n", complaints);
    OK(VK(vkDeviceWaitIdle)(dev));
    VK(vkDestroySwapchainKHR)(dev, sc, NULL);
    return complaints != 0;
}
