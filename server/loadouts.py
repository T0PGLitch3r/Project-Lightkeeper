"""The page Loadout of the mod menu (docs/mod_menu.md): the character, his weapons with their perks, mods, stars and gear level, his four artifacts, and
all of that saved under a number, to put it on again at once. The game itself has no loadouts.

Everything goes the way that the client's own calls go (characters.equip, weaponry.change and fit, artifacts.put_on), so the game shows it like
anything else that the player does in his inventory. What he picks and does not own yet, he gets for good.

A menu line that is picked comes to `change` with its id, without "lo_". `desk` is the list that is open: a tuple such as ("perk", "kinetic", 1), or None for
the page itself."""
import collections
import functools

import artifacts
import combat
import gate
import mods
import osiris
import rewards
import weaponry

SLOTS = {"kinetic": "Primary weapon", "energy": "Power weapon"}
PLACES = {place: f"Artifact {place}" for place in artifacts.SLOTS}
QUALITY = {3: "Rare", 4: "Legendary", 5: "Mythic", 6: "Exotic"}
GUNS = 300, 310  # ItemData.itemType of weapons that a player can have
BEST = 6  # ItemData.quality: the other artifacts are the same ones, only weaker
MOST = 40  # loadouts


def item(number):
    return rewards.entry("ItemData", number)


def named(number, fallback):
    """What a text of the tables is in the player's language, once the client has said it (mods.learn)."""
    return mods.word(number) or mods.clean(fallback)


def gun(weapon_id):
    data = combat.table("WeaponData").get(weapon_id, {})
    return named(item(data.get("itemID")).get("name"), data.get("name") or weapon_id)


def perk(number):
    return named(combat.table("PerkItemData").get(str(number), {}).get("perkName"), f"Perk {number}")


@functools.lru_cache(1)
def guns():
    """{slot: [weapon]} of all that a player can have."""
    found = {slot: [] for slot in SLOTS}
    for weapon, data in combat.table("WeaponData").items():
        kind = item(data.get("itemID"))
        if kind.get("itemType") in GUNS and kind.get("isPublish") and data.get("energyType") in (1, 2):
            found[gate.weapon_slot(weapon)].append(weapon)
    return found


def pools(weapon):
    """Which perks a weapon can have, for each of its places: [[perk]]."""
    keys = [key for key, _ in combat.table("WeaponData").get(weapon["weaponID"], {}).get("AccPerk") or []]
    found = [[str(one["perkID"]) for one in rewards.entry("PerkDropData", key).get("PerkDropGroup") or [] if one.get("perkID")] for key in keys]
    return [list(dict.fromkeys(pool)) for pool in found if pool]


def perks_of(weapon):
    """Those that it has, with the first one of each place where it has none: the weapons that a character begins with."""
    have = [str(one) for one in weapon.get("perkList", ())]
    return [have[n] if n < len(have) else pool[0] for n, pool in enumerate(pools(weapon))]


def levels(weapon):
    """The gear levels that there are for it, up to this season."""
    table = combat.table("WeaponLevelData").get(weaponry.quality(weapon), {})
    return sorted(int(level) for level, data in table.items() if data.get("seasonID", 0) <= gate.SEASON)


def fitting(weapon, slot):
    """The kinds of mods for this slot of it: [data of WeaponModuleData], the best first."""
    kind = combat.table("WeaponData").get(weapon["weaponID"], {}).get("gunType")
    return sorted((data for data in combat.table("WeaponModuleData").values() if data.get("slot") == slot and kind in data.get("weaponType", [kind])),
                  key=lambda data: (-data["quality"], named(data.get("name"), data["id"])))


class Loadouts:
    def __init__(self, session):
        self.session = session
        self.desk = None
        self.modes = {"replace": 0, "remove": 0}  # what the next pick of a saved one does
        self.pictures = []  # of the menu line that he is on: [[icon, quality]]; the client's half shows them (mods.tick)

    @property
    def saved(self):
        """[{role, weapons: {slot: uid}, tuned: {uid: {perks, mods}}, artifacts: {place: uid}}], in the save of the character."""
        return self.session.avatar.setdefault("loadouts", [])

    @property
    def role(self):
        return self.session.characters.role

    def refused(self):
        """Why nothing can be changed right now, or None."""
        s = self.session
        if s.beginner:
            return mods.FIRST
        if s.race.data:
            return "Not in a race"
        return None

    def weapon(self, slot):
        """(uid, record) of what he carries there, or (None, None)."""
        uid = self.session.characters.equips.get(self.role, {}).get(slot)
        return (uid, self.session.weapons[uid]) if uid in self.session.weapons else (None, None)

    # ---- what he looks at ----
    def look(self, line):
        """The menu line that he is on, with its "lo_"; anything else: none."""
        head, _, name = line.partition("_")
        self.pictures = []
        if head == "lo" and not self.refused():
            try:
                self.pictures = self.seen(*name.removeprefix("open_").split("_"))
            except (LookupError, TypeError, AttributeError, ValueError):  # it has none, or has gone in the meantime
                pass

    def seen(self, what, *rest):
        s, owned = self.session, self.session.artifacts.owned

        def weapon(kind):
            data = item(combat.table("WeaponData")[kind]["itemID"])
            return [data["icon"] + "_bigsize", data.get("quality", 0)]  # ItemUtil.GetWeaponBigIcon

        def artifact(uid):
            data = artifacts.module(owned[uid])
            return [data["icon"], data.get("quality", 0)]
        if what == "new":
            return [weapon("_".join(rest))]
        if what == "gun" and rest[0] in s.weapons:
            return [weapon(s.weapons[rest[0]]["weaponID"])]
        if what == "mod":
            carried = self.weapon(rest[0])[1]
            kind = int(rest[2]) if len(rest) > 2 else s.weaponry.fitted(carried)[int(rest[1])]["id"]
            data = weaponry.kind({"id": kind})
            return [[data["icon"], data.get("quality", 0)]]
        if what in ("gun", "level", "stars", "perk"):
            return [weapon(self.weapon(rest[0])[1]["weaponID"])]
        if what == "make":
            data = item(int(rest[1]))
            return [[data["icon"], data.get("quality", 0)]]
        if what in ("art", "off"):
            return [artifact(rest[1] if len(rest) > 1 else s.artifacts.places(self.role)[rest[0]])]
        if what == "use":
            one = self.saved[int(rest[0])]
            return [*(weapon(s.weapons[uid]["weaponID"]) for uid in one["weapons"].values() if uid in s.weapons),
                    *(artifact(uid) for _, uid in sorted(one["artifacts"].items()) if uid in owned)]
        return []

    # ---- what he picks ----
    def change(self, name, value):
        what, *rest = name.split("_")
        if what in self.modes:
            on = int(float(value)) if value != "press" else 1 - self.modes[what]
            self.modes.update(dict.fromkeys(self.modes, 0))
            self.modes[what] = on
        elif what == "back":
            self.desk = None
        elif what == "open":
            self.desk = rest[0], *(int(one) if one.isdigit() else one for one in rest[1:])
        elif problem := self.refused():
            mods.tell(problem)
        else:
            getattr(self, "do_" + what)(*rest, *(() if value == "press" else (value,)))

    def do_role(self, role):
        s = self.session
        if s.avatar.get("lent"):
            return mods.tell("This mission is played as a certain character")
        s.characters.take(role)
        self.desk = None

    def hold(self, uid):
        """After a change to a weapon: he takes it anew, so that the magazine and the server's side of its perks are right."""
        for slot, (worn, _) in self.session.equipped.items():
            if worn == uid:
                self.session.take(slot, uid)
                break

    def do_gun(self, uid):
        """One that he has."""
        self.session.rewards.put_on(uid, self.role)
        self.desk = None

    def do_new(self, *weapon):
        """One of all that there are: his own, if he has it."""
        weapon = "_".join(weapon)
        s, number = self.session, combat.table("WeaponData").get(weapon, {}).get("itemID")
        mine = [uid for uid in s.rewards.bags.get("bagWeapon", {}) if s.weapons.get(uid, {}).get("weaponID") == weapon]
        uid = max(mine, key=lambda one: s.weaponry.power(s.weapons[one]), default=None) or s.rewards.add_record(rewards.WEAPON, number, s.rewards.gear())
        if uid is None:
            return mods.tell("Nothing is known about that weapon")
        s.rewards.tell()
        self.do_gun(uid)
        gate.DB.save()

    def do_level(self, slot, value):
        uid, weapon = self.weapon(slot)
        if weapon and (there := levels(weapon)):
            level = min(there, key=lambda one: abs(one - float(value)))
            if level != weapon["level"]:
                stars = min(weapon["enhanceLevel"], weaponry.most_stars({**weapon, "level": level}))
                self.session.weaponry.change(uid, level=level, exp=0, enhanceLevel=stars)

    def do_stars(self, slot, value):
        uid, weapon = self.weapon(slot)
        if weapon:
            stars = max(0, min(int(float(value)), weaponry.most_stars(weapon)))
            if stars != weapon["enhanceLevel"]:
                self.session.weaponry.change(uid, enhanceLevel=stars)

    def tune(self, uid, perks):
        """These perks, if this weapon can have them."""
        weapon = self.session.weapons[uid]
        there = pools(weapon)
        if len(perks) == len(there) and all(one in pool for one, pool in zip(perks, there)) and perks != weapon.get("perkList"):
            self.session.weaponry.change(uid, perkList=list(perks))
            self.hold(uid)

    def do_perk(self, slot, number, *chosen):
        uid, weapon = self.weapon(slot)
        if weapon:
            perks = perks_of(weapon)
            perks[int(number)] = "_".join(chosen)
            self.tune(uid, perks)
        self.desk = None

    def do_mod(self, slot, place, number):
        """A mod of this kind, one that he has or a new one; 0: none."""
        s, place, number = self.session, int(place), int(number)
        uid, weapon = self.weapon(slot)
        self.desk = None
        if not weapon:
            return None
        if not number:
            return s.weaponry.fit(uid, place, "")
        data = next((data for data in fitting(weapon, place) if data["id"] == number), None)
        if data is None:
            return None
        if any(weaponry.adept(other) for where, other in s.weaponry.fitted(weapon).items() if where != place) and weaponry.adept({"id": number}):
            return mods.tell("A weapon can only have one mod of this kind")
        mine = [one for one, mod in s.weaponry.mods.items() if mod["id"] == number]
        mod = max(mine, key=lambda one: weaponry.mod_power(s.weaponry.mods[one]), default=None) or s.rewards.add_record(rewards.MOD, data["itemID"], 1)
        s.rewards.tell()
        if mod:
            s.weaponry.fit(uid, place, mod)
        return gate.DB.save()

    def wear(self, place, uid):
        s = self.session
        if before := s.artifacts.put_on(self.role, {place: uid}):
            s.artifacts.answer(self.role, "PutOnRefresh", place, uid, before[place])

    def bare(self, place):
        s = self.session
        if before := s.artifacts.put_off(self.role, place):
            s.artifacts.answer(self.role, "PutOffRefresh", place, before[place])

    def do_art(self, place, uid):
        self.wear(int(place), uid)
        self.desk = None

    def do_off(self, place):
        self.bare(int(place))
        self.desk = None

    def do_make(self, place, number):
        """One of all the artifacts that there are, new, as good as his team level allows."""
        s = self.session
        uid = s.rewards.add_record(rewards.ARTIFACT, int(number), s.rewards.gear(), exact=True)
        s.rewards.tell()
        if uid:
            self.do_art(place, uid)
        gate.DB.save()

    def worth(self, uid):
        return rewards.worth(self.session.artifacts.owned[uid])[0]

    def do_best(self):
        """The best of his own artifacts for each place that no other character wears."""
        mine = self.session.artifacts
        for place in PLACES:
            free = [uid for uid, one in mine.owned.items() if artifacts.module(one).get("slotID") == place
                    and all(role == self.role for role, _ in mine.wearers(uid))]
            if free and (best := max(free, key=self.worth)) != mine.places(self.role).get(str(place)):
                self.wear(place, best)
        mods.tell("Your best artifacts are on")

    # ---- saved ones ----
    def now(self):
        s, worn = self.session, {slot: self.weapon(slot)[0] for slot in SLOTS}
        worn = {slot: uid for slot, uid in worn.items() if uid}
        return {"role": self.role, "weapons": worn, "artifacts": dict(s.artifacts.places(self.role)),
                "tuned": {uid: {"perks": list(s.weapons[uid].get("perkList", ())), "mods": {str(k): v for k, v in s.weapons[uid].get("moduleDict", {}).items()}}
                          for uid in worn.values()}}

    def do_save(self):
        if len(self.saved) >= MOST:
            return mods.tell(f"There are {MOST} already. Replace or remove one")
        self.saved.append(self.now())
        gate.DB.save()
        return mods.tell(f"Saved as loadout {len(self.saved)}")

    def do_use(self, number):
        number = int(number)
        if number >= len(self.saved):
            return None
        if self.modes["remove"] or self.modes["replace"]:
            if self.modes["remove"]:
                del self.saved[number]
            else:
                self.saved[number] = self.now()
            mods.tell(f"Loadout {number + 1} is {'gone' if self.modes['remove'] else 'replaced'}")
            self.modes.update(replace=0, remove=0)
            return gate.DB.save()
        return self.put_on(self.saved[number], number + 1)

    def put_on(self, one, number):
        s, missing = self.session, 0
        if one["role"] != self.role:
            if s.avatar.get("lent"):
                return mods.tell("This mission is played as a certain character")
            s.characters.take(one["role"])
            if one["role"] != self.role:
                return mods.tell("That character is not there")
        for slot, uid in one["weapons"].items():
            if uid not in s.weapons:
                missing += 1
                continue
            if self.weapon(slot)[0] != uid:
                s.characters.equip(self.role, slot, uid)
            tuned = one.get("tuned", {}).get(uid, {})
            if tuned.get("perks"):
                self.tune(uid, tuned["perks"])
            fitted = {int(place): mod for place, mod in s.weapons[uid].get("moduleDict", {}).items()}
            wanted = {int(place): mod for place, mod in tuned.get("mods", {}).items() if mod in s.weaponry.mods}
            for place in [place for place in fitted if fitted[place] != wanted.get(place)]:  # first out: only one of the rare ones fits at a time
                s.weaponry.fit(uid, place, "")
            for place, mod in wanted.items():
                if fitted.get(place) != mod:
                    s.weaponry.fit(uid, place, mod)
        for place in PLACES:
            uid, now = one["artifacts"].get(str(place)), s.artifacts.places(self.role).get(str(place))
            if uid and uid not in s.artifacts.owned:
                missing += 1
            elif uid != now:
                self.wear(place, uid) if uid else self.bare(place)
        gate.DB.save()
        return mods.tell(f"Loadout {number} is on" + (f". {missing} of its things {'is' if missing == 1 else 'are'} gone" if missing else ""))

    # ---- the page ----
    def about(self, weapon):
        """The short line about a weapon."""
        stars = weapon["enhanceLevel"]
        return ", ".join([QUALITY.get(item(rewards.item_of("weapons", weapon)).get("quality"), ""), f"gear {weapon['level']}", f"{stars} star{'s' * (stars != 1)}",
                          *map(perk, weapon.get("perkList", ()))]).lstrip(", ")

    def artifact(self, uid):
        one = self.session.artifacts.owned[uid]
        return named(artifacts.module(one).get("name"), one["id"]), f"gear {one['level']}, {sum(artifacts.points([one]).values())} points"

    def rows(self, add):
        if problem := self.refused():
            return add("note", problem)
        if self.desk:
            try:
                return getattr(self, "list_" + self.desk[0])(add, *self.desk[1:])
            except (LookupError, TypeError, AttributeError, ValueError):  # what it was about has gone in the meantime
                self.desk = None
        s = self.session
        add("head", "Character")
        add("button", "lo_open_role", self.called(self.role), "change")
        for slot, title in SLOTS.items():
            add("head", title)
            uid, weapon = self.weapon(slot)
            add("button", f"lo_open_gun_{slot}", gun(weapon["weaponID"]) if weapon else "None", "change")
            if not weapon:
                continue
            if there := levels(weapon):
                add("slider", f"lo_level_{slot}", "Gear level", weapon["level"], there[0], there[-1], 1, "")
            if (most := weaponry.most_stars(weapon)) and weaponry.stars(weapon, 1, 1):
                add("slider", f"lo_stars_{slot}", "Stars", weapon["enhanceLevel"], 0, most, 1, "")
            elif weapon["level"] < 15:
                add("note", "Stars come with a higher gear level.")
            for number, one in enumerate(perks_of(weapon)):
                add("button", f"lo_open_perk_{slot}_{number}", f"Perk: {perk(one)}", "change")
            fitted = s.weaponry.fitted(weapon)
            for place in (1, 2, 3):
                if fitting(weapon, place):
                    what = named(weaponry.kind(fitted[place]).get("name"), fitted[place]["id"]) if place in fitted else "none"
                    add("button", f"lo_open_mod_{slot}_{place}", f"Mod {place}: {what}", "change")
        add("head", "Artifacts")
        worn = s.artifacts.places(self.role)
        for place, title in PLACES.items():
            uid = worn.get(str(place))
            add("button", f"lo_open_art_{place}", f"{place}: {self.artifact(uid)[0] if uid in s.artifacts.owned else 'none'}", "change")
        add("button", "lo_best", "Put on my best artifacts", "")
        add("head", "Saved loadouts")
        add("button", "lo_save", "Save what I wear now", "")
        if self.saved:
            add("toggle", "lo_replace", "Replace the next one I pick", self.modes["replace"], "")
            add("toggle", "lo_remove", "Remove the next one I pick", self.modes["remove"], "")
        for number, one in enumerate(self.saved):
            names = [gun(s.weapons[uid]["weaponID"]) if uid in s.weapons else "gone" for uid in one["weapons"].values()]
            add("go", f"lo_use_{number}", f"{number + 1}. {self.called(one['role'])}", ", ".join([*names, f"{len(one['artifacts'])} artifacts"]))
        return None

    def called(self, role):
        data = combat.table("RoleData").get(role, {})
        return named(data.get("name"), data.get("sortName") or role)

    def begin(self, add, title):
        add("button", "lo_back", "Back", title)
        add("search", "Search")
        if mods.TOUCH and self.desk[0] in ("gun", "mod", "art"):
            add("note", "Tap once to see it, and again to take it.")

    def list_role(self, add):
        self.begin(add, "Character")
        add("head", "Characters")
        there = [role for role in self.session.characters.equips if role != osiris.ROLE or osiris.on()]
        for role in sorted(there, key=self.called):
            add("go", f"lo_role_{role}", self.called(role), "now" if role == self.role else "")

    def list_gun(self, add, slot):
        s, worn = self.session, self.weapon(slot)[0]
        self.begin(add, SLOTS[slot])
        mine = [uid for uid in s.rewards.bags.get("bagWeapon", {}) if uid in s.weapons and gate.weapon_slot(s.weapons[uid]["weaponID"]) == slot]
        add("head", "Yours")
        for uid in sorted(mine, key=lambda one: -s.weaponry.power(s.weapons[one])):
            add("go", f"lo_gun_{uid}", gun(s.weapons[uid]["weaponID"]) + (" (now)" if uid == worn else ""), self.about(s.weapons[uid]))
        add("head", "Every weapon in the game")
        for quality, name, weapon in sorted((-item(combat.table("WeaponData")[one]["itemID"]).get("quality", 0), gun(one), one) for one in guns()[slot]):
            add("go", f"lo_new_{weapon}", name, QUALITY.get(-quality, ""))

    def list_perk(self, add, slot, number):
        _, weapon = self.weapon(slot)
        self.begin(add, gun(weapon["weaponID"]))
        add("head", f"Perk {number + 1}")
        for one in pools(weapon)[number]:
            add("go", f"lo_perk_{slot}_{number}_{one}", perk(one), "now" if one == perks_of(weapon)[number] else "")

    def list_mod(self, add, slot, place):
        _, weapon = self.weapon(slot)
        self.begin(add, gun(weapon["weaponID"]))
        add("head", f"Mod {place}")
        now, have = self.session.weaponry.fitted(weapon).get(place), collections.Counter(mod["id"] for mod in self.session.weaponry.mods.values())
        add("go", f"lo_mod_{slot}_{place}_0", "No mod", "")
        for data in fitting(weapon, place):
            about = [QUALITY.get(data["quality"], ""), "now" if now and now["id"] == data["id"] else "yours" if have[data["id"]] else ""]
            add("go", f"lo_mod_{slot}_{place}_{data['id']}", named(data.get("name"), data["id"]), ", ".join(filter(None, about)))

    def list_art(self, add, place):
        mine = self.session.artifacts
        worn = mine.places(self.role).get(str(place))
        self.begin(add, PLACES[place])
        add("head", "Yours")
        if worn:
            add("go", f"lo_off_{place}", "Take it off", "")
        for uid in sorted((uid for uid, one in mine.owned.items() if artifacts.module(one).get("slotID") == place), key=lambda one: -self.worth(one)):
            name, about = self.artifact(uid)
            others = [self.called(role) for role, _ in mine.wearers(uid) if role != self.role]
            add("go", f"lo_art_{place}_{uid}", name + (" (now)" if uid == worn else ""), about + (f", worn by {others[0]}" if others else ""))
        add("head", "Every artifact, as a new one")
        for name, number in sorted((named(data.get("name"), data["id"]), data["itemID"]) for data in combat.table("ArtifactModuleLaunchData").values()
                                   if data["slotID"] == place and data["quality"] == BEST):
            add("go", f"lo_make_{place}_{number}", name, "")


def words():
    """The texts that the client has to say for this page: their numbers."""
    found = {item(combat.table("WeaponData")[one]["itemID"]).get("name") for some in guns().values() for one in some}
    found |= {perk_data.get("perkName") for one in (one for some in guns().values() for one in some) for pool in pools({"weaponID": one})
              for perk_data in (combat.table("PerkItemData").get(str(number), {}) for number in pool)}
    for table in "WeaponModuleData", "ArtifactModuleLaunchData":
        found |= {data.get("name") for data in combat.table(table).values()}
    found |= {data.get("name") for role, data in combat.table("RoleData").items() if data.get("isFormal")}
    return sorted(str(one) for one in found if one and str(one).isdigit())
