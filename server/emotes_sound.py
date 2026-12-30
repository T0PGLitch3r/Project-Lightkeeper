"""The sounds in packs of emotes (emotes_pack.py), for loader/src/sound.c and Sound.java.

The last places of an entry: where the sound begins, how many samples it has, and the one where it goes on after the last. It has 24000 a second, as IMA ADPCM in
blocks of 132 bytes for 256 samples (the first in the head, 255 half bytes, one empty). Where it does not go on by itself, it begins anew with the movement."""
import struct

import emotes

RATE = 24000


def sound(path, entry, dance):
    place, count, loop = struct.unpack_from("<3I", entry, 88 + 24)
    much = (count + 255) // 256 * 132
    if not count:
        return None
    with open(path, "rb") as f:
        f.seek(place)
        blocks = f.read(much)
    if len(blocks) < much:
        return None
    if dance.loop is None:
        loop, end = 0, 0
    elif loop < count:
        end = count
    else:
        loop, end = 0, round((len(dance.frames) - dance.loop) / dance.fps * RATE)
    return struct.pack("<8s4I", b"LKSN1", RATE, count, loop, end) + blocks


emotes.SOUNDS.append(sound)
