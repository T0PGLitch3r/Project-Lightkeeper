// PC textures with OpenGL ES, for phones on which the game does not use Vulkan: the counterpart of vk_bc.c.
//
// The game asks the list of extensions which of them the GPU reads. One that is not named there gets the number 0, and the textures are nowhere
// to be seen. So the list names them all (h_GetString), as vk_bc.c does it for Vulkan.
//
// What the GPU cannot read is made into something else, in the same way as with Vulkan and by the same code:
//     BC1, BC2, BC3, BC7 -> ASTC 4x4, as small as before (RGBA8 on a GPU without ASTC)   BC4 -> R8   BC5 -> RG8   BC6H -> R11G11B10 or RGBA16 float
#include <dlfcn.h>
#include <pthread.h>
#include "common.h"

size_t bc_size(int bc, uint32_t w, uint32_t h, uint32_t slices);
bool bc_convert(int bc, uint32_t w, uint32_t h, uint32_t slices, const uint8_t *from, uint8_t *to);
void bc_to_rgba8(int bc, uint32_t w, uint32_t h, uint32_t slices, const uint8_t *from, uint8_t *to);
void *phone_dlsym(void *handle, const char *name);  // hooks.c: without our own functions in the answer
extern atomic_uint g_frames;

enum { NUM_EXTENSIONS = 0x821D, EXTENSIONS = 0x1F03, RENDERER = 0x1F01, VERSION = 0x1F02, UNPACK_BUFFER = 0x88EC, UNPACK_BUFFER_BINDING = 0x88EF, MAP_READ = 1,
       ASTC = 0x93B0, ASTC_SRGB = 0x93D0, BC7 = 0x8E8C };
#define FUNCS(X) \
    X(void, TexStorage2D, uint32_t, int, uint32_t, int, int) X(void, TexStorage3D, uint32_t, int, uint32_t, int, int, int) \
    X(void, CompressedTexImage2D, uint32_t, int, uint32_t, int, int, int, int, const void *) \
    X(void, CompressedTexImage3D, uint32_t, int, uint32_t, int, int, int, int, int, const void *) \
    X(void, CompressedTexSubImage2D, uint32_t, int, int, int, int, int, uint32_t, int, const void *) \
    X(void, CompressedTexSubImage3D, uint32_t, int, int, int, int, int, int, int, uint32_t, int, const void *) \
    X(void, TexImage2D, uint32_t, int, int, int, int, int, uint32_t, uint32_t, const void *) \
    X(void, TexImage3D, uint32_t, int, int, int, int, int, int, uint32_t, uint32_t, const void *) \
    X(void, TexSubImage2D, uint32_t, int, int, int, int, int, uint32_t, uint32_t, const void *) \
    X(void, TexSubImage3D, uint32_t, int, int, int, int, int, int, int, uint32_t, uint32_t, const void *) \
    X(void, PixelStorei, uint32_t, int) X(void, GetIntegerv, uint32_t, int *) X(const char *, GetStringi, uint32_t, uint32_t) X(const char *, GetString, uint32_t) \
    X(void, BindBuffer, uint32_t, uint32_t) X(void *, MapBufferRange, uint32_t, intptr_t, intptr_t, uint32_t) X(uint8_t, UnmapBuffer, uint32_t) X(uint32_t, GetError, void)
#define DECL(r, n, ...) r (*n)(__VA_ARGS__);
static struct { FUNCS(DECL) } real;
static void *(*g_real_proc)(const char *);
static void *g_lib;

static void *own_or(const char *name) {
    if (!g_lib) g_lib = dlopen("libGLESv3.so", RTLD_NOW);
    if (!g_lib) g_lib = dlopen("libGLESv2.so", RTLD_NOW);
    void *f = g_lib ? phone_dlsym(g_lib, name) : NULL;
    return f ? f : g_real_proc ? g_real_proc(name) : NULL;
}
static bool ready(void) {
    static atomic_int state;  // 1: all functions are there, 2: some are not
    int s = atomic_load(&state);
    if (!s) {
        bool all = true;
#define LOAD(r, n, ...) if (!real.n) *(void **)&real.n = own_or("gl" #n); if (!real.n) { LOGW("OpenGL: gl" #n " is missing"); all = false; }
        FUNCS(LOAD)
        atomic_store(&state, s = all ? 1 : 2);
    }
    return s == 1;
}

// ---- what the GPU reads itself ----
static bool g_s3tc, g_s3tc_srgb, g_rgtc, g_bptc, g_astc;
static void look(void) {  // with a context: at the first texture
    static atomic_bool done;
    if (atomic_load(&done)) return;
    int n = 0;
    real.GetIntegerv(NUM_EXTENSIONS, &n);
    for (int i = 0; i < n; i++) {
        const char *e = real.GetStringi(EXTENSIONS, (uint32_t)i);
        if (!e) continue;
        if (strstr(e, "texture_compression_s3tc_srgb")) g_s3tc_srgb = true;
        else if (strstr(e, "texture_compression_s3tc")) g_s3tc = true;
        if (strstr(e, "texture_compression_rgtc")) g_rgtc = true;
        if (strstr(e, "texture_compression_bptc")) g_bptc = true;
        if (strstr(e, "texture_compression_astc_ldr") || strstr(e, "texture_compression_astc")) g_astc = true;
    }
    if (!n) return;  // no context yet
    const char *all = getenv("LIGHTKEEPER_CONVERT");  // for tests: 1 converts everything, 2 as if there was no ASTC
    if (all) g_s3tc = g_s3tc_srgb = g_rgtc = g_bptc = false;
    if (all && *all == '2') g_astc = false;
    const char *r = real.GetString(RENDERER), *v = real.GetString(VERSION);
    LOGI("OpenGL: %s, %s", r ? r : "?", v ? v : "?");
    LOGI("OpenGL: PC textures that the GPU reads itself: BC1-3 %s, their sRGB kind %s, BC4-5 %s, BC6-7 %s; the others become %s", g_s3tc ? "yes" : "no",
         g_s3tc_srgb ? "yes" : "no", g_rgtc ? "yes" : "no", g_bptc ? "yes" : "no", g_astc ? "ASTC" : "RGBA8, which takes four times the memory");
    atomic_store(&done, true);
}

typedef struct {
    int bc;               // 0: not ours, `to` goes to the driver; 8: signed BC6H
    uint32_t to;          // the format for the driver
    uint32_t format, type;  // for one that is not compressed. format 0: it is
} kind;
static kind kind_of(uint32_t f) {
    bool srgb = f >= 0x8C4C && f <= 0x8C4F;
    if (!f) f = BC7;  // not named in the list, whatever the reason: nearly all of the game's textures are BC7
    if (f == BC7 || f == BC7 + 1) {
        if (g_bptc) return (kind){ 0, f, 0, 0 };
        if (g_astc) return (kind){ 7, f == BC7 ? ASTC : ASTC_SRGB, 0, 0 };
        return (kind){ 7, f == BC7 ? 0x8058 : 0x8C43, 0x1908, 0x1401 };
    }
    int bc = f == 0x83F0 || f == 0x83F1 || f == 0x8C4C || f == 0x8C4D ? 1 : f == 0x83F2 || f == 0x8C4E ? 2 : f == 0x83F3 || f == 0x8C4F ? 3 : 0;
    if (bc && !(srgb ? g_s3tc_srgb : g_s3tc)) {
        if (g_astc) return (kind){ bc, srgb ? ASTC_SRGB : ASTC, 0, 0 };
        return (kind){ bc, srgb ? 0x8C43 : 0x8058, 0x1908, 0x1401 };
    }
    // The game has the numbers of the signed kinds where those of sRGB would be, which do not exist: the data is the same
    if ((f == 0x8DBB || f == 0x8DBC) && !g_rgtc) return (kind){ 4, 0x8229, 0x1903, 0x1401 };
    if ((f == 0x8DBD || f == 0x8DBE) && !g_rgtc) return (kind){ 5, 0x822B, 0x8227, 0x1401 };
    if (f == 0x8E8F && !g_bptc) return (kind){ 6, 0x8C3A, 0x1907, 0x8C3B };
    if (f == 0x8E8E && !g_bptc) return (kind){ 8, 0x881A, 0x1908, 0x140B };
    return (kind){ 0, f, 0, 0 };
}
static size_t bytes_in(int bc, int w, int h, int d) { return (size_t)((w + 3) / 4) * (size_t)((h + 3) / 4) * (size_t)d * (bc == 1 || bc == 4 ? 8 : 16); }

// ---- one upload ----
static const uint32_t STORE[] = { 0x0CF5, 0x0CF2, 0x0CF3, 0x0CF4, 0x806E, 0x806D };  // alignment, row length, rows, pixels, image height, images to skip
typedef struct { kind k; const void *data; void *made; size_t size; int buffer, store[6]; } upload;

// What to give to the driver instead. False: it cannot be done, or needs no change, and u->k.to is the format
static bool begin(upload *u, uint32_t f, int w, int h, int d, int size, const void *data) {
    *u = (upload){ .data = data, .size = (size_t)size };
    if (!ready()) { u->k.to = f; return false; }
    look();
    u->k = kind_of(f);
    if (!u->k.bc && f) return false;
    if (w <= 0 || h <= 0 || d <= 0) { if (!u->k.bc) return false; u->size = 0; return true; }
    if (size < 0 || (size_t)size < bytes_in(u->k.bc ? u->k.bc : 7, w, h, d)) {
        static atomic_int n;
        if (atomic_fetch_add(&n, 1) < 10) LOGW("OpenGL: format %#x, %dx%dx%d with %d bytes is not what it seems", f, w, h, d, size);
        u->k = (kind){ 0, f, 0, 0 };
        return false;
    }
    if (!u->k.bc) return false;
    const bool plain = !u->k.format, rgba = !plain && (u->k.bc <= 3 || u->k.bc == 7);
    u->size = rgba ? (size_t)w * (size_t)h * (size_t)d * 4 : bc_size(u->k.bc, (uint32_t)w, (uint32_t)h, (uint32_t)d);
    real.GetIntegerv(UNPACK_BUFFER_BINDING, &u->buffer);
    const uint8_t *from = data;
    if (u->buffer) from = real.MapBufferRange(UNPACK_BUFFER, (intptr_t)data, size, MAP_READ);
    if (from) {
        u->made = malloc(u->size);
        if (u->made && rgba) bc_to_rgba8(u->k.bc, (uint32_t)w, (uint32_t)h, (uint32_t)d, from, u->made);
        else if (u->made && !bc_convert(u->k.bc, (uint32_t)w, (uint32_t)h, (uint32_t)d, from, u->made)) { free(u->made); u->made = NULL; }
    }
    static atomic_int bad, good;
    static _Atomic uint64_t texels;
    if (u->buffer && from) real.UnmapBuffer(UNPACK_BUFFER);
    else if (u->buffer) real.GetError();  // ours, not the game's
    if (!u->made && (data || u->buffer) && atomic_fetch_add(&bad, 1) < 10) LOGE("OpenGL: a %dx%dx%d texture could not be converted (%s)", w, h, d, from ? "memory" : "its buffer cannot be read");
    if (u->made) {
        uint64_t t = atomic_fetch_add(&texels, (uint64_t)w * (uint64_t)h * (uint64_t)d) + (uint64_t)w * (uint64_t)h * (uint64_t)d;
        int n = atomic_fetch_add(&good, 1) + 1;
        if (!(n & (n - 1))) LOGI("OpenGL: %d texture uploads converted, %.1f million texels (the last: format %#x, %dx%dx%d)", n, (double)t / 1e6, f, w, h, d);
    }
    u->data = u->made;  // NULL: the texture is there, without a picture
    if (u->buffer) real.BindBuffer(UNPACK_BUFFER, 0);
    if (!plain) for (int i = 0; i < 6; i++) { real.GetIntegerv(STORE[i], &u->store[i]); real.PixelStorei(STORE[i], i == 0); }
    return true;
}
static void end(upload *u) {
    if (u->k.format) for (int i = 0; i < 6; i++) real.PixelStorei(STORE[i], u->store[i] || i ? u->store[i] : 4);
    if (u->buffer) real.BindBuffer(UNPACK_BUFFER, (uint32_t)u->buffer);
    free(u->made);
}

// ---- the functions that the game gets ----
static uint32_t storage(uint32_t f) {
    if (!ready()) return f;
    look();
    return kind_of(f).to;
}
static void h_TexStorage2D(uint32_t t, int levels, uint32_t f, int w, int h) { real.TexStorage2D(t, levels, storage(f), w, h); }
static void h_TexStorage3D(uint32_t t, int levels, uint32_t f, int w, int h, int d) { real.TexStorage3D(t, levels, storage(f), w, h, d); }
static void h_CompressedTexImage2D(uint32_t t, int level, uint32_t f, int w, int h, int border, int size, const void *data) {
    upload u;
    bool ours = begin(&u, f, w, h, 1, size, data);
    if (!ours || !u.k.format) real.CompressedTexImage2D(t, level, u.k.to, w, h, border, (int)u.size, u.data);
    else real.TexImage2D(t, level, (int)u.k.to, w, h, border, u.k.format, u.k.type, u.data);
    if (ours) end(&u);
}
static void h_CompressedTexImage3D(uint32_t t, int level, uint32_t f, int w, int h, int d, int border, int size, const void *data) {
    upload u;
    bool ours = begin(&u, f, w, h, d, size, data);
    if (!ours || !u.k.format) real.CompressedTexImage3D(t, level, u.k.to, w, h, d, border, (int)u.size, u.data);
    else real.TexImage3D(t, level, (int)u.k.to, w, h, d, border, u.k.format, u.k.type, u.data);
    if (ours) end(&u);
}
static void h_CompressedTexSubImage2D(uint32_t t, int level, int x, int y, int w, int h, uint32_t f, int size, const void *data) {
    upload u;
    bool ours = begin(&u, f, w, h, 1, size, data);
    if (!ours) real.CompressedTexSubImage2D(t, level, x, y, w, h, u.k.to, size, data);
    else if (u.made && !u.k.format) real.CompressedTexSubImage2D(t, level, x, y, w, h, u.k.to, (int)u.size, u.data);
    else if (u.made) real.TexSubImage2D(t, level, x, y, w, h, u.k.format, u.k.type, u.data);
    if (ours) end(&u);
}
static void h_CompressedTexSubImage3D(uint32_t t, int level, int x, int y, int z, int w, int h, int d, uint32_t f, int size, const void *data) {
    upload u;
    bool ours = begin(&u, f, w, h, d, size, data);
    if (!ours) real.CompressedTexSubImage3D(t, level, x, y, z, w, h, d, u.k.to, size, data);
    else if (u.made && !u.k.format) real.CompressedTexSubImage3D(t, level, x, y, z, w, h, d, u.k.to, (int)u.size, u.data);
    else if (u.made) real.TexSubImage3D(t, level, x, y, z, w, h, d, u.k.format, u.k.type, u.data);
    if (ours) end(&u);
}

// The game notes for which kind of graphics its files are ("vlk" in a copy from an emulator). If that is another one than now, it takes itself for
// out of date and wants to load everything again, which nobody can give it. The shader list that it then misses comes from server/phone.py
void shader_driver(const char *now) {
    char p[600], was[8] = "";
    snprintf(p, sizeof p, "%s/LocalData/Patch/shaderDriver", g_opt.files);
    FILE *f = fopen(p, "rb");
    if (!f) return;  // it writes one itself
    size_t n = fread(was, 1, sizeof was - 1, f);
    fclose(f);
    if ((strncmp(was, "vlk", 3) && strncmp(was, "es", 2)) || n > 3 || !strcmp(was, now) || !(f = fopen(p, "wb"))) return;
    fputs(now, f);
    fclose(f);
    LOGI("the game's files were for the graphics \"%s\", now for \"%s\"", was, now);
}

// The game loads no PC textures at all if the list of extensions does not name them. With us in between the GPU has them all
static const char *h_GetString(uint32_t name) {
    const char *had = real.GetString(name);
    if (name != EXTENSIONS || !had || !*had) return had;
    static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
    static char *all;
    pthread_mutex_lock(&lock);
    if (!all && asprintf(&all, "%s GL_EXT_texture_compression_s3tc GL_EXT_texture_compression_s3tc_srgb GL_EXT_texture_compression_rgtc GL_EXT_texture_compression_bptc", had) < 0) all = NULL;
    pthread_mutex_unlock(&lock);
    static atomic_bool told;
    if (!atomic_exchange(&told, true)) { LOGI("OpenGL: the game is told that the GPU has PC textures"); shader_driver("es3"); }
    return all ? all : had;
}

void *gl_bc_hook(const char *name, void *fn) {
#define OURS(n) if (!strcmp(name, "gl" #n)) { if (!real.n) *(void **)&real.n = fn; return (void *)h_##n; }
    OURS(GetString) OURS(TexStorage2D) OURS(TexStorage3D) OURS(CompressedTexImage2D) OURS(CompressedTexImage3D) OURS(CompressedTexSubImage2D) OURS(CompressedTexSubImage3D)
    return fn;
}

// ---- libEGL: the game is linked with it, and finds ours first ----
static void *egl(const char *name) {
    static void *lib;
    if (!lib) lib = dlopen("libEGL.so", RTLD_NOW);
    return lib ? phone_dlsym(lib, name) : NULL;
}
#define EXPORT __attribute__((visibility("default")))
EXPORT void *eglGetProcAddress(const char *name) {
    if (!g_real_proc) *(void **)&g_real_proc = egl("eglGetProcAddress");
    void *f = g_real_proc ? g_real_proc(name) : NULL;
    return f && name ? gl_bc_hook(name, f) : f;
}
EXPORT unsigned eglSwapBuffers(void *display, void *surface) {  // pictures shown, for the line at the bottom of the screen
    static unsigned (*f)(void *, void *);
    if (!f) *(void **)&f = egl("eglSwapBuffers");
    g_frames++;
    return f ? f(display, surface) : 0;
}
