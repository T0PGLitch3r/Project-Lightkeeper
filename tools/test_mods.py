"""The answers of the client's half of the mods (server/mods.py), and the clock of the server: python -I tools/test_mods.py"""
import json
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: tools/dis.py is not the dis of Python
from simfight import check, done, gate, session

import hotfix
import mods

mods.keep = lambda *rest: None
hotfix.opnames = lambda: {"opnames": {}, "caches": {}}
now = [1000.0]
mods.time = type("T", (), {"monotonic": staticmethod(lambda: now[0]), "time": staticmethod(lambda: now[0])})


def player():
    me = session()
    me.settled, me.position, me.yaw, me.spaceno, me.dungeon, me.lines, me.went = True, (1.0, 2.0, 3.0), 0.0, 100101, None, [], []
    me.log = me.lines.append
    me.teleport = lambda position, yaw=0.0: me.went.append(position)
    me.mods.sends = []
    me.mods.send = lambda tree: me.mods.sends.append(tree) or True
    me.mods.learn = lambda at: None
    return me


me = player()
probe, mod = mods.client()["probe"], mods.client()["mod"]
for _ in range(5):
    me.mods.tick()
    now[0] += 0.2
check("the short test and the mod are sent once", [me.mods.sends.count(probe), me.mods.sends.count(mod)] == [1, 1], True)
now[0] += 5
check("the menu says that nothing answers", any("did not run" in line for line in me.mods.troubles()), True)
me.mods.change("above", "press")
check("10 metres up without the client", me.went == [(1.0, 12.0, 3.0)], True)
now[0] += 10
me.mods.tick()
check("it is sent again", me.mods.sends.count(mod), 2)
me.cs_Recharge__CheckRechargeValid(b"", mods.OURS, json.dumps({"probe": 1}), 0)
me.cs_Recharge__CheckRechargeValid(b"", mods.OURS, json.dumps({"error": "Traceback\n  somewhere\nKeyError: 'x'\n"}), 0)
now[0] += 5
check("the menu says what went wrong", "Reason: KeyError: 'x'" in me.mods.troubles(), True)
me.cs_Recharge__CheckRechargeValid(b"", mods.OURS, json.dumps({"alive": 1}), 0)
check("and nothing any more when it runs", me.mods.troubles() == [], True)
for _ in range(400):
    me.mods.tick()
    now[0] += 0.2
check("it is not sent again then", me.mods.sends.count(mod), 2)
me.mods.change("ahead", "press")
check("10 metres ahead is up to the client then", len(me.went), 1)


def fails(*rest):
    raise RuntimeError("made up")


me = player()
me.season.tick, ran = fails, []
me.mods.tick = lambda: ran.append(1)
for _ in range(10):
    for name, timed in gate.JOBS:
        if name in ("season", "mods"):
            me.work(name, timed)
check("a job that fails does not stop the mods", len(ran), 10)
check("and is told once", sum("made up" in line for line in me.lines), 1)

# only maps whose files are there: the client goes back to the title without them
me = player()
me.enter_space = lambda space, *rest: me.went.append(space)
me.enter_dungeon = lambda dungeon, *rest: me.went.append(dungeon)
me.avatar["login_step"] = 30
me.log = me.lines.append


def listed():
    lines = [line.split("|") for line in me.mods.menu().splitlines()]
    return [int(line[1][6:]) for line in lines if line[0] == "go" and line[1].startswith("place_")], [int(line[1][5:]) for line in lines if line[0] == "go" and line[1].startswith("play_")]


maps, plays = listed()
check("no map of the developers is in the menu", [number for number in maps if set(mods.spaces()[str(number)].get("packageTags") or ()) & mods.UNRELEASED] == [], True)
check("the others are", len(maps) > 120 and 1002 in maps, True)
me.mods.change("place_4003", "press")
me.mods.go({"space": 9919, "position": [0, 0, 0], "yaw": 0.0})
check("and none is gone to", me.went == [] and "not in your game files" in mods.SAID["text"], True)
me.mods.change("place_1002", "press")
check("a map that is there", me.went == [1002], True)
me.cs_Space__UploadNonexistentMap(b"", [int(number) for number, place in mods.spaces().items() if "dest1" in (place.get("packageTags") or ())])
fewer, less = listed()
check("a copy without a pack does not show its maps", 1002 not in fewer and 1001 in fewer and set(fewer) < set(maps) and set(less) < set(plays), True)
check("and the menu says so", "more maps are left out" in me.mods.menu(), True)
me.mods.change("place_1002", "press")
check("nor goes there", len(me.went), 1)
me.cs_Space__UploadNonexistentMap(b"", [])
check("with a whole copy all released ones are there", listed()[0] == maps, True)

# the client's half is one big function: a second function of the same name would take the place of the first
import ast  # noqa: E402
import collections  # noqa: E402
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server", "client", "mods.py"), encoding="utf-8") as f:
    parts = next(part for part in ast.parse(f.read()).body if getattr(part, "name", "") == "_install").body
names = collections.Counter(part.name for part in parts if isinstance(part, ast.FunctionDef))
check("no name twice in the client's half", [name for name, times in names.items() if times > 1] == [], True)
done()
