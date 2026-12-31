// dlsym for the game: it looks its Vulkan and OpenGL functions up by name, and those that vk_bc.c and gl_bc.c watch come from there.
#include <dlfcn.h>
#include "common.h"
void *vk_bc_hook(const char *name, void *fn);
void *gl_bc_hook(const char *name, void *fn);

static void *(*real_dlsym)(void *, const char *);
void *phone_dlsym(void *handle, const char *name) {
    if (!real_dlsym) real_dlsym = (void *(*)(void *, const char *))dlvsym(dlopen("libdl.so", RTLD_NOW), "dlsym", "LIBC");
    if (!real_dlsym) { LOGE("the phone's own dlsym was not found"); return NULL; }
    return real_dlsym(handle, name);
}
__attribute__((visibility("default"))) void *dlsym(void *handle, const char *name) {
    void *f = phone_dlsym(handle, name);
    if (f && name && name[0] == 'g' && name[1] == 'l') return gl_bc_hook(name, f);
    return f && name && name[0] == 'v' && name[1] == 'k' ? vk_bc_hook(name, f) : f;
}
