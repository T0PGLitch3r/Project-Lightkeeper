"""Reads packs of emotes, *.bin files that begin with VEP1, for the page Emotes (emotes.py). Such a pack is
the player's own file. Of each emote only the movement is used; a pack may have a second one, a picture and sound.

The file: "VEP1", version, size, count; for each emote 128 bytes: key (24), title (48), a number, 3 floats, and 5 pairs of place and size. The first is the
movement, and the third the picture: how much of each pixel is there, one byte for each, as wide as high. The movement: "VIAN", version, frames a second,
frames, bones, whether it goes on, the frame where it begins again, a kind; 9 floats; 32 bytes for each bone; then for each frame the place of the hip and for
each bone a quaternion (x, y, z, w), all as seen from the person: x right, y ahead, z up. The x axis of a bone points along it and its y axis to the front, and
that of the hip down."""
import os
import struct

import emotes

# number of the bone in the pack
SOURCE = {"pelvis": 0, "spine0": 2, "spine1": 4, "spine2": 6, "spine3": 8, "neck": 9, "head": 11,
          **{f"l_{bone}": n for bone, n in zip(("clav", "upper", "fore", "hand", "thigh", "calf", "foot", "toe"), (12, 13, 14, 15, 35, 36, 37, 38))},
          **{f"r_{bone}": n for bone, n in zip(("clav", "upper", "fore", "hand", "thigh", "calf", "foot", "toe"), (39, 40, 41, 42, 62, 63, 64, 65))}}
BONES, HIP = 66, 0.95  # how high the hip of its person is, in metres


def content(path):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        mark, version, whole, count = struct.unpack("<4s3I", f.read(16))
        if mark != b"VEP1" or version != 1 or not 0 < count < 5000:
            raise ValueError("no pack of emotes")
        table = f.read(128 * count)
        if whole != size or len(table) != 128 * count:
            raise ValueError("the pack is not whole")
        found = []
        for n in range(count):
            title = table[128 * n + 24:128 * n + 72].split(b"\0")[0].decode("utf-8", "replace")
            place, much = struct.unpack_from("<2I", table, 128 * n + 88)
            f.seek(place)
            head = f.read(32)
            if place + much > size or len(head) < 32 or head[:4] != b"VIAN":
                continue
            fps, frames = struct.unpack_from("<fI", head, 8)
            if fps > 0:
                entry = table[128 * n:128 * n + 128]
                one = emotes.Later(title, frames / fps, lambda title=title, place=place, much=much, entry=entry: whole_one(path, title, place, much, entry))
                one.picture = picture(path, size, *struct.unpack_from("<2I", entry, 104))
                found.append(one)
    return sorted(found, key=lambda one: one.name.lower())


def picture(path, size, place, much):
    """How to get it, or None."""
    wide = round(much ** 0.5)
    if not 16 <= wide <= 1024 or wide * wide != much or place + much > size:
        return None

    def read():
        with open(path, "rb") as f:
            f.seek(place)
            return wide, f.read(much)
    return read


def whole_one(path, title, place, much, entry):
    dance = movement(path, title, place, much)
    for sound in emotes.SOUNDS:
        dance.sound = sound(path, entry, dance)
    return dance


def movement(path, title, place, much):
    with open(path, "rb") as f:
        f.seek(place)
        data = f.read(much)
    mark, version, fps, frames, bones, again, loop, _ = struct.unpack_from("<4sIf5I", data)
    line, begin = struct.Struct(f"<{3 + 4 * bones}f"), 68 + 32 * bones
    if mark != b"VIAN" or bones != BONES or len(data) < begin + line.size * frames or frames < 2:
        raise ValueError("this emote is of another kind")
    made = []
    for n in range(min(frames, emotes.MOST)):
        numbers = line.unpack_from(data, begin + line.size * n)
        turned = {}
        for bone, k in SOURCE.items():
            x, y, z, w = numbers[3 + 4 * k:7 + 4 * k]
            along = 1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w)
            front = 2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w)
            if bone == "pelvis":
                along = tuple(-v for v in along)
            turned[bone] = tuple((-v[0], v[2], v[1]) for v in (along, front))
        x, y, z = (v / HIP for v in numbers[:3])
        made.append(((-x, z, y), turned))
    return emotes.Dance(title, fps, made, loop if again else None)


emotes.READERS[".bin"] = content
