// The sound of an emote (docs/emotes.md), next to that of the game. The server has it, and says with each answer to the menu which one plays now.
#pragma once
#include "common.h"

// Of the menu's line sound|NUMBER|MS|VOLUME: the one with this number has been playing for ms; 0: none. volume is 0 to 100.
void sound_say(int number, int ms, int volume);

typedef struct { int16_t *samples; uint32_t rate, count, loop, end; } sound_clip;
// "LKSN1", three zeros, then rate, count, loop, end and blocks of IMA ADPCM (132 bytes for 256 samples, one channel: the first in the head, then 255 half bytes, the lower one first). At `end` it goes on at `loop`; end 0: it stops.
bool sound_read(const void *data, size_t len, sound_clip *clip);
int16_t sound_at(const sound_clip *clip, uint64_t at);  // silence where there is none
