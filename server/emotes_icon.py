"""The pictures of the emotes on their tiles and in the quick menu (emotes.py): that of the pack if it has one, else one that is drawn here, of the pose
in the movement where the arms and legs are farthest out.

The client gets PNG files, white with see-through parts. What a pixel lets through is in its colour as well: then it looks right whether or not the
game takes the colour as it is. A phone's Python has no zlib, so the file is not compressed there."""
import struct

try:
    import zlib
except ImportError:
    zlib = None
SIZE = 224
# From one bone to the next, in heights of the hip, and how thick
SPINE, NECK, HEAD, CLAV, HIP = 0.13, 0.10, 0.115, 0.19, 0.10
LIMBS = (("upper", 0.31, 0.062, 0.052), ("fore", 0.28, 0.050, 0.038), ("hand", 0.12, 0.042, 0.034)), (("thigh", 0.46, 0.085, 0.064), ("calf", 0.44, 0.060, 0.042), ("foot", 0.15, 0.045, 0.036))
TABLE = []


def crc(data):
    if zlib:
        return zlib.crc32(data)
    if not TABLE:
        for n in range(256):
            for _ in range(8):
                n = n >> 1 ^ (0xEDB88320 if n & 1 else 0)
            TABLE.append(n)
    value = 0xFFFFFFFF
    for one in data:
        value = TABLE[(value ^ one) & 255] ^ value >> 8
    return value ^ 0xFFFFFFFF


def packed(data):
    if zlib:
        return zlib.compress(data, 6)
    a, b, out = 1, 0, [b"\x78\x01"]
    for one in data:
        a += one
        b += a
    for at in range(0, len(data), 65535):
        part = data[at:at + 65535]
        out += [struct.pack("<BHH", at + 65535 >= len(data), len(part), len(part) ^ 0xFFFF), part]
    return b"".join(out) + struct.pack(">2H", b % 65521, a % 65521)


def png(wide, clear):
    """clear: for each pixel how much of it is there, 0 to 255."""
    high = len(clear) // wide
    whole = bytearray(4 * len(clear))
    for k in range(4):
        whole[k::4] = clear
    lines = b"".join(b"\0" + whole[4 * wide * y:4 * wide * (y + 1)] for y in range(high))
    parts = (b"IHDR", struct.pack(">2I5B", wide, high, 8, 6, 0, 0, 0)), (b"IDAT", packed(lines)), (b"IEND", b"")
    return b"\x89PNG\r\n\x1a\n" + b"".join(struct.pack(">I", len(data)) + kind + data + struct.pack(">I", crc(kind + data)) for kind, data in parts)


def pose(bones):
    """The person from the front: [(x, y, radius, x, y, radius)], up is up, and his left is on the right."""
    def on(at, bone, much):
        along = bones[bone][0]
        return at[0] + along[0] * much, at[1] + along[1] * much

    hip = 0.0, 0.0
    lines, at = [], hip
    for n in range(4):
        to = on(at, f"spine{n}", SPINE)
        lines.append((*at, 0.10 + 0.008 * n, *to, 0.108 + 0.008 * n))
        at = to
    chest, neck = at, on(at, "neck", NECK)
    lines.append((*chest, 0.05, *neck, 0.05))
    head = on(neck, "head", HEAD)
    lines.append((*neck, 0.075, *head, 0.095))
    front = bones["pelvis"][1]
    side = 1.0 if front[2] >= 0 else -1.0
    turned = max(0.25, abs(front[2])) * side  # from the side the hips are narrow
    for sign, one in ((1, "l"), (-1, "r")):
        shoulder = on(chest, f"{one}_clav", CLAV)
        lines.append((*chest, 0.07, *shoulder, 0.062))
        for start, limb in zip((shoulder, (hip[0] + sign * HIP * turned, hip[1] - 0.02)), LIMBS):
            for name, long, thick, thin in limb:
                to = on(start, f"{one}_{name}", long)
                lines.append((*start, thick, *to, thin))
                start = to
    return lines


def wide_open(bones):
    """How far out hands and feet are."""
    ends = [line[3:5] for line in pose(bones) if line[5] in (0.034, 0.036)]
    x, y = [end[0] for end in ends], [end[1] for end in ends]
    return max(x) - min(x) + 0.7 * (max(y) - min(y))


def drawn(dance):
    """(wide, clear) of the pose that shows the most."""
    every = max(1, len(dance.frames) // 60)
    lines = pose(max((bones for _, bones in dance.frames[::every]), key=wide_open))
    left, right = min(min(a - r, b - s) for a, _, r, b, _, s in lines), max(max(a + r, b + s) for a, _, r, b, _, s in lines)
    low, high = min(min(a - r, b - s) for _, a, r, _, b, s in lines), max(max(a + r, b + s) for _, a, r, _, b, s in lines)
    scale = 0.86 * SIZE / max(right - left, high - low)
    middle, centre = (left + right) / 2, (low + high) / 2
    clear = bytearray(SIZE * SIZE)
    for a, b, r, c, d, s in lines:
        a, c = (SIZE / 2 + (x - middle) * scale for x in (a, c))
        b, d = (SIZE / 2 - (y - centre) * scale for y in (b, d))
        r, s = r * scale, s * scale
        dx, dy = c - a, d - b
        size, big = dx * dx + dy * dy or 1.0, max(r, s) + 1
        for y in range(max(0, int(min(b, d) - big)), min(SIZE, int(max(b, d) + big) + 1)):
            for x in range(max(0, int(min(a, c) - big)), min(SIZE, int(max(a, c) + big) + 1)):
                part = max(0.0, min(1.0, ((x - a) * dx + (y - b) * dy) / size))
                there = r + (s - r) * part + 0.5 - ((x - a - part * dx) ** 2 + (y - b - part * dy) ** 2) ** 0.5
                if there > 0:
                    clear[y * SIZE + x] = max(clear[y * SIZE + x], min(255, int(255 * there)))
    return SIZE, bytes(clear)


def made(later):
    """The file for one of the emotes."""
    return png(*(later.picture() if later.picture else drawn(later.make())))
