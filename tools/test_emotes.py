"""python -I tools/test_emotes.py [picture folder]: emotes of one's own (server/emotes.py, and `dance` in server/client/mods.py), with a made-up skeleton whose
bones lie in odd ways, and a made-up client that takes a change to a bone in each of the ways that a client could. It needs nothing of the game."""
import io
import json
import math
import os
import random
import sys
import tempfile
import types
from unittest.mock import MagicMock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "..", "server"))
import emotes  # noqa: E402

real_open, good, bad = open, 0, 0


def check(what, right):
    global good, bad
    good, bad = good + bool(right), bad + (not right)
    if not right:
        print("WRONG:", what)


# ---- the matrices of the client: rows, a point times the matrix ----
class Vector3:
    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.x, self.y, self.z = float(x), float(y), float(z)


def tup(v):
    return v.x, v.y, v.z


class Matrix4x3:
    def __init__(self):
        self.x_axis, self.y_axis, self.z_axis, self.translation = Vector3(1), Vector3(0, 1), Vector3(0, 0, 1), Vector3()

    def transform_v(self, v):
        rows = tup(self.x_axis), tup(self.y_axis), tup(self.z_axis)
        return Vector3(*(sum(tup(v)[i] * rows[i][k] for i in range(3)) for k in range(3)))

    def __mul__(self, other):
        m = Matrix4x3()
        m.x_axis, m.y_axis, m.z_axis = (other.transform_v(v) for v in (self.x_axis, self.y_axis, self.z_axis))
        t = other.transform_v(self.translation)
        m.translation = Vector3(t.x + other.translation.x, t.y + other.translation.y, t.z + other.translation.z)
        return m

    @property
    def inverse(self):
        m, rows = Matrix4x3(), (tup(self.x_axis), tup(self.y_axis), tup(self.z_axis))
        m.x_axis, m.y_axis, m.z_axis = (Vector3(*(row[k] for row in rows)) for k in range(3))
        t = m.transform_v(self.translation)
        m.translation = Vector3(-t.x, -t.y, -t.z)
        return m


def made(rows, at=(0, 0, 0)):
    m = Matrix4x3()
    m.x_axis, m.y_axis, m.z_axis = (Vector3(*row) for row in rows)
    m.translation = Vector3(*at)
    return m


# ---- a skeleton: name, what it hangs on, where the joint is in a pose with slightly bent arms and knees. Left is +x, y is up, he looks to +z ----
PLACES = [("root", -1, (0, 0, 0)), ("b_pelvis", 0, (0, 1.0, 0)), ("b_spine_1", 1, (0, 1.1, 0)), ("b_spine_2", 2, (0, 1.22, 0)), ("b_spine_3", 3, (0, 1.36, 0)),
          ("b_neck", 4, (0, 1.55, 0)), ("b_head", 5, (0, 1.65, 0.02))]
for side, s in ("l", 1), ("r", -1):
    first = len(PLACES)
    PLACES += [(f"b_{side}_clav", 4, (.04 * s, 1.48, 0)), (f"b_{side}_upperarm", first, (.19 * s, 1.47, 0)), (f"b_{side}_uparm_twist", first + 1, (.2 * s, 1.35, 0)),
               (f"b_{side}_forearm", first + 1, (.27 * s, 1.21, -.03)), (f"b_{side}_hand", first + 3, (.27 * s, 1.0, .12)),
               (f"b_{side}_index_1", first + 4, (.26 * s, .93, .19)), (f"b_{side}_middle_1", first + 4, (.27 * s, .92, .17)), (f"b_{side}_pinky_1", first + 4, (.28 * s, .91, .13)),
               (f"b_{side}_thigh", 1, (.1 * s, .95, 0)), (f"b_{side}_calf", first + 8, (.11 * s, .52, .05)), (f"b_{side}_foot", first + 9, (.11 * s, .1, -.01)),
               (f"b_{side}_toe", first + 10, (.13 * s, .03, .14))]
NAMES, ABOVE = [one[0] for one in PLACES], [one[1] for one in PLACES]
FULL = {"pelvis": 1, "spine1": 3, "spine3": 4, "head": 6}
for side in "lr":
    FULL.update({f"{side}_{ours}": NAMES.index(f"b_{side}_{theirs}") for ours, theirs in (("clav", "clav"), ("upper", "upperarm"), ("fore", "forearm"), ("hand", "hand"),
                                                                                     ("thigh", "thigh"), ("calf", "calf"), ("foot", "foot"))})
NEXT = {"clav": "upper", "upper": "fore", "fore": "hand", "thigh": "calf", "calf": "foot"}


def skeleton(seed):
    """{number: matrix}: each bone along one of its axes, a different one each time, and its front along another."""
    random.seed(seed)
    found = {}
    for n, (name, up, at) in enumerate(PLACES):
        kids = [one[2] for one in PLACES if one[1] == n and "twist" not in one[0]]
        kind = name.split("_")[-1]
        aim = {"hand": PLACES[n + 2][2] if kind == "hand" else None}.get(kind) or (kids[0] if kids and name.startswith(("b_l", "b_r")) else None)
        along = emotes.unit(tuple(b - a for a, b in zip(at, aim))) if aim else (0, 0, 1) if kind == "toe" else (0, 1, 0)
        face = (0, 1, 0) if kind in ("foot", "toe") else (0, 0, 1)
        if kind in ("thigh", "calf", "upperarm", "forearm"):  # it bends in the plane of the limb
            first = n if kind in ("thigh", "upperarm") else up
            a, b, c = (PLACES[k][2] for k in (first, *((first + 1, first + 2) if "thigh" in PLACES[first][0] else (first + 2, first + 3))))
            one, two = emotes.unit(tuple(y - x for x, y in zip(a, b))), emotes.unit(tuple(y - x for x, y in zip(b, c)))
            bent = emotes.across(two, one)
            bent = tuple(-v for v in bent) if "thigh" in PLACES[first][0] else bent
            face = emotes.cross(emotes.cross(one, bent), along)
        front = emotes.unit(emotes.across(face, along))
        three = [along, front, emotes.cross(along, front)]
        order, signs = random.sample(range(3), 3), [random.choice((1, -1)) for _ in range(3)]
        rows = [tuple(signs[k] * v for v in three[order[k]]) for k in range(3)]
        if emotes.dot(emotes.cross(rows[0], rows[1]), rows[2]) < 0:
            rows[2] = tuple(-v for v in rows[2])
        found[n] = made(rows if seed else [(1, 0, 0), (0, 1, 0), (0, 0, 1)], at)  # 0: none is turned at all
    return found


class Actor:
    """How the client puts the bones: its own pose, and what the modifier changes, one picture later."""
    def __init__(self, way, pose, whole=None):
        self.way, self.whole, self.modifier, self.shown = way, whole, None, None
        self.own = {n: pose[n] * pose[up].inverse if up >= 0 else pose[n] for n, (_, up, _) in enumerate(PLACES)}
        self.picture()

    def picture(self):
        self.now = {}
        for n, up in enumerate(ABOVE):
            m = self.own[n]
            change = self.modifier.bones.get(NAMES[n]) if self.modifier else None
            if change is not None:
                m = {"set": lambda: change, "before": lambda: change * m, "after": lambda: m * change, "nothing": lambda: m}[self.way]()
            self.now[n] = m * self.now[up] if up >= 0 else m

    def GetPoseBones(self):
        return NAMES

    def GetPoseBoneParentIds(self):
        return ABOVE

    def GetBoneTransform(self, name):
        m = self.now[NAMES.index(name)]
        return m * self.whole if self.whole else m * Matrix4x3()

    def GetPoseModifier(self):
        return None

    def SetPoseModifier(self, modifier):
        self.modifier = modifier


class Modifier:
    def __init__(self):
        self.bones = {}

    def SetBoneModifier(self, name, m):
        assert name in NAMES
        self.bones[name] = m * Matrix4x3()

    def RemoveAll(self):
        self.bones.clear()


class Game:
    def __init__(self, way, seed, whole=None):
        self.now, self.files, self.said = 1000.0, {}, []
        self.actor = Actor(way, skeleton(seed), whole)
        place = whole.translation if whole else Vector3(0, 0, 0)
        self.player = MagicMock()
        self.player.instance = types.SimpleNamespace(Skeleton=self.actor, Translation=place, Transform=whole or Matrix4x3())
        mtype = types.ModuleType("MType")
        mtype.Vector3, mtype.Matrix4x3 = Vector3, Matrix4x3
        mobject = types.ModuleType("MObject")
        mobject.CreateObject = lambda kind: Modifier()
        character = types.ModuleType("MCharacter")
        character.RegisterLocalPoseModifierBoneName = lambda name: None
        sys.modules.update(MType=mtype, MObject=mobject, MCharacter=character)
        with real_open(os.path.join(HERE, "..", "server", "client", "mods.py"), encoding="utf-8") as f:
            text = f.read()
        begin, end = text.index("    # ---- emotes of the player's own"), text.index('    DO = {"hop"')
        mem = {"emote": None, "way": None}
        clock = types.SimpleNamespace(time=lambda: self.now)
        space = {"MType": mtype, "V": Vector3, "mem": mem, "json": json, "time": clock, "answer": lambda **what: self.said.append(what),
                 "note": lambda what: self.said.append({"note": what}), "save": lambda path, body: self.files.update({path: body}),
                 "open": lambda path, how: io.BytesIO(self.files[path])}
        lines = [line[4:] for line in text[begin:end].splitlines()]
        exec(compile("\n".join(lines), "mods.py", "exec"), space)  # noqa: S102  our own file
        self.mem, self.space = mem, space

    def run(self, seconds, each=None):
        for _ in range(round(seconds * 60)):
            self.now += 1 / 60
            self.actor.picture()
            self.space["dance"](self.player, self.now)
            if each:
                self.actor.picture()
                each()

    def begin(self, dance):
        self.files["/sdcard/e.bin"] = dance.pack()
        self.space["emote"](self.player, "/sdcard/e.bin")

    def way_to(self, a, b):
        a, b = (self.actor.now[FULL[one]].translation for one in (a, b))
        return emotes.unit((b.x - a.x, b.y - a.y, b.z - a.z))


def worst(game, dance, at):
    """How far the bones point away from where they should, at that frame, in degrees."""
    bones, far = dance.frames[at % len(dance.frames)][1], 0.0
    for side in "lr":
        for bone, to in NEXT.items():
            far = max(far, emotes.dot(game.way_to(f"{side}_{bone}", f"{side}_{to}"), bones[f"{side}_{bone}"][0]) * -1 + 1)
    return math.degrees(math.acos(max(-1, 1 - far)))


ours = [one.make() for one in emotes.ours()]
check("three of ours", [one.name for one in ours] == ["Bounce", "Hello", "Robot"])
for dance in ours:
    check(f"{dance.name}: every direction is one", all(abs(math.hypot(*v) - 1) < 1e-6 for _, bones in dance.frames for pair in bones.values() for v in pair))
    check(f"{dance.name}: the front is at a right angle", all(abs(emotes.dot(*pair)) < 1e-6 for _, bones in dance.frames for pair in bones.values()))
    check(f"{dance.name}: all bones", all(set(bones) == {*emotes.BONES} for _, bones in dance.frames))

turned = made([(0, 0, -1), (0, 1, 0), (1, 0, 0)], (120, 6, -40))  # he stands somewhere else, and looks to the side
for way in "set", "before", "after":
    for seed in range(6):
        game = Game(way, seed, turned if seed % 2 else None)
        for dance in ours:
            game.begin(dance)
            game.said.clear()
            game.run(1.0)
            check(f"{way} {seed}: it has found out how", game.mem["way"] == way)
            since = game.mem["emote"]["since"]
            check(f"{way} {seed} {dance.name}: it runs", game.mem["emote"]["state"] == "play" and game.said == [{"moves": 1}])
            wrong = []
            game.run(1.5, lambda: wrong.append(worst(game, dance, round((game.now - since) * dance.fps) % (len(dance.frames) - 1))))
            check(f"{way} {seed} {dance.name}: the bones point where they should ({max(wrong):.1f})", max(wrong) < 14)  # half a frame of the quick ones
            game.said.clear()
            game.space["emote"](game.player, "")
            check(f"{way} {seed} {dance.name}: its end is told", game.said == [{"moves": 0}])
            game.said.clear()
            game.begin(dance)
            game.run(0.5)
            game.said.clear()
        lengths = [math.dist(tup(game.actor.now[n].translation), tup(game.actor.now[up].translation)) for n, up in enumerate(ABOVE) if up > 0 and up != 1]
        still = [math.dist(PLACES[n][2], PLACES[up][2]) for n, up in enumerate(ABOVE) if up > 0 and up != 1]
        check(f"{way} {seed}: no bone gets longer", max(abs(a - b) for a, b in zip(lengths, still)) < 1e-6)
        game.space["emote"](game.player, "")
        game.run(0.1)
        check(f"{way} {seed}: he stands as before", max(math.dist(tup(game.actor.now[n].translation), PLACES[n][2]) for n in range(len(PLACES))) < 1e-6)

game = Game("set", 3)
game.begin(ours[1])
game.run(1.0)
axes = game.mem["emote"]["axes"]
check("all bones have axes", {"pelvis", "head", "l_upper", "r_hand", "l_toe", "spines0", "necks0", "r_clav"} <= {*axes})
check("the character's left, up and front", game.mem["emote"]["self"] == ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)))

game.player.instance.Translation = Vector3(0.6, 0, 0)
game.run(0.1)
check("walking ends it", game.mem["emote"] is None and not game.actor.modifier.bones)
game = Game("nothing", 1)
game.begin(ours[0])
game.run(1.0)
check("a client that does not move says so", game.mem["emote"] is None and "report" in game.said[-1]["emote"] and "lightkeeper_emote_report" in " ".join(game.files))
check("and leaves him alone", not game.actor.modifier.bones)

once = emotes.Dance("Once", 30.0, ours[0].frames, None)
game = Game("after", 2)
game.begin(once)
game.run(1.1)
check("one that is not to go on is still there before its end", game.mem["emote"] is not None)
game.run(0.4)
check("and ends by itself", game.mem["emote"] is None and game.said == [{"moves": 1}, {"moves": 0}] and not game.actor.modifier.bones)

# BVH, as Blender and motion capture write it: he stands as a T, y up, looking to +z. His left arm comes down by 90 degrees, his right knee goes back
BVH = """HIERARCHY
ROOT Hips
{
 OFFSET 0 100 0
 CHANNELS 6 Xposition Yposition Zposition Zrotation Xrotation Yrotation
 JOINT Spine
 {
  OFFSET 0 10 0
  CHANNELS 3 Zrotation Xrotation Yrotation
  JOINT Neck
  {
   OFFSET 0 40 0
   CHANNELS 3 Zrotation Xrotation Yrotation
   JOINT Head
   {
    OFFSET 0 10 0
    CHANNELS 3 Zrotation Xrotation Yrotation
    End Site
    {
     OFFSET 0 10 0
    }
   }
  }
%s
 }
%s
}
MOTION
Frames: 3
Frame Time: 0.033333
"""


def limb(names, offsets, pad="  "):
    text, close = "", ""
    for name, offset in zip(names, offsets):
        text += f"{pad}JOINT {name}\n{pad}{{\n{pad} OFFSET {offset}\n{pad} CHANNELS 3 Zrotation Xrotation Yrotation\n"
        close = f"{pad}}}\n" + close
    return text + f"{pad}End Site\n{pad}{{\n{pad} OFFSET 0 0 1\n{pad}}}\n" + close


def file(prefix=""):
    arms = "".join(limb([f"{prefix}{side}{n}" for n in ("Shoulder", "Arm", "ForeArm", "Hand")], [f"{4 * s} 35 0", f"{12 * s} 0 0", f"{28 * s} 0 0", f"{25 * s} 0 0"])
                   for side, s in (("Left", 1), ("Right", -1)))
    legs = "".join(limb([f"{prefix}{side}{n}" for n in ("UpLeg", "Leg", "Foot", "ToeBase")], [f"{10 * s} 0 0", "0 -45 0", "0 -45 0", "0 -8 12"])
                   for side, s in (("Left", 1), ("Right", -1)))
    return BVH % (arms, legs)


joints = [line.split()[1] for line in file().splitlines() if line.split()[:1] and line.split()[0] in ("ROOT", "JOINT")]
rows = []
for n in range(3):
    row = ["0", str(100 - 5 * n), "0"]
    for joint in joints:
        row += {"LeftArm": ["-90", "0", "0"], "RightLeg": ["0", str(30 * n), "0"]}.get(joint, ["0", "0", "0"])
    rows.append(" ".join(row))
folder = tempfile.mkdtemp()
with open(os.path.join(folder, "My_dance.bvh"), "w") as f:
    f.write(file() + "\n".join(rows) + "\n")
later, = emotes.bvh_list(os.path.join(folder, "My_dance.bvh"))
dance = later.make()
check("how long it is", abs(later.seconds - 0.1) < 0.01)
near = lambda a, b: math.dist(a, b) < 1e-3  # noqa: E731
last = dance.frames[2]
check("a BVH file is read", (dance.name, len(dance.frames), round(dance.fps)) == ("My dance", 3, 30) and set(last[1]) == {*emotes.BONES})
check("the arm that came down", near(last[1]["l_upper"][0], (0, -1, 0)) and near(last[1]["l_fore"][0], (0, -1, 0)) and near(last[1]["l_upper"][1], (0, 0, 1)))
check("the arm that did not", near(last[1]["r_upper"][0], (-1, 0, 0)))
check("the knee goes back", near(last[1]["r_calf"][0], (0, -0.5, -math.sqrt(0.75))) and near(last[1]["r_thigh"][0], (0, -1, 0)))
check("the hip comes down", near(last[0], (0, -10 / 90, 0)))
game = Game("after", 5)
game.begin(dance)
game.run(1.0)
check("and the character does it", emotes.dot(game.way_to("l_upper", "l_fore"), (0, -1, 0)) > 0.99 and emotes.dot(game.way_to("r_upper", "r_fore"), (-1, 0, 0)) > 0.99)
for prefix in ("mixamorig:", "Bip01 "):
    with open(os.path.join(folder, "x.bvh"), "w") as f:
        f.write(file(prefix).replace("ROOT Hips", f"ROOT {prefix}Hips") + "\n".join(rows) + "\n")
    check(f"names with {prefix}", near(emotes.bvh(os.path.join(folder, "x.bvh")).frames[2][1]["l_upper"][0], (0, -1, 0)))

# the menu
os.remove(os.path.join(folder, "x.bvh"))
for name, body in (("bad.bvh", "nonsense"), ("empty.bvh", ""), ("half.bvh", file()[:300]), ("notes.txt", "x"),
                   ("strange.bvh", "HIERARCHY\nROOT Tail\n{\n OFFSET 0 0 0\n CHANNELS 0\n}\nMOTION\nFrames: 2\nFrame Time: 0.03\n")):
    with open(os.path.join(folder, name), "w") as f:
        f.write(body)
sys.modules["mods"] = mods = types.SimpleNamespace(tell=lambda text: said.append(text), FRESH_NAMES=os.path.join(folder, "sdcard", "n.json"), TOUCH=False, STATE={"music": 60})
said, sent = [], []
session = types.SimpleNamespace(log=lambda text: None, mods=types.SimpleNamespace(alive=True, say=lambda **what: sent.append(what)))
mine = emotes.Emotes(session)
mine.folder = folder
lines = []
mine.rows(lambda *fields: lines.append([str(one) for one in fields]))
check("ours, his, and what is wrong with the others", [line[2] for line in lines if line[0] == "go"] == ["Bounce", "Hello", "Robot", "My dance", "strange"]
      and sum(line[0] == "note" and ".bvh:" in line[1] for line in lines) == 3)
mine.change("3")
with open(os.path.join(folder, "sdcard", "lightkeeper_emote.bin"), "rb") as f:
    check("the client gets the file", f.read() == dance.pack() and sent == [{"do": ["emote", "/sdcard/lightkeeper_emote.bin"]}])
check("no sound", mine.line() == ("sound", 0, 0, 0))
mine.found[0] = types.SimpleNamespace(name="With sound", seconds=1, make=lambda: types.SimpleNamespace(pack=lambda: b"x", sound=b"y")), ""
mine.change("0")
check("a sound waits until the character moves", mine.sound[1] == b"y" and mine.line()[1] == 0)
mine.moves(1)
check("and plays then", mine.line()[1] == mine.sound[0] and mine.line()[3] == 60)
mine.moves(0)
check("and stops with him", mine.line()[1] == 0)
sent.pop()
mine.change("4")
check("a file without a person says what is missing", "it has no pelvis" in mine.now and len(sent) == 1)
mine.change("stop")
check("and is told to stop", sent[-1] == {"do": ["emote", ""]})
session.mods.alive = False
mine.change("0")
check("not without the client", len(sent) == 2 and "do not run" in said[-1])
mine.folder = os.path.join(folder, "nowhere")
mine.look()
check("no folder: only ours", len(mine.found) == 3)
print(f"{good} passed, {bad} failed")
sys.exit(bad > 0)
