"""python -I tools/test_emotes_sound.py: the sounds in packs (server/emotes_sound.py), with a made-up file."""
import os
import struct
import sys
import tempfile

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
import emotes  # noqa: E402
import emotes_sound  # noqa: E402

path = os.path.join(tempfile.mkdtemp(), "x")
with open(path, "wb") as f:
    f.write(b"\1" * 10 + b"\2" * 264)


def made(count, loop, begin):
    entry = bytes(112) + struct.pack("<4I", 10, count, loop, 0)
    found = emotes_sound.sound(path, entry, emotes.Dance("x", 30.0, [None] * 60, begin))
    return found and (struct.unpack_from("<4I", found, 8), found[24:] == b"\2" * (len(found) - 24), len(found) - 24)


good = [made(300, 100, 0) == ((24000, 300, 100, 300), True, 264), made(300, 300, 30) == ((24000, 300, 0, 24000), True, 264),
        made(300, 300, None) == ((24000, 300, 0, 0), True, 264), made(0, 0, 0) is None, made(600, 0, 0) is None, emotes.SOUNDS == [emotes_sound.sound]]
print(f"{sum(good)} passed, {len(good) - sum(good)} failed")
sys.exit(not all(good))
