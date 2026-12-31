// The first start without a PC (app/server/take.py): the server's Python reads the game's own scripts out of the game's memory, as tools/pydump.py does
// on Windows. This process reads its own memory for it and hands it over through a socket in the app's own folder. It only listens when the app has
// put the file `take` there (Files.java), and it never writes to the game.
#include "common.h"
#include <errno.h>
#include <fcntl.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/syscall.h>
#include <sys/uio.h>
#include <sys/un.h>
#include <unistd.h>

enum { PIECE = 1 << 20 };
// Not by the names of libc: net.c has functions of those names for the game, and they lead to the server
static bool give(int s, const void *b, size_t n) {
    for (const char *p = b; n; ) {
        long k = syscall(SYS_write, s, p, n);
        if (k < 0 && errno == EINTR) continue;
        if (k <= 0) return false;
        p += k; n -= (size_t)k;
    }
    return true;
}
static bool get(int s, void *b, size_t n) {
    for (char *p = b; n; ) {
        long k = syscall(SYS_read, s, p, n);
        if (k < 0 && errno == EINTR) continue;
        if (k <= 0) return false;
        p += k; n -= (size_t)k;
    }
    return true;
}
// How much could be read. A place that is not there must not be a crash, so the kernel does the reading
static size_t look(uint64_t at, char *out, size_t n, int tube[2]) {
    struct iovec to = { out, n }, from = { (void *)(uintptr_t)at, n };
    long k = syscall(SYS_process_vm_readv, getpid(), &to, 1L, &from, 1L, 0L);
    if (k >= 0) return (size_t)k;
    if (errno == EFAULT) return 0;
    size_t done = 0;  // a kernel that does not let us: through a pipe, a page at a time
    while (done < n) {
        size_t one = 4096 - ((at + done) & 4095);
        if (one > n - done) one = n - done;
        long w = syscall(SYS_write, tube[1], (void *)(uintptr_t)(at + done), one);
        if (w <= 0 || !get(tube[0], out + done, (size_t)w)) break;
        done += (size_t)w;
    }
    return done;
}
static void answer(int s, char *b, int tube[2]) {
    uint64_t ask[2];
    while (get(s, ask, sizeof ask)) {
        if (!ask[1]) {  // what there is: /proc/self/maps
            int f = (int)syscall(SYS_openat, AT_FDCWD, "/proc/self/maps", O_RDONLY | O_CLOEXEC, 0);
            size_t n = 0, room = 16 << 20;
            char *t = malloc(room);
            for (long k; f >= 0 && t && n < room && (k = syscall(SYS_read, f, t + n, room - n)) > 0; ) n += (size_t)k;
            if (f >= 0) syscall(SYS_close, f);
            uint64_t size = n;
            bool ok = give(s, &size, sizeof size) && give(s, t, n);
            free(t);
            if (!ok) return;
            continue;
        }
        size_t n = ask[1] > PIECE ? PIECE : (size_t)ask[1];
        uint64_t size = look(ask[0] & 0x00ffffffffffffff, b, n, tube);
        if (!give(s, &size, sizeof size) || !give(s, b, (size_t)size)) return;
    }
}
static void *listener(void *unused) {
    struct sockaddr_un a = { .sun_family = AF_UNIX };
    snprintf(a.sun_path, sizeof a.sun_path, "%s/memory.sock", g_opt.state);
    unlink(a.sun_path);
    int l = (int)syscall(SYS_socket, AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0), tube[2];
    char *b = malloc(PIECE);
    if (l < 0 || !b || syscall(SYS_pipe2, tube, O_CLOEXEC) || syscall(SYS_bind, l, &a, sizeof a) || syscall(SYS_listen, l, 1)) {
        LOGE("memory: %s", strerror(errno));
        return NULL;
    }
    LOGI("memory: the server may read the game's scripts");
    for (;;) {
        int s = (int)syscall(SYS_accept4, l, NULL, NULL, SOCK_CLOEXEC);
        if (s < 0) { if (errno == EINTR) continue; return NULL; }
        answer(s, b, tube);
        syscall(SYS_close, s);
    }
}
void memory_share(void) {
    char p[600];
    snprintf(p, sizeof p, "%s/take", g_opt.state);
    if (!access(p, F_OK)) run_thread(listener, NULL);
}
