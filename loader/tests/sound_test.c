// sound_test [FILE OUT]: the sound of emotes (src/sound.c), with a made-up tone; with a file, unpacks it to raw samples
#include "../src/sound.c"  // alone: the device, the server and the log are not needed here
int g_log_level;
void log_msg(int level, const char *who, const char *text, ...) {}
audio_out *audio_out_open(const WAVEFORMATEX *f, HANDLE r) { return NULL; }
void audio_out_close(audio_out *a) {}
int audio_out_room(audio_out *a, uint32_t *q) { return -1; }
bool audio_out_write(audio_out *a, const void *d, uint32_t n) { return false; }
bool audio_out_start(audio_out *a) { return false; }
int net_local_http_get(const char *url, char **body, size_t *len) { return 0; }
#define CHECK(x) do { if (!(x)) { printf("FAILED line %d: %s\n", __LINE__, #x); return 1; } } while (0)
int main(int argc, char **argv) {
    sound_clip c;
    if (argc > 2) {
        static uint8_t d[8 << 20];
        FILE *f = fopen(argv[1], "rb");
        const size_t n = fread(d, 1, sizeof d, f);
        fclose(f);
        CHECK(sound_read(d, n, &c));
        f = fopen(argv[2], "wb");
        fwrite(c.samples, 2, c.count, f);
        fclose(f);
        printf("%u samples\n", c.count);
        return 0;
    }
    uint8_t d[24 + 2 * 132] = "LKSN1";
    uint32_t head[4] = { 24000, 300, 100, 300 };
    memcpy(d + 8, head, 16);
    d[24] = 100; d[24 + 132] = 200;  // blocks that begin at 100 and at 200, with nothing but the smallest steps
    CHECK(sound_read(d, sizeof d, &c) && c.samples[0] == 100 && c.samples[255] == 100 && c.samples[256] == 200);
    CHECK(sound_at(&c, 0) == 100 && sound_at(&c, 299) == 200 && sound_at(&c, 300) == 100 && sound_at(&c, 456) == 200 && sound_at(&c, 500) == 100);
    c.end = 400;
    CHECK(sound_at(&c, 350) == 0 && sound_at(&c, 400) == 100);
    c.end = 0;
    CHECK(sound_at(&c, 299) == 200 && sound_at(&c, 300) == 0 && sound_at(&c, 1000000) == 0);
    CHECK(!sound_read(d, sizeof d - 1, &c) && !sound_read(d, 10, &c));
    head[2] = 300; memcpy(d + 8, head, 16);
    CHECK(!sound_read(d, sizeof d, &c));
    d[0] = 'X';
    CHECK(!sound_read(d, sizeof d, &c));
    puts("sound: ok");
    return 0;
}
