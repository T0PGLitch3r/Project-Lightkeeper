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
done()
