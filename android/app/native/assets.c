// The files that the game opens in its APK (Engine.mpk, Resources.mpk and what belongs to them). The app has unpacked them from the player's
// own base.apk into lib_dir/../assets, so these take the place of libandroid's for libGame.so. The big ones stay where they are, if they lie
// uncompressed in the app: assets/where.txt has a line for each, "name<TAB>start<TAB>size<TAB>file" (Files.java).
#include "common.h"
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#define PUBLIC __attribute__((visibility("default")))
typedef struct { int fd; int64_t start, size, at; } asset;

static int elsewhere(const char *name, int64_t *start, int64_t *size) {
    char p[1200], l[1400];
    snprintf(p, sizeof p, "%s/assets/where.txt", g_opt.state);
    FILE *f = fopen(p, "re");
    int fd = -1;
    while (f && fd < 0 && fgets(l, sizeof l, f)) {
        char *t = strchr(l, '\t'), *path;
        if (!t || (size_t)(t - l) != strlen(name) || strncmp(l, name, (size_t)(t - l))) continue;
        *start = strtoll(t + 1, &path, 10);
        *size = strtoll(path, &path, 10);
        if (*path++ != '\t') continue;
        path[strcspn(path, "\n")] = 0;
        fd = open(path, O_RDONLY | O_CLOEXEC);
        if (fd < 0) LOGE("asset: %s: %s", path, strerror(errno));
    }
    if (f) fclose(f);
    return fd;
}

PUBLIC void *AAssetManager_fromJava(void *env, void *mgr) { return (void *)1; }
PUBLIC void *AAssetManager_open(void *mgr, const char *name, int mode) {
    char p[1200];
    snprintf(p, sizeof p, "%s/assets/%s", g_opt.state, name);
    int fd = open(p, O_RDONLY | O_CLOEXEC);
    struct stat s;
    int64_t start = 0, size = 0;
    if (fd >= 0 && !fstat(fd, &s)) size = s.st_size;
    else if ((fd = elsewhere(name, &start, &size)) < 0) { LOGI("asset: %s is not there", name); return NULL; }
    LOGI("asset: %s, %lld bytes%s", name, (long long)size, start ? " in the app" : "");
    asset *a = malloc(sizeof *a);
    *a = (asset){ fd, start, size, 0 };
    return a;
}
PUBLIC void AAsset_close(asset *a) { if (a) { close(a->fd); free(a); } }
PUBLIC int AAsset_openFileDescriptor64(asset *a, off64_t *start, off64_t *len) {
    *start = a->start;
    *len = a->size;
    return dup(a->fd);
}
PUBLIC int AAsset_read(asset *a, void *b, size_t n) {
    if ((int64_t)n > a->size - a->at) n = (size_t)(a->size - a->at);
    ssize_t k = n ? pread(a->fd, b, n, a->start + a->at) : 0;
    if (k > 0) a->at += k;
    return (int)k;
}

// The other things that take what the game got from us (g_act, activity.c) to the phone's own library
void *g_real_assets;
static void *android_sym(const char *name) { return dlsym(dlopen("libandroid.so", RTLD_NOW), name); }
PUBLIC void AConfiguration_fromAssetManager(void *config, void *mgr) {  // the language and the like
    void (*real)(void *, void *) = (void (*)(void *, void *))android_sym("AConfiguration_fromAssetManager");
    if (real && g_real_assets) real(config, g_real_assets);
}
PUBLIC void *ANativeWindow_fromSurface(void *env, void *surface) {  // for films and web pages, which are left out: no surface of ours is a real one
    LOGW("a window for surface %p was asked for", surface);
    return NULL;
}
