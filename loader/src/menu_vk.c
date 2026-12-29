// See menu_vk.h. On Windows the menu is a window over that of the game. A console shows the picture of the game only, so there menu.c gives its
// pictures to this file, which copies them into the image of the swapchain right before it is shown. No pipeline and no blending: the menu covers what is
// under it. If anything fails, the game goes on without the menu.
#include "menu_vk.h"
#include "common.h"
#include "menu.h"
#include <stdlib.h>
#include <string.h>

#define FUNCTIONS(X) X(GetSwapchainImagesKHR) X(CreateBuffer) X(DestroyBuffer) X(GetBufferMemoryRequirements) X(BindBufferMemory) X(AllocateMemory) X(FreeMemory) X(MapMemory) \
    X(CreateCommandPool) X(DestroyCommandPool) X(AllocateCommandBuffers) X(BeginCommandBuffer) X(EndCommandBuffer) X(CreateFence) X(DestroyFence) X(WaitForFences) \
    X(ResetFences) X(CreateSemaphore) X(DestroySemaphore) X(QueueSubmit) X(CmdPipelineBarrier) X(CmdCopyBufferToImage)
#define X(n) static PFN_vk##n vk_##n;
FUNCTIONS(X)
#undef X
static VkPhysicalDevice g_pd;
static VkDevice g_dev;
static VkInstance g_inst;
static PFN_vkGetInstanceProcAddr g_gipa;

typedef struct { VkImage image; VkCommandBuffer cb; VkFence done; VkSemaphore drawn; VkBuffer buffer; VkDeviceMemory memory; VkDeviceSize size; uint8_t *at; } slot;  // one for each image
typedef struct { VkSwapchainKHR sc; VkExtent2D size; VkFormat format; uint32_t n; VkCommandPool pool; slot s[16]; } chain;
static chain g_chains[4];  // the game makes the new one before it destroys the old one
static bool g_works;

enum { SEEN = 3 };
static SRWLOCK g_lock = SRWLOCK_INIT;  // menu.c draws on the thread of the window
static struct { int x, y, w, h; uint8_t *bits; size_t room; } g_seen[SEEN];  // w 0: not seen
static volatile LONG g_any;

void menu_picture(int which, int x, int y, int w, int h, const void *bits) {
    AcquireSRWLockExclusive(&g_lock);
    size_t size = bits ? (size_t)w * h * 4 : 0;
    if (size > g_seen[which].room) {
        free(g_seen[which].bits);
        g_seen[which].bits = malloc(size);
        g_seen[which].room = g_seen[which].bits ? size : 0;
    }
    if (size > g_seen[which].room) size = 0;
    if (size) memcpy(g_seen[which].bits, bits, size);
    g_seen[which].x = x; g_seen[which].y = y; g_seen[which].w = size ? w : 0; g_seen[which].h = size ? h : 0;
    g_any = g_seen[0].w || g_seen[1].w || g_seen[2].w;
    ReleaseSRWLockExclusive(&g_lock);
}
bool menu_vk_seen(void) { return g_works && g_any; }

static bool fail(const char *why, VkResult r) {
    if (g_works) LOGE("menu: %s (%d), so it is not seen", why, r);
    return g_works = false;
}

void menu_vk_device(VkPhysicalDevice pd, VkDevice dev, VkInstance inst, PFN_vkGetInstanceProcAddr gipa, PFN_vkGetDeviceProcAddr gdpa) {
    if (!g_menu_in_picture) return;
    g_pd = pd; g_dev = dev; g_inst = inst; g_gipa = gipa;
    g_works = true;
#define X(n) if (!(vk_##n = (PFN_vk##n)gdpa(dev, "vk" #n))) { fail("the driver lacks vk" #n, 0); return; }
    FUNCTIONS(X)
#undef X
}

// How a pixel of the menu is written; 0: not known here
static int order(VkFormat f) {
    switch (f) {
    case VK_FORMAT_B8G8R8A8_UNORM: case VK_FORMAT_B8G8R8A8_SRGB: return 1;
    case VK_FORMAT_R8G8B8A8_UNORM: case VK_FORMAT_R8G8B8A8_SRGB: case VK_FORMAT_A8B8G8R8_UNORM_PACK32: case VK_FORMAT_A8B8G8R8_SRGB_PACK32: return 2;
    case VK_FORMAT_A2B10G10R10_UNORM_PACK32: return 3;
    case VK_FORMAT_A2R10G10B10_UNORM_PACK32: return 4;
    default: return 0;
    }
}
static void convert(int how, uint32_t *to, const uint8_t *from, int n) {
    for (; n--; from += 4) {
        uint32_t b = from[0], g = from[1], r = from[2];
        *to++ = how == 1 ? 0xFF000000u | r << 16 | g << 8 | b : how == 2 ? 0xFF000000u | b << 16 | g << 8 | r :
                how == 3 ? 3u << 30 | (b << 2 | b >> 6) << 20 | (g << 2 | g >> 6) << 10 | (r << 2 | r >> 6) : 3u << 30 | (r << 2 | r >> 6) << 20 | (g << 2 | g >> 6) << 10 | (b << 2 | b >> 6);
    }
}

void menu_vk_wants(VkSwapchainCreateInfoKHR *ci) {
    if (!g_works) return;
    VkSurfaceCapabilitiesKHR caps;
    PFN_vkGetPhysicalDeviceSurfaceCapabilitiesKHR get = (void *)g_gipa(g_inst, "vkGetPhysicalDeviceSurfaceCapabilitiesKHR");
    if (!get || get(g_pd, ci->surface, &caps) || !(caps.supportedUsageFlags & VK_IMAGE_USAGE_TRANSFER_DST_BIT)) { fail("nothing can be copied into the pictures of this screen", 0); return; }
    ci->imageUsage |= VK_IMAGE_USAGE_TRANSFER_DST_BIT;
}
void menu_vk_swapchain(const VkSwapchainCreateInfoKHR *ci, VkSwapchainKHR sc) {
    if (!g_works) return;
    chain *c = NULL;
    for (int i = 0; i < 4 && !c; i++) if (!g_chains[i].sc) c = &g_chains[i];
    if (!order(ci->imageFormat)) { fail("this format of the pictures is not known", (VkResult)ci->imageFormat); return; }
    VkImage images[16];
    uint32_t n = 16;
    if (!c || vk_GetSwapchainImagesKHR(g_dev, sc, &n, images)) { fail("the images of the screen are not to be had", 0); return; }
    *c = (chain){ .sc = sc, .size = ci->imageExtent, .format = ci->imageFormat, .n = n };
    for (uint32_t i = 0; i < n; i++) c->s[i].image = images[i];
}
void menu_vk_swapchain_gone(VkSwapchainKHR sc) {
    for (int k = 0; sc && k < 4; k++) {
        chain *c = &g_chains[k];
        if (c->sc != sc) continue;
        for (uint32_t i = 0; i < c->n; i++) {
            slot *s = &c->s[i];
            if (s->done) vk_WaitForFences(g_dev, 1, &s->done, VK_TRUE, 1000000000);
            vk_DestroyFence(g_dev, s->done, NULL);
            vk_DestroySemaphore(g_dev, s->drawn, NULL);
            vk_DestroyBuffer(g_dev, s->buffer, NULL);
            vk_FreeMemory(g_dev, s->memory, NULL);
        }
        vk_DestroyCommandPool(g_dev, c->pool, NULL);
        *c = (chain){ 0 };
    }
}

static VkResult ready(chain *c, slot *s, uint32_t family) {
    VkResult r = VK_SUCCESS;
    VkCommandPoolCreateInfo pi = { VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO, NULL, VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT, family };
    VkFenceCreateInfo fi = { VK_STRUCTURE_TYPE_FENCE_CREATE_INFO, NULL, VK_FENCE_CREATE_SIGNALED_BIT };
    VkSemaphoreCreateInfo si = { VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO };
    if (!c->pool) r = vk_CreateCommandPool(g_dev, &pi, NULL, &c->pool);
    VkCommandBufferAllocateInfo ai = { VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO, NULL, c->pool, VK_COMMAND_BUFFER_LEVEL_PRIMARY, 1 };
    if (!r && !s->cb) r = vk_AllocateCommandBuffers(g_dev, &ai, &s->cb);
    if (!r && !s->done) r = vk_CreateFence(g_dev, &fi, NULL, &s->done);
    if (!r && !s->drawn) r = vk_CreateSemaphore(g_dev, &si, NULL, &s->drawn);
    return r;
}
static VkResult room(slot *s, VkDeviceSize size) {
    if (size <= s->size) return VK_SUCCESS;
    vk_DestroyBuffer(g_dev, s->buffer, NULL); vk_FreeMemory(g_dev, s->memory, NULL);
    s->buffer = VK_NULL_HANDLE; s->memory = VK_NULL_HANDLE; s->size = 0;
    VkBufferCreateInfo bi = { VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO, .size = size, .usage = VK_BUFFER_USAGE_TRANSFER_SRC_BIT };
    VkResult r = vk_CreateBuffer(g_dev, &bi, NULL, &s->buffer);
    if (r) return r;
    VkMemoryRequirements need;
    VkPhysicalDeviceMemoryProperties mp;
    vk_GetBufferMemoryRequirements(g_dev, s->buffer, &need);
    ((PFN_vkGetPhysicalDeviceMemoryProperties)g_gipa(g_inst, "vkGetPhysicalDeviceMemoryProperties"))(g_pd, &mp);
    const VkMemoryPropertyFlags want = VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
    uint32_t t = 0;
    while (t < mp.memoryTypeCount && !(need.memoryTypeBits >> t & 1 && (mp.memoryTypes[t].propertyFlags & want) == want)) t++;
    if (t == mp.memoryTypeCount) return VK_ERROR_OUT_OF_HOST_MEMORY;
    VkMemoryAllocateInfo ai = { VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, NULL, need.size, t };
    if ((r = vk_AllocateMemory(g_dev, &ai, NULL, &s->memory)) || (r = vk_BindBufferMemory(g_dev, s->buffer, s->memory, 0)) || (r = vk_MapMemory(g_dev, s->memory, 0, VK_WHOLE_SIZE, 0, (void **)&s->at))) return r;
    s->size = size;
    return VK_SUCCESS;
}
static void change(VkCommandBuffer cb, VkImage image, VkImageLayout from, VkImageLayout to, VkAccessFlags before, VkAccessFlags after) {
    VkImageMemoryBarrier b = { VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER, NULL, before, after, from, to, VK_QUEUE_FAMILY_IGNORED, VK_QUEUE_FAMILY_IGNORED, image, { VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1 } };
    vk_CmdPipelineBarrier(cb, VK_PIPELINE_STAGE_TRANSFER_BIT, after ? VK_PIPELINE_STAGE_TRANSFER_BIT : VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, 0, 0, NULL, 0, NULL, 1, &b);
}

bool menu_vk_present(VkQueue q, uint32_t family, const VkPresentInfoKHR *pi, VkPresentInfoKHR *mine) {
    if (!menu_vk_seen() || pi->swapchainCount != 1 || pi->waitSemaphoreCount > 8) return false;
    chain *c = NULL;
    for (int i = 0; i < 4; i++) if (g_chains[i].sc == pi->pSwapchains[0]) c = &g_chains[i];
    if (!c || pi->pImageIndices[0] >= c->n) return false;
    slot *s = &c->s[pi->pImageIndices[0]];
    VkResult r = ready(c, s, family);
    if (!r) r = vk_WaitForFences(g_dev, 1, &s->done, VK_TRUE, 1000000000);  // long done: its image has been shown since
    if (r) return fail("it cannot be drawn", r);
    VkBufferImageCopy part[SEEN];
    uint32_t parts = 0;
    AcquireSRWLockShared(&g_lock);
    VkDeviceSize size = 0;
    for (int k = 0; k < SEEN; k++) size += (VkDeviceSize)g_seen[k].w * g_seen[k].h * 4;
    if (size && !(r = room(s, size))) {
        VkDeviceSize at = 0;
        for (int k = 0; k < SEEN; k++) {
            int x = g_seen[k].x, y = g_seen[k].y, w = g_seen[k].w, h = g_seen[k].h;
            // The window may have another size since: only what is in the picture
            if (!w || x < 0 || y < 0 || x >= (int)c->size.width || y >= (int)c->size.height) continue;
            int cw = min(w, (int)c->size.width - x), ch = min(h, (int)c->size.height - y);
            for (int row = 0; row < ch; row++) convert(order(c->format), (uint32_t *)(s->at + at) + (size_t)row * cw, g_seen[k].bits + (size_t)row * w * 4, cw);
            part[parts++] = (VkBufferImageCopy){ .bufferOffset = at, .imageSubresource = { VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1 }, .imageOffset = { x, y, 0 }, .imageExtent = { (uint32_t)cw, (uint32_t)ch, 1 } };
            at += (VkDeviceSize)cw * ch * 4;
        }
    }
    ReleaseSRWLockShared(&g_lock);
    if (r) return fail("there is no memory for it", r);
    if (!parts) return false;

    VkCommandBufferBeginInfo bi = { VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO, NULL, VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT, NULL };
    if ((r = vk_BeginCommandBuffer(s->cb, &bi))) return fail("it cannot be drawn", r);
    change(s->cb, s->image, VK_IMAGE_LAYOUT_PRESENT_SRC_KHR, VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, 0, VK_ACCESS_TRANSFER_WRITE_BIT);  // the submit waits for the game at this stage
    for (uint32_t k = 0; k < parts; k++) {  // one after the other, as they may lie over each other
        if (k) change(s->cb, s->image, VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, VK_ACCESS_TRANSFER_WRITE_BIT, VK_ACCESS_TRANSFER_WRITE_BIT);
        vk_CmdCopyBufferToImage(s->cb, s->buffer, s->image, VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, 1, &part[k]);
    }
    change(s->cb, s->image, VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, VK_IMAGE_LAYOUT_PRESENT_SRC_KHR, VK_ACCESS_TRANSFER_WRITE_BIT, 0);
    VkPipelineStageFlags at[8];
    for (int k = 0; k < 8; k++) at[k] = VK_PIPELINE_STAGE_TRANSFER_BIT;
    VkSubmitInfo si = { VK_STRUCTURE_TYPE_SUBMIT_INFO, NULL, pi->waitSemaphoreCount, pi->pWaitSemaphores, at, 1, &s->cb, 1, &s->drawn };
    if ((r = vk_EndCommandBuffer(s->cb)) || (r = vk_ResetFences(g_dev, 1, &s->done))) return fail("it cannot be drawn", r);
    if ((r = vk_QueueSubmit(q, 1, &si, s->done))) {  // the semaphores are still the game's; nobody will signal this fence
        vk_DestroyFence(g_dev, s->done, NULL);
        s->done = VK_NULL_HANDLE;
        return fail("it cannot be drawn", r);
    }
    *mine = *pi;
    mine->waitSemaphoreCount = 1;
    mine->pWaitSemaphores = &s->drawn;
    return true;
}
