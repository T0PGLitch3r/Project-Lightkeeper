"""The loadout editor (server/loadouts.py) without the game: python -I tools/test_loadouts.py [folder with the tables]"""
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # last: tools/dis.py is not the dis of Python
from simfight import check, combat, done, gate, session

import artifacts
import characters
import loadouts
import mods
import rewards

mods.keep = lambda *rest: None
ROLE = characters.WOLF
OTHER = next(role for role in characters.everybody() if role != ROLE)


def player():
    me = session(ROLE)
    avatar = me.avatar
    avatar.update(roleid="77", name="A", role=ROLE)
    props = {**me.characters.props("77", ROLE)}
    for what in (me.relics.props if hasattr(me.relics, "props") else None, me.rewards.props):
        if what:
            props.update(what(props) or {})
    me.weapons = props["Backpack_weaponData"]
    me.characters.equips = {role: dict(data["equips"]) for role, data in props["Role_roleData"].items()}
    me.characters.wear()
    me.settled = True
    return me


def ids(me):
    lines = []
    me.loadouts.rows(lambda *fields: lines.append([str(one) for one in fields]))
    return [line[1] for line in lines if len(line) > 2 and line[1].startswith("lo_")], lines


def pick(me, name, value="press"):
    """As the menu does it: only what is there, and nothing that would break a line or an address."""
    there, _ = ids(me)
    check(f"{name} is in the menu and fits its field", name in there and len(name) < 64 and all(one.isalnum() or one == "_" for one in name), True)
    me.mods.change(name, value)


def last():
    return mods.SAID["text"]


me = player()
there, lines = ids(me)
check("the page has weapons, artifacts and saved ones", {"lo_open_gun_kinetic", "lo_open_gun_energy", "lo_open_art_4", "lo_save"} <= {*there}, True)
check("every line has what the menu needs", all(line[0] in ("head", "note", "info", "toggle", "button", "slider", "search", "go") for line in lines), True)

# every weapon that there is can be taken, and has its perks, stars and level there
for slot in loadouts.SLOTS:
    good = 0
    for weapon in loadouts.guns()[slot]:
        me.loadouts.desk = "gun", slot
        me.mods.change(f"lo_new_{weapon}", "press")
        good += me.weapons[me.characters.equips[ROLE][slot]]["weaponID"] == weapon and me.loadouts.desk is None and len(ids(me)[0]) > 8
    check(f"all of {slot}", good, len(loadouts.guns()[slot]))
count = len(me.rewards.bags["bagWeapon"])
me.mods.change("lo_new_" + loadouts.guns()["kinetic"][0], "press")
check("one that he has is not made twice", len(me.rewards.bags["bagWeapon"]), count)

gun = next(one for one in loadouts.guns()["kinetic"] if len(loadouts.pools({"weaponID": one})) == 2 and len(loadouts.pools({"weaponID": one})[1]) > 1)
pick(me, "lo_open_gun_kinetic")
pick(me, f"lo_new_{gun}")
uid, weapon = me.loadouts.weapon("kinetic")
wanted = next(one for one in loadouts.pools(weapon)[1] if one != weapon["perkList"][1])
pick(me, "lo_open_perk_kinetic_1")
pick(me, f"lo_perk_kinetic_1_{wanted}")
check("another perk", weapon["perkList"][1] == wanted and len(weapon["perkList"]) == 2, True)
me.mods.change("lo_perk_kinetic_1_nonsense", "press")
check("not one that this weapon cannot have", weapon["perkList"][1] == wanted, True)
pick(me, "lo_level_kinetic", "80")
check("gear level", weapon["level"], 80)
pick(me, "lo_stars_kinetic", "5")
check("stars", weapon["enhanceLevel"], 5)
pick(me, "lo_level_kinetic", "10")
check("no more stars than the level allows", (weapon["level"], weapon["enhanceLevel"]) == (10, 0), True)
pick(me, "lo_level_kinetic", "77")
check("the nearest level that there is", weapon["level"] in loadouts.levels(weapon), True)

for place in (1, 2, 3):
    data = loadouts.fitting(weapon, place)[0]
    pick(me, f"lo_open_mod_kinetic_{place}")
    pick(me, f"lo_mod_kinetic_{place}_{data['id']}")
    check(f"mod {place}", place in me.weaponry.fitted(weapon) or "only have one" in last(), True)
fitted = dict(weapon["moduleDict"])

for place in artifacts.SLOTS:
    pick(me, f"lo_open_art_{place}")
    pick(me, next(one for one in ids(me)[0] if one.startswith(f"lo_make_{place}_")))
worn = dict(me.artifacts.places(ROLE))
check("four artifacts", len(worn), 4)

pick(me, "lo_save")
first = me.loadouts.saved[0]
check("saved", first["weapons"]["kinetic"] == uid and first["artifacts"] == worn, True)

# something else in every place, then the saved one again
pick(me, "lo_open_mod_kinetic_1")
pick(me, "lo_mod_kinetic_1_0")
check("no mod", 1 in me.weaponry.fitted(weapon), False)
me.mods.change("lo_perk_kinetic_1_" + next(one for one in loadouts.pools(weapon)[1] if one != wanted), "press")
me.mods.change("lo_new_" + loadouts.guns()["kinetic"][3], "press")
pick(me, "lo_open_art_2")
pick(me, "lo_off_2")
check("an artifact off", len(me.artifacts.places(ROLE)), 3)
pick(me, "lo_open_role")
pick(me, f"lo_role_{OTHER}")
check("another character", me.characters.role == OTHER, True)
pick(me, "lo_save")
pick(me, "lo_use_0")
check("everything as it was", (me.characters.role, me.characters.equips[ROLE]["kinetic"], dict(me.artifacts.places(ROLE)), weapon["perkList"][1],
                               dict(weapon["moduleDict"])) == (ROLE, uid, worn, wanted, fitted), True)
check("and it says so", last() == "Loadout 1 is on", True)

# something of it is gone
me.weapons.pop(uid)
me.characters.equips[ROLE]["kinetic"] = next(iter(me.weapons))
me.mods.change("lo_use_0", "press")
check("what is gone is told", "gone" in last(), True)
pick(me, "lo_replace", "1")
pick(me, "lo_use_0")
check("replaced", me.loadouts.saved[0]["weapons"]["kinetic"] != uid and len(me.loadouts.saved) == 2 and not me.loadouts.modes["replace"], True)
pick(me, "lo_remove", "1")
pick(me, "lo_use_0")
check("removed", len(me.loadouts.saved), 1)
pick(me, "lo_best")
check("the best artifacts", len(me.artifacts.places(ROLE)), 4)
me.loadouts.desk = "perk", "kinetic", 9
check("a list that is not there any more goes back to the page", "lo_save" in ids(me)[0] and me.loadouts.desk is None, True)
# the pictures of what he is on
def seen(line):
    me.mods.change("look", line)
    return me.loadouts.pictures


for slot in loadouts.SLOTS:
    me.loadouts.desk = "gun", slot
    rows = [one for one in ids(me)[0] if one.startswith(("lo_gun_", "lo_new_"))]
    check(f"every line of the {slot} weapons has its picture", all(len(seen(one)) == 1 and seen(one)[0][0].endswith("_bigsize") and seen(one)[0][1] for one in rows), True)
me.loadouts.desk = None
check("the weapon that he carries", seen("lo_open_gun_kinetic") == seen("lo_open_perk_kinetic_0") == seen("lo_gun_" + me.loadouts.weapon("kinetic")[0]) != [], True)
for desk in (("art", 1), ("mod", "kinetic", 1)):
    me.loadouts.desk = desk
    rows = [one for one in ids(me)[0] if one.startswith(("lo_art_", "lo_make_", "lo_mod_")) and not one.endswith("_0")]
    check(f"every line of {desk[0]} has its picture", bool(rows) and all(len(seen(one)) == 1 for one in rows), True)
me.loadouts.desk = None
check("a saved one: both weapons and the artifacts", len(seen("lo_use_0")) >= 2, True)
check("none for other lines", not any(seen(one) for one in ("0", "god", "lo_back", "lo_save", "lo_use_99", "lo_gun_nothing", "lo_new_nothing", "lo_mod_kinetic_1_0", "lo_", "")), True)
said = []
me.mods.sent, me.mods.say, me.mods.asks = True, lambda **what: said.append(what.get("do")), 9
seen("lo_open_gun_kinetic")
me.mods.tick()
me.mods.at = 0
me.mods.tick()
check("the client hears it once", [one for one in said if one] == [["show", me.loadouts.pictures]], True)
me.mods.at, me.mods.shown = 0, (me.mods.shown[0], 0.0)
me.mods.tick()
check("again now and then", len([one for one in said if one]), 2)
seen("0")
me.mods.at = 0
me.mods.tick()
check("and when it is over", said[-1] == ["show", []], True)
me.loadouts.refused = lambda: mods.FIRST
check("not in the first mission", ids(me)[0] == [], True)
check("the texts to ask for are numbers", len(loadouts.words()) > 300 and all(one.isdigit() for one in loadouts.words()), True)
done()
