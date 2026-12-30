"""python -I tools/test_emotes_pack.py: the reader of packs (server/emotes_pack.py), with a made-up pack of one person who stands still."""
import math
import os
import struct
import sys
import tempfile

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
import emotes  # noqa: E402
import emotes_pack  # noqa: E402

# the hip: x down, y ahead: a turn that takes (1, 0, 0) to (0, 0, -1) and leaves y as it is
s = math.sqrt(0.5)
frame = struct.pack("<3f", 0.95, 0.0, -0.475) + struct.pack("<4f", 0, s, 0, s) + struct.pack("<4f", 0, 0, 0, 1) * 65
movement = struct.pack("<4sIf5I", b"VIAN", 3, 30.0, 4, 66, 1, 2, 1) + bytes(36 + 32 * 66) + frame * 4
entry = struct.pack("<24s48sI3f10I", b"still", b"Stand still", 1, 0, 0, 0, 144, len(movement), *[0] * 8)
pack = struct.pack("<4s3I", b"VEP1", 1, 144 + len(movement), 1) + entry + movement
path = os.path.join(tempfile.mkdtemp(), "x.bin")
with open(path, "wb") as f:
    f.write(pack)
one, = emotes.READERS[".bin"](path)
dance = one.make()
root, bones = dance.frames[0]
good = [one.name == "Stand still", abs(one.seconds - 4 / 30) < 1e-6, dance.loop == 2, math.dist(root, (-1, -0.5, 0)) < 1e-6,
        math.dist(bones["pelvis"][0], (0, 1, 0)) < 1e-6, math.dist(bones["pelvis"][1], (0, 0, 1)) < 1e-6, math.dist(bones["r_upper"][0], (-1, 0, 0)) < 1e-6]
with open(path, "wb") as f:
    f.write(pack[:-5])
try:
    emotes_pack.content(path)
    good.append(False)
except ValueError as e:
    good.append("not whole" in str(e))
print(f"{sum(good)} passed, {len(good) - sum(good)} failed")
sys.exit(not all(good))
