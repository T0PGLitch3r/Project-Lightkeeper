"""Where one may call the Sparrow (server/sparrow.py) without the game: python -I tools/test_sparrow.py [folder with the tables]"""
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: tools/dis.py is not the dis of Python
from simfight import check, combat, done, session
import mods

HAVEN, JIANGSHI, NOWHERE = 100101, 100201, 1
spaces, dungeons = combat.table("SpaceData"), combat.table("DungeonData")


def calls(spaceno, dungeon=None, lend=False):
    """Whether he has a Sparrow after calling one there."""
    me = session()
    me.spaceno, me.dungeon, made = spaceno, dungeon, []
    me.create_in_space = lambda kind, *rest, **more: made.append(kind) or b"S" * 16
    if lend:
        me.sparrow.lend()
    else:
        me.cs_Vehicle__Summon(me.avatar_id, {"charid": "v1001", "summonPos": [0.0, 0.0, 0.0], "summonDir": 0.0})
    return made == ["SparrowVehicle"] and me.sparrow.eid is not None


def dungeon(vehicle, allowed):
    """One with this column in a place that allows a Sparrow, or not."""
    return next((int(row["spaceno"]), int(n)) for n, row in dungeons.items() if row.get("vehicle") == vehicle
                and bool(spaces.get(str(row.get("spaceno")), {}).get("enableCallVehicle")) == allowed and str(row.get("spaceno")) in spaces)


mods.keep = lambda *rest: None  # the player's own settings stay as they are
mods.STATE["ride"] = 0
check("not in Haven, as in the game", calls(HAVEN), False)
mods.STATE["ride"] = 1
check("in Haven with the mod", calls(HAVEN), True)
in_haven = next(int(n) for n, row in dungeons.items() if spaces.get(str(row.get("spaceno")), {}).get("NonCombatArea") and row.get("vehicle") == 1)
check("not in a mission there", calls(int(dungeons[str(in_haven)]["spaceno"]), in_haven), False)
check("in Jiangshi", calls(JIANGSHI), True)
check("a dungeon where one can", calls(*dungeon(0, True)), True)
check("a dungeon that forbids it", calls(*dungeon(1, True)), False)
check("a place that forbids it", calls(*dungeon(0, False)), False)
check("a place that is not in the tables", calls(NOWHERE), True)
check("an unknown place still respects a dungeon ban", calls(NOWHERE, dungeon(1, True)[1]), False)
check("a mission lends him one anywhere", calls(HAVEN, lend=True), True)
me = session()
me.spaceno, me.dungeon, me.settled, me.position, me.yaw = HAVEN, None, True, (1.0, 2.0, 3.0), 0.0
me.create_in_space = lambda *rest, **more: b"S" * 16
menu = mods.Mods(me) if not hasattr(me, "mods") else me.mods
menu.change("sparrow", "press")
check("the button of the menu calls one", me.sparrow.eid == b"S" * 16, True)
me.sparrow.ride("S" * 16)
check("he sits on it", me.sparrow.ridden == b"S" * 16, True)
menu.change("sparrow", "press")
check("the button lets him get off", (me.sparrow.eid is not None, me.sparrow.ridden) == (True, None), True)
me.sparrow.send_away()
menu.change("ride", "0")
menu.change("sparrow", "press")
check("no button where the game has no Sparrow", me.sparrow.eid is None, True)
done()
