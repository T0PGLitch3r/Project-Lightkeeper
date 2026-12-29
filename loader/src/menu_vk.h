// The mod menu inside the picture of the game, for where only one window is seen: a console (docs/setup_ps5.md). See menu_vk.c.
#pragma once
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan.h>
#include <stdbool.h>

// menu.c: what is seen at x, y, as rows of B, G, R, A. NULL: nothing. Three of them, the last on top: the menu, the line with the position and the keyboard
void menu_picture(int which, int x, int y, int w, int h, const void *bits);

void menu_vk_device(VkPhysicalDevice pd, VkDevice dev, VkInstance inst, PFN_vkGetInstanceProcAddr gipa, PFN_vkGetDeviceProcAddr gdpa);
void menu_vk_wants(VkSwapchainCreateInfoKHR *ci);  // before the swapchain is made
void menu_vk_swapchain(const VkSwapchainCreateInfoKHR *ci, VkSwapchainKHR sc);
void menu_vk_swapchain_gone(VkSwapchainKHR sc);
bool menu_vk_seen(void);
// The last thing before a present. True: do `mine` in the place of `pi`
bool menu_vk_present(VkQueue q, uint32_t family, const VkPresentInfoKHR *pi, VkPresentInfoKHR *mine);
