// See sound.h. One thread fetches a sound, unpacks it and plays it; it starts as far in as the movement is by then.
#include "sound.h"
#include "audio_out.h"
#include <stdio.h>
#include <stdlib.h>

int net_local_http_get(const char *url, char **body, size_t *len);

enum { RATE = 48000, BLOCK = 132, EACH = 256 };

static const int16_t STEPS[89] = { 7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143, 157, 173,
    190, 209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272, 2499, 2749, 3024, 3327,
    3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623, 27086, 29794, 32767 };

bool sound_read(const void *data, size_t len, sound_clip *clip) {
    const uint8_t *d = data;
    memset(clip, 0, sizeof *clip);
    if (len < 24 || memcmp(d, "LKSN1\0\0", 8)) return false;
    memcpy(&clip->rate, d + 8, 16);
    uint64_t blocks = ((uint64_t)clip->count + EACH - 1) / EACH;
    if (clip->rate < 4000 || clip->rate > RATE || !clip->count || clip->count > 60u * 60 * RATE || 24 + blocks * BLOCK > len || (clip->end && clip->loop >= clip->end)) return false;
    if (!(clip->samples = malloc(blocks * EACH * 2))) return false;
    int16_t *out = clip->samples;
    for (const uint8_t *b = d + 24; blocks--; b += BLOCK) {
        int value = (int16_t)(b[0] | b[1] << 8), index = b[2] > 88 ? 88 : b[2];
        *out++ = (int16_t)value;  // the first one is in the head of the block, and the last half byte is empty
        for (int i = 0; i < EACH - 1; i++) {
            const int n = b[4 + i / 2] >> (i % 2 * 4) & 15, step = STEPS[index];
            const int by = (step >> 3) + (n & 4 ? step : 0) + (n & 2 ? step >> 1 : 0) + (n & 1 ? step >> 2 : 0);
            value += n & 8 ? -by : by;
            value = value > 32767 ? 32767 : value < -32768 ? -32768 : value;
            index += (n & 7) < 4 ? -1 : ((n & 7) - 3) * 2;
            index = index < 0 ? 0 : index > 88 ? 88 : index;
            *out++ = (int16_t)value;
        }
    }
    return true;
}

int16_t sound_at(const sound_clip *c, uint64_t at) {
    if (c->end && at >= c->end) at = c->loop + (at - c->loop) % (c->end - c->loop);
    return at < c->count ? c->samples[at] : 0;
}

static SRWLOCK g_lock = SRWLOCK_INIT;
static HANDLE g_ready;
static int g_number, g_volume;
static ULONGLONG g_since;

static void frames_of(const sound_clip *c, uint64_t from, int16_t *out, uint32_t frames, float *loud, float to) {
    for (uint32_t i = 0; i < frames; i++) {  // 48000 a second from the fewer of the clip, in a straight line
        const uint64_t at = (from + i) * c->rate;
        const float part = (float)(at % RATE) / RATE, a = sound_at(c, at / RATE), b = sound_at(c, at / RATE + 1);
        *loud += to > *loud ? min(to - *loud, .0005f) : -min(*loud - to, .0005f);  // no click
        out[2 * i] = out[2 * i + 1] = (int16_t)((a + (b - a) * part) * *loud);
    }
}

static DWORD WINAPI player(void *unused) {
    WAVEFORMATEX f = { WAVE_FORMAT_PCM, 2, RATE, RATE * 4, 4, 16, 0 };
    audio_out *out = NULL;
    sound_clip clip = { 0 };
    int have = 0;
    bool started = false;
    float loud = 0;
    uint64_t at = 0;
    ULONGLONG again = 0;
    for (;;) {
        AcquireSRWLockShared(&g_lock);
        const int number = g_number, volume = g_volume;
        const ULONGLONG since = g_since;
        ReleaseSRWLockShared(&g_lock);
        if (number != have) {
            audio_out_close(out); out = NULL;
            free(clip.samples); clip.samples = NULL;
            have = number; again = 0;
            char url[80], *body;
            size_t len;
            if (number) {
                snprintf(url, sizeof url, "http://drloader.local/mods?sound=%d", number);
                if (net_local_http_get(url, &body, &len) != 200 || !sound_read(body, len, &clip)) LOGW("sound: number %d cannot be played (%u bytes)", number, (unsigned)len);
                free(body);
            }
            continue;
        }
        if (!clip.samples) { WaitForSingleObject(g_ready, INFINITE); continue; }
        if (!out && GetTickCount64() >= again) {
            again = GetTickCount64() + 1000;
            started = false; loud = 0;
            if ((out = audio_out_open(&f, g_ready))) at = (GetTickCount64() - since) * RATE / 1000;
        }
        if (!out) { WaitForSingleObject(g_ready, 200); continue; }
        int room = audio_out_room(out, NULL);
        bool ok = room >= 0;
        while (ok && room > 0) {
            int16_t some[2 * 480];
            const uint32_t n = (uint32_t)min(room, 480);
            frames_of(&clip, at, some, n, &loud, (float)volume * volume / 10000);
            ok = audio_out_write(out, some, n);
            at += n; room -= n;
        }
        if (ok && !started) ok = started = audio_out_start(out);
        if (!ok) { audio_out_close(out); out = NULL; continue; }
        WaitForSingleObject(g_ready, 100);
    }
}

void sound_say(int number, int ms, int volume) {
    AcquireSRWLockExclusive(&g_lock);
    const bool other = number != g_number;
    if (other) { g_number = number; g_since = GetTickCount64() - (ULONGLONG)max(0, ms); }
    g_volume = volume < 0 ? 0 : volume > 100 ? 100 : volume;
    ReleaseSRWLockExclusive(&g_lock);
    static bool runs;  // only the menu's thread comes here
    if (other && !runs && number) {
        g_ready = CreateEventW(NULL, FALSE, FALSE, NULL);
        runs = true;
        CloseHandle(CreateThread(NULL, 0, player, NULL, 0, NULL));
    } else if (other && runs) SetEvent(g_ready);
}
