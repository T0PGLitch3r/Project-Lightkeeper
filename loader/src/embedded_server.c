// Optional same-process CPython host for environments without child process creation.
// Starts the existing loopback-only server, not a replacement network implementation.
#include "common.h"
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <wchar.h>

#define PATH_CAP 2048
static HANDLE thread_handle, ready_event, stop_event;
static HMODULE python_dll;
static int (__cdecl *python_main)(int, wchar_t **);
static wchar_t python_home[PATH_CAP], python_exe[PATH_CAP], entry[PATH_CAP], data_dir[PATH_CAP];
static wchar_t port_text[32], ready_text[32], stop_text[32];

static bool full_path(const char *src, wchar_t *dest) {
    wchar_t tmp[PATH_CAP];
    if (!MultiByteToWideChar(CP_ACP, 0, src, -1, tmp, PATH_CAP)) return false;
    DWORD n = GetFullPathNameW(tmp, PATH_CAP, dest, NULL);
    return n && n < PATH_CAP;
}

static bool join(wchar_t *out, const wchar_t *base, const wchar_t *suffix) {
    size_t n = wcslen(base), m = wcslen(suffix);
    if (n + m + 1 >= PATH_CAP) return false;
    wcscpy(out, base); wcscat(out, L"\\"); wcscat(out, suffix);
    return true;
}

static bool regular_file(const wchar_t *path) {
    DWORD attr = GetFileAttributesW(path);
    return attr != INVALID_FILE_ATTRIBUTES && !(attr & FILE_ATTRIBUTE_DIRECTORY);
}

static DWORD WINAPI server_thread(LPVOID unused) {
    (void)unused;
    wchar_t *args[] = {python_exe, L"-I", L"-X", L"utf8", entry,
                       data_dir, port_text, ready_text, stop_text, NULL};
    int rc = python_main(9, args);
    LOGI("embedded server: Python returned %d", rc);
    return (DWORD)rc;
}

static void embedded_stop(void) {
    if (stop_event) SetEvent(stop_event);
    if (thread_handle) {
        DWORD result = WaitForSingleObject(thread_handle, 5000);
        if (result != WAIT_OBJECT_0) {
            LOGW("embedded server: graceful shutdown did not complete; process will exit");
            // Never terminate a thread or unload CPython while it may be executing.
            return;
        }
        CloseHandle(thread_handle); thread_handle = NULL;
    }
    if (ready_event) { CloseHandle(ready_event); ready_event = NULL; }
    if (stop_event) { CloseHandle(stop_event); stop_event = NULL; }
    // Keep the DLL loaded until process termination, even after Py_Main returns.
}

bool embedded_server_start(const char *root, const char *runtime, int port) {
    wchar_t project[PATH_CAP], dll_path[PATH_CAP];
    if (port < 1 || port > 65535 || !full_path(root, project) || !full_path(runtime, data_dir) ||
        !join(python_home, project, L"python") ||
        !join(python_exe, project, L"python\\python.exe") ||
        !join(dll_path, project, L"python\\python314.dll") ||
        !join(entry, project, L"server\\embedded_entry.py")) {
        LOGE("embedded server: invalid root, runtime or port"); return false;
    }
    if (!regular_file(python_exe) || !regular_file(dll_path) || !regular_file(entry)) {
        LOGE("embedded server: expected bundled python/python.exe, python314.dll and server/embedded_entry.py");
        return false;
    }
    // Use an absolute DLL path and search its directory for its dependencies.
    python_dll = LoadLibraryExW(dll_path, NULL, LOAD_WITH_ALTERED_SEARCH_PATH);
    if (!python_dll) { LOGE("embedded server: LoadLibraryExW failed (%lu)", GetLastError()); return false; }
    python_main = (int (__cdecl *)(int, wchar_t **))GetProcAddress(python_dll, "Py_Main");
    if (!python_main) { LOGE("embedded server: Py_Main export is missing"); return false; }
    // Explicit home avoids resolving stdlib paths relative to drloader.exe.
    // CPython 3.14 retains this legacy API; the path has static lifetime.
    void (__cdecl *set_home)(const wchar_t *) =
        (void (__cdecl *)(const wchar_t *))GetProcAddress(python_dll, "Py_SetPythonHome");
    if (set_home) set_home(python_home);
    ready_event = CreateEventW(NULL, TRUE, FALSE, NULL);
    stop_event = CreateEventW(NULL, TRUE, FALSE, NULL);
    if (!ready_event || !stop_event) { LOGE("embedded server: event creation failed"); embedded_stop(); return false; }
    swprintf(port_text, 32, L"%d", port);
    swprintf(ready_text, 32, L"%llu", (unsigned long long)(uintptr_t)ready_event);
    swprintf(stop_text, 32, L"%llu", (unsigned long long)(uintptr_t)stop_event);
    // Python runs on its own native Windows thread, independently of the game interpreter.
    thread_handle = CreateThread(NULL, 0, server_thread, NULL, 0, NULL);
    if (!thread_handle) { LOGE("embedded server: thread creation failed (%lu)", GetLastError()); embedded_stop(); return false; }
    if (atexit(embedded_stop) != 0) { LOGE("embedded server: cannot register cleanup"); embedded_stop(); return false; }
    HANDLE waits[] = {ready_event, thread_handle};
    DWORD result = WaitForMultipleObjects(2, waits, FALSE, 60000);
    if (result != WAIT_OBJECT_0 || WaitForSingleObject(thread_handle, 0) != WAIT_TIMEOUT) {
        LOGE("embedded server: not ready (wait status %lu); game will not start", result);
        embedded_stop(); return false;
    }
    LOGI("embedded server: TCP and UDP ready on loopback port %d", port);
    return true;
}
