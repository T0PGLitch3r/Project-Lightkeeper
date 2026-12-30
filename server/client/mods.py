"""The half of the mod menu that runs inside the client. server/mods.py sends it (as mods.json, which tools/clientmods.py makes from this
file), and after that only short messages: LKM('{"fly": 1}'). It uses the client's own ways: its flight for the cameras of the developers
(PlayerBehavior.controlMode), its character controller, camera and clock. Nothing of the game is changed on the disk, and all of it is gone
when the game ends. Its Python knows no `~x`, no `+x` and no `a, *b = c` (clientcode.py)."""


def _install():
    import builtins
    import json
    import math
    import re
    import sys
    import time

    import Core.Timer.FrameTimerManager as FrameTimer
    import Game.Game as G
    import MEngine
    import MRender
    import MType

    old, before = builtins.__dict__.get("LKM_STATE"), {}
    if old:  # an older one of ours is still running: it stops, and this one goes on with what was switched on
        before = dict(old.get("want", {}))
        old["over"] = True
        try:
            old["stop"]()
        except BaseException:  # noqa: BLE001
            pass
    KEY, TOP = "lk_menu", 99
    want = {"fly": 0, "noclip": 0, "flyspeed": 18.0, "speed": 1.0, "fovon": 0, "fov": 95.0, "size": 1.0, "skate": 0, "skatespeed": 24.0,
            "noturn": 0, "whole": 0, "apart": [], "lift": 0, "fast": 0, "free": 0, "ride": 0, "spare": 0, "least": 0}
    mem = {"player": None, "flying": False, "fov": False, "speed": False, "size": 1.0, "slow": 0.0, "errors": 0, "swing": 0.0, "glide": None,
           "ground": 0.0, "open": False, "over": False,
           "visit": None, "full": False, "held": {}, "leaving": {}, "left": {}, "spots": {}, "swap": 0.0, "tidied": 0.0, "skipped": set(), "world": 0.0, "checked": 0.0, "told": None, "frame": 0.0, "last": 0.0,
           "shop": None, "free": None, "swapped": [], "ride": None, "keys": None, "shown": 0.0, "pictures": None, "emote": None, "way": None}
    want.update(before)
    V = MType.Vector3

    def note(what):
        """The first few errors go to the server, and to a file. This itself never fails: what comes after it would not be done."""
        mem["errors"] += 1
        if mem["errors"] <= 12:
            import traceback
            text = what + "\n" + traceback.format_exc()
            answer(error=text[-1500:])
            save("/sdcard/lightkeeper_mods.log", text + "\n", "a" if mem["errors"] > 1 else "w")

    def answer(**what):
        """To the server (mods.answered), with a call that it knows."""
        try:
            G.Player.server.CallServer("Recharge.CheckRechargeValid", "lightkeeper", json.dumps(what), 0)
        except BaseException:  # noqa: BLE001
            pass

    def save(path, text, how="w"):
        """A file for the server. Whether it worked: where the game may not write, the rest goes on."""
        try:
            f = open(path, how)
            f.write(text)
            f.close()
            return True
        except BaseException:  # noqa: BLE001
            return False

    def camera():
        return MEngine.GetGameplay().Player.Camera

    def look():
        """Where the player looks."""
        return -camera().Transform.z_axis

    # ---- fly and noclip ----
    def nothing(dt=0.0):
        """Instead of the client's own step of a flight (PlayerBehavior._FlyTick), which knows no walls and one speed."""

    def ghost(c):
        """Whether he goes through walls. The client's flag is only there after its first use."""
        return bool(getattr(c, "isGhost", False))

    def take_off(p):
        mem["flying"] = True
        p.Behavior._FlyTick = nothing
        p.NewMotion.DisableMotion(KEY, True)

    def land(p):
        mem["flying"] = False
        b, c = p.Behavior, p.CharCtrl
        b._FlyStop()
        b.__dict__.pop("_FlyTick", None)
        b.controlMode = 0
        if ghost(c):
            c.SetGhost(False)
        c.SetLinearVel(V(0, 0, 0))
        c.SetEnableGravity(KEY, True)
        c.ApplyMotion(KEY, True)
        p.NewMotion.DisableMotion(KEY, False)

    def fly(p, dt):
        on = (want["fly"] or want["noclip"]) and G.PlayerVehicle is None
        if not on:
            if mem["flying"] or KEY in p.CharCtrl.disableGravityKeys:  # or an older one of ours has left him in the air
                land(p)
            return
        if G.Controller.IsTeleporting():
            return
        if not mem["flying"]:
            take_off(p)
        b, c, keys = p.Behavior, p.CharCtrl, p.PlayerInput
        if b.controlMode != 1:
            b.controlMode = 1  # Const.CONTROL_MODE_FLY: the keys then say where to, instead of jumping and running
        if KEY not in c.disableGravityKeys:
            c.SetEnableGravity(KEY, False)
        if KEY not in c.disableMotionKeys:
            c.ApplyMotion(KEY, False)
        if ghost(c) != bool(want["noclip"]):
            c.SetGhost(bool(want["noclip"]))
        way, to, where = b.flyDir, V(0, 0, 0), look()
        if way is not None:
            if way.z:
                to = to + where * way.z
            if way.x:
                to = to + V(way.x, 0, 0).rotate(V(0, -1, 0), where.yaw)
            to.y = to.y + way.y
        if keys.lCtrlBtnDown:
            to.y = to.y - 1.0
        to.y = to.y + want["lift"]  # a phone's buttons
        if to.length > 1.0:
            to.length = 1.0
        to = to * (want["flyspeed"] * (3.0 if keys.shiftBtnDown or want["fast"] else 1.0))
        if want["noclip"]:
            c.SetLinearVel(V(0, 0, 0))
            if to.length > 0.0:
                p.translation = p.instance.Translation + to * dt
        else:
            if to.length > 74.0:
                to.length = 74.0  # CharCtrl.MaxLinearVel
            c.SetLinearVel(to)

    # ---- the Sparrow in social spaces ----
    # Two things are in the way there. On arriving the client notes that the place has no Sparrow (UIUtils.CheckDungeonCanCallVehicle), which hides it on
    # the stick and in the Ghost menu. And the key and the Ghost menu do nothing in a place without weapons (CommonFunction.SummonVehicle).
    def ride(p):
        if not want["ride"] and mem["ride"] is None and mem["keys"] is None:
            return
        from Core.Input.InputCommonFunction import CommonFunction
        from Universal.UPublic.UConst import ForbidCallVehicleReason as Why
        space, calls, keys = G.Space, p.Vehicle, CommonFunction.Instance()
        on = bool(want["ride"] and space is not None and space.IsInNonCombatArea() and not G.Controller.IsTeleporting())
        if on:
            if calls.CheckReasonInForbidCallVehicle(Why.SPACE_DUNGEON):
                calls.SetCallVehicleEnabled(True, Why.SPACE_DUNGEON)
                mem["ride"] = space.spaceid
        elif mem["ride"] is not None:
            if space is not None and space.spaceid == mem["ride"]:  # elsewhere the client has looked again by itself
                calls.SetCallVehicleEnabled(False, Why.SPACE_DUNGEON)
            mem["ride"] = None
        if mem["keys"] is not None and (not on or mem["keys"] is not keys):
            mem["keys"].__dict__.pop("SummonVehicle", None)
            mem["keys"] = None
        if on and mem["keys"] is None:
            summon = type(keys).SummonVehicle

            def armed():
                """The client's own way to call it, which hears for this moment that weapons are allowed."""
                here = G.Space
                if here is None or not here._isInNonCombatArea:
                    return summon(keys)
                here._isInNonCombatArea = False
                try:
                    return summon(keys)
                finally:
                    here._isInNonCombatArea = True
            keys.SummonVehicle = armed
            mem["keys"] = keys

    # ---- the world and the view ----
    def clock():
        scene = MEngine.GetGameplay().Scenario
        if abs(want["speed"] - 1.0) > 0.001:
            if abs(scene.Speed - want["speed"]) > 0.001:
                scene.Speed = want["speed"]
            mem["speed"] = True
        elif mem["speed"]:
            scene.Speed = 1.0
            mem["speed"] = False

    def view(p):
        k = G.CamMachine
        if want["fovon"] and not (p.Weapon.IsAiming() or p.Weapon.IsAimed() or p.Weapon.IsOpenScope()):  # the sights keep their zoom
            k.SetForceFOV(G.UserSetting.TransToVFov(want["fov"]), TOP)
            mem["fov"] = True
        elif mem["fov"]:
            k.CancelForceFOV(TOP)
            mem["fov"] = False

    def grow(p):
        """The size is only what one sees: the body that bumps into walls stays as it is, or he would get stuck in doors."""
        size = want["size"]
        if size == 1.0 and mem["size"] == 1.0:
            return
        t = p.instance.Transform
        if abs(t.scale.x - size) > 0.005:
            t.scale = V(size, size, size)
            p.instance.Transform = t
        mode = G.CamMachine.camPlacerComponent.cameraMode
        placer, offset = getattr(mode, "placer", None), getattr(mode, "targetOffsetCfg", None)
        if placer is not None and offset is not None and hasattr(placer, "TargetOffsetCfg"):
            if abs(placer.TargetOffsetCfg.y - offset.y * size) > 0.005:
                placer.TargetOffsetCfg = offset * size
                if hasattr(placer, "DistanceCfg"):
                    placer.DistanceCfg = mode.distanceCfg * size
                placer.Apply()
        mem["size"] = size

    # ---- out of bounds ----
    def borders(p):
        """The areas that want him to turn back. The server gives him none any more (mods.areas); these are what is there already."""
        logic = p.ClientOfflineLogic
        if want["noturn"]:
            made = logic.createdlandmineByVolumeMap
            if made:
                entity = type(logic).RefreshOnceOfflineVolumeData.__globals__["EntityManager"].GetEntity
                for keys in list(made.values()):
                    for number in list(keys.values()):
                        area = entity(number)
                        if area:
                            area.Destroy()
                made.clear()
            mem["open"] = True
        elif mem["open"]:
            mem["open"] = False
            logic.RefreshOnceOfflineVolumeData()

    # ---- the whole map ----
    # The client only shows what can be seen from where the player may be: it leaves out what its tables call hidden (PVS), what something
    # else covers, and every part of the map (level) whose box he is not in. Out of bounds all three are wrong, and the ground is gone.
    SIGHT, OURS = ("EnablePVS", "UsePVSData", "EnableOcclus", "EnablePreCullOccluders"), 251
    # Parts that have a time of their own, or hold no scenery. They come and go as the game wants
    APART = re.compile(r"^(\$root|\d+(_|$)|quest|pvs_|extra_|PC$)|iec|cloud|before|after|(?<!in)(?<!out)door|event|boss|giant|cutscene|movie"
                       r"|perform|dream|test", re.I)
    ROOM, SMOOTH = 3 << 20, 0.03  # kB of memory that stay free; if a frame takes longer than this (seconds), it takes its time
    TRIES = 3  # how often it asks for a part

    def world(p):
        """The world he is in, or None while there is none or a film shows another."""
        w = MEngine.GetGameplay().Scenario.ActiveWorld
        mine = p.instance.World
        return w if w is not None and mine is not None and w.Title == mine.Title else None

    def apart():
        """The parts that the game itself shows and hides, by quests, events, weather and the steps of a mission."""
        space, weather = G.Space, G.Player.Weather
        names = set(want["apart"])
        for these in (space.dynamicLevels, space.lockLevels, space.eventLevels, weather.levelStateModify, weather.sceneLevelsStateModify,
                      weather.SceneLevelVisibleData):
            names.update(these.keys() if hasattr(these, "keys") else these or ())
        data = sys.modules.get("Data.SpaceData")
        if data is not None:
            data = getattr(getattr(data, "SpaceData", None), "Data", None) or data.Data
            for number in (space.spaceno, space.destID):
                row = data.get(number) if number else None
                if row:
                    names.update((row.get("conditionLoadLevels") or {}).keys())
                    names.update(row.get("eventLevels") or ())
        return names

    def room():
        """Memory that is still free, in kB."""
        f = open("/proc/meminfo")
        lines = f.read().split("\n")
        f.close()
        for line in lines:
            if line.startswith("MemAvailable"):
                return int(line.split()[1])
        return ROOM

    def report(have, wanted, full, free=None):
        """For the menu (server/mods.py)."""
        said = {"have": have, "all": wanted, "full": full}
        if free is not None:
            said["free"] = round(free / (1 << 20), 1)
        if said != mem["told"]:
            mem["told"] = said
            save("/sdcard/lightkeeper_world.json", json.dumps(said))

    def scenery(p, now):
        if not want["whole"]:
            if mem["visit"] is not None:
                narrow(p)
            return
        if G.Controller.IsTeleporting() or G.Space is None or p.Movie.enterFullScreenMovie:  # a film needs its own parts of the map
            mem["world"] = now + 2.0
            return
        w = world(p)
        if w is None or now < mem["world"]:
            return
        if mem["visit"] != G.Space.spaceid:  # he has come to another place: nothing is held there yet
            mem.update(visit=G.Space.spaceid, held={}, leaving={}, left={}, spots={}, checked=0.0, told=None)
        if now > mem["checked"]:  # what is missing, every now and then: the game may have taken a part away or given it back to its box
            mem["checked"] = now + 2.0
            for name in SIGHT:
                if str(MRender.GetRenderOption(name)).lower() != "false":  # it answers in words
                    MRender.SetRenderOptionByTag(name, False, 100, OURS)
            mem["skipped"] = apart()
            mem["full"] = room() < ROOM
        out, held, full = mem["skipped"], mem["held"], mem["full"]
        for name in [name for name in held if name in out]:
            del held[name]  # the game has taken this one over
        wanted = [name for name in w.Levels.keys() if name not in out and not APART.search(name)]
        there, coming = set(w.GetLoadedLevelList()), set(w.GetLoadingLevelList())
        missing = [name for name in wanted if name not in there]
        if want["least"]:
            fit(p, now, w, wanted, there, coming, missing)
            return
        report(len(wanted) - len(missing), len(wanted), full)
        mem["world"] = now + (0.0 if missing and not full and mem["frame"] < SMOOTH else 1.0)
        if full:
            return
        for name in wanted:  # what is there stays
            if name in there and name not in held:
                w.EnableLevelVolume(name, False)
                held[name] = [0, now]
        if len(coming) > 3:
            return
        for name in missing:
            if name not in coming and due(name, now) and ask(w, name, now):
                return  # one at a time, ten a second

    def due(name, now):
        """Whether it is time to ask for a part (again)."""
        tries, asked = mem["held"].get(name, (0, 0.0))
        return now >= asked + 4.0 and tries <= TRIES

    def ask(w, name, now):
        """Asks for a part. Whether it did: after some times in vain the part goes back to its box."""
        tries = mem["held"].get(name, (0, 0.0))[0]
        mem["held"][name] = [tries + 1, now]
        w.EnableLevelVolume(name, tries == TRIES)
        if tries == TRIES:
            return False
        level = w.Levels[name]
        level.ForceVisible(True)
        level.EnterWorld()
        return True

    NEAR = 40.0  # metres. Closer parts always stay, and a part has to be so much closer than another to take its place

    def fit(p, now, w, wanted, there, coming, missing):
        """On a phone (want: spare, least): as much of the map as fits into its memory. If that is not all of it, the nearest parts."""
        free, at = room(), p.instance.Translation
        held, leaving, left, spots = mem["held"], mem["leaving"], mem["left"], mem["spots"]
        report(len(wanted) - len(missing), len(wanted), bool(missing) and free < want["spare"], free)
        mem["world"] = now + (0.0 if mem["frame"] < SMOOTH else 0.4)
        for name, since in list(leaving.items()):
            if name in mem["skipped"]:
                del leaving[name]
            elif name not in there or now > since + 5.0:  # it has gone, and belongs to its box again
                del leaving[name]
                left[name] = now
                w.EnableLevelVolume(name, True)
                w.Levels[name].ForceVisible(True)
        for name in wanted:  # what is there stays
            if name in there and name not in held and name not in leaving:
                w.EnableLevelVolume(name, False)
                held[name] = [0, now]
                if now < left.get(name, -60.0) + 10.0:  # he is in its box: the game had it back at once
                    spots[name] = None
        for name in [name for name in held if name in there and name not in spots][:4]:
            spots[name] = None
            spots[name] = extent(w.Levels[name])

        def far(name):
            box = spots.get(name)
            return math.hypot(max(box[0] - at.x, 0.0, at.x - box[1]), max(box[2] - at.z, 0.0, at.z - box[3])) if box else 0.0
        last = max((name for name in held if name in there), key=far, default=None)
        spare = last is not None and far(last) > NEAR
        if free < want["least"]:  # too little for the game itself
            hurry = free < want["least"] // 2
            mem["world"] = now + (0.3 if hurry else 1.5)
            if not hurry and now > mem["tidied"] + 60.0:  # as the client does when the system warns it (GameMain._SetMemoryWarnCallback)
                mem["tidied"] = now
                from Public.Utils import CommonUtil
                CommonUtil.TryGC(tryUnloadAnimations=True, clearLineCache=True)
            elif spare:
                let_go(w, last, now)
            return
        ready = [name for name in missing if name not in coming and name not in leaving and due(name, now)]
        if not ready or len(coming) > 2:
            mem["world"] = max(mem["world"], now + (0.0 if ready else 1.0))
            return
        name = min(ready, key=lambda name: far(name) if name in spots else -1.0)  # those that he has not seen yet first
        if free < want["spare"]:  # one for another
            if now < mem["swap"] or not spare or name in spots and far(name) + NEAR > far(last):
                mem["world"] = now + 1.0
                return
            mem["swap"] = now + 3.0
            let_go(w, last, now)
        ask(w, name, now)

    def extent(level):
        """Where a part of the map is: x from, x to, z from, z to; None if it holds nothing that tells."""
        xs, zs = [], []
        for number, thing in enumerate(level.RootArea.Entities):
            if number % 5 == 0:
                spot = thing.Translation
                xs.append(spot.x)
                zs.append(spot.z)
            if number > 400:
                break
        return (min(xs), max(xs), min(zs), max(zs)) if xs else None

    def let_go(w, name, now):
        """Takes a part away, as the client does (MHelper.LeaveWorld): in the next frame."""
        import Public.MHelper as MHelper
        del mem["held"][name]
        mem["leaving"][name] = now
        w.EnableLevelVolume(name, False)
        MHelper.LeaveWorld(w.Levels[name])

    def narrow(p):
        """As the game has it: every part belongs to its box again."""
        for name in SIGHT:
            MRender.ResetRenderOptionByTag(name, OURS)
        w = world(p)
        if w is not None and G.Space is not None and mem["visit"] == G.Space.spaceid:
            for name in list(mem["held"]) + list(mem["leaving"]):
                if name not in mem["skipped"]:
                    w.EnableLevelVolume(name, True)
        mem.update(visit=None, held={}, leaving={}, told=None)

    # ---- the sword ----
    LASTS = 2.4  # seconds until a push has faded away
    SWINGS, STROKES = (0, 5), ("LowerSkillCast", "Shoot")  # UConst.FireTypeEnum: the light and the heavy blow; and what he is doing then

    def glide(p, now):
        """Sword skating: a jump during or right after a swing carries him forward, and every further one makes him faster."""
        n, states = p.NewMotion, p.State
        if want["skate"] and p.Weapon.IsSword():
            if any(kind in p.SkillLite._isFireBtnDown for kind in SWINGS) or any(map(states.IsInState, STROKES)):
                mem["swing"] = now
            b = p.Behavior
            if "CmdJump" not in b.__dict__:
                jump = b.CmdJump

                def leap(*a, **k):
                    done = jump(*a, **k)
                    try:
                        push(G.Player, time.time())
                    except BaseException:  # noqa: BLE001
                        note("skate")
                    return done
                b.CmdJump = leap
        gone = mem["glide"]
        if gone:
            if p.Behavior.isLanded:
                if not mem["ground"]:
                    mem["ground"] = now
            else:
                mem["ground"] = 0.0
            if now > gone[1] or mem["ground"] and now > mem["ground"] + 0.25 or not want["skate"]:
                n.RemoveKeyMotion(gone[0])
                mem["glide"], mem["ground"] = None, 0.0

    def push(p, now):
        if not want["skate"] or not p.Weapon.IsSword() or now > mem["swing"] + 0.9:
            return
        speed, before = want["skatespeed"], mem["glide"]
        if before and now < before[1] - LASTS + 0.25:
            return  # letting go of the key is a CmdJump, too
        if before:
            p.NewMotion.RemoveKeyMotion(before[0])
            speed = min(speed * 1.6, speed + 0.5 * max(0.0, before[2] * (before[1] - now) / LASTS))
        to = look()
        to.y = 0.0
        to.length = 1.0
        _, key = p.NewMotion.NewAdditiveMotion(to, speed, -speed / LASTS, speed, 0.0, 0)
        mem["glide"], mem["ground"] = (key, now + LASTS, speed) if key else None, 0.0

    # ---- the store ----
    FREE = "TID_Shop_CSD_OG_Shop_BundleSlot_1972143983"  # the client's own word for it, in the player's language
    MANY = 99  # what one can take at a time of something without a price or a limit
    UNLOCKED = "JourneyGiftPackage", "NewbieGiftPackage", "LimitedTimeDiscount", "WeeklyMonthlySpecialOffer"  # pages whose goods wait for progress

    def table(name):
        import importlib
        m = importlib.import_module("Data." + name)
        return getattr(getattr(m, name, None), "Data", None) or m.Data

    def swap(owner, name, new):
        """Something of the client becomes ours, until put_back."""
        mem["swapped"].append((owner, name, owner.__dict__.get(name)))
        setattr(owner, name, new)

    def put_back():
        for owner, name, old in reversed(mem["swapped"]):
            try:
                if old is None:
                    delattr(owner, name)
                else:
                    setattr(owner, name, old)
            except BaseException:  # noqa: BLE001  it is gone with an older session
                pass
        mem["swapped"] = []

    def plain(row, *names):
        return {name: row[name] for name in names if row.get(name) is not None}

    def wares(goods):
        """All that the store has goes to a file that the server side reads (server/store.py): its own tables do not have it."""
        import Core.UI.UIRechargeUtils as Money
        import NewGUI.GUIView.ShopUI.ShopMonthCardUI as Card

        def presents(name):
            return {k: [row["itemID"], row["itemNum"]] for k, row in table(name).items()}

        def days(name):
            return [dict(row["items"].items()) for _, row in sorted(table(name).items())]
        fund, things, shelves = table("GrowthFundData"), table("BlackMarketerGoodsData"), table("BlackMarketerSlotData")
        found = {"goods": {k: {"page": row["pageID"], "items": row["items"], "limit": row.get("purchaseLimit"), "refresh": row.get("refreshType"),
                               "charge": row.get("rechargeID"), "prices": [row.get("price1"), row.get("price2")]} for k, row in goods.items()},
                 "silver": {row["id"]: [row["num"], row.get("extra", 0), row.get("specialNum", 0)] for row in Money.GetRechargeDataListOfNormal()},
                 "days": {7: days("NewbieBundleData"), 14: days("NewbieBundle2Data"), 15: days("NewbieBundle3Data")},
                 "daily": dict(Card.ConstData.BLESSING_CHECKIN_ITEMS.items()),
                 "extra": [{"weight": row["weight"], "extraItems": dict(row["extraItems"].items())} for _, row in table("BlessingExtraItemData").items()],
                 "fund": [row[name] for _, row in sorted(fund.items()) for name in ("reward", "advReward") if row.get(name)],
                 "hero": [plain(row, "FreeFragmentNum", "PaidFragmentNum", "PaidHeroBody") for _, row in sorted(table("HeroBlessingRewardData").items())],
                 "JourneyGiftPackage": presents("JourneyGiftRewardData"), "NewbieGiftPackage": presents("NewbieGiftRewardData"),
                 "market": [dict(plain(row, "goodsID", "itemID", "num", "equipLv", "price", "weight"), slots=list(row["slots"])) for _, row in things.items()],
                 "shelves": sorted(k for k, row in shelves.items() if row.get("isOpen")),
                 "marketPresents": {k: row["rewardID"] for k, row in table("BlackMarketerPurRewardData").items()}}
        save("/sdcard/lightkeeper_store.json", json.dumps(found))

    def give_away(p, goods):
        """The goods of the store without prices. What was sold for money keeps its number for that: the client's pages need it."""
        for row in goods.values():
            if row.get("rechargeID") is None and row.get("price1"):
                row["price1"], row["discountPrice"] = {next(iter(row["price1"])): 0}, 1
                for name in ("price2", "showPrice1", "showPrice2", "jumpTo", "jumpTip"):  # the last two: only from the draws
                    row.pop(name, None)
            if row["pageID"] in UNLOCKED:
                row.pop("unlockCond", None)

    def no_payment(p):
        """Never a payment service: the word FREE instead of a price, and the server gives what it is."""
        import cc

        def prices(numbers, answer=None, *more, **others):
            if answer:
                text = cc.LangWidgetManager.getInstance().convertStringByKey(FREE)
                answer({number: {"channelSrcData": None, "channelPriceData": None, "caPriceData": {"priceStr": text}} for number in numbers})

        def pay(number, belongs=0):
            p.server.CallServer("Recharge.CheckRechargeValid", number, "lightkeeper", belongs or 0)
        swap(p.Recharge, "QuerySkuDetails", prices)
        swap(p.Recharge, "SendPaymentRequest", pay)

    def all_rounds(p):
        """The Bright Dust Store shows a third of its goods each week: now all of them."""
        import Data.ShopProductData as Products
        rounds = Products.dustShopProducts
        everything = sorted({number for goods in rounds.values() for number in goods})
        swap(Products, "dustShopProducts", {number: list(everything) for number in rounds})

    def few_dots(p, before):
        """Red dots only for what was free before."""
        import NewGUI.GUITools.ShopCenterRedDotTools as Dots
        old = Dots._CalculateFreeGoodRedDotValue
        swap(Dots, "_CalculateFreeGoodRedDotValue", lambda row: old(row) if row.get("id") in before else 0)

    def journey(p):
        """The client forgets the discount of a bundle that is free: it says 000."""
        import NewGUI.GUIView.ShopUI.ShopPackGrowUpUI as Page
        old = Page.ShopPackSlotUI._SetPrice

        def price(self, *a, **k):
            done = old(self, *a, **k)
            if self.isFree:
                self.tagOff.SetVisible(False)
            return done
        swap(Page.ShopPackSlotUI, "_SetPrice", price)

    def exchange(p):
        """The window of the Exchange divides what one has by the price."""
        import NewGUI.GUIView.ShopUI.ShopNpcPopUI as Window
        old = Window.ShopNpcPopUI.SumMaxLimitNum

        def most(self, prices):
            prices = [price for price in prices if price[1]]
            return old(self, prices) if prices else MANY
        swap(Window.ShopNpcPopUI, "SumMaxLimitNum", most)

    def black_market(p):
        """The Black Market has its prices in the client only."""
        import NewGUI.GUIView.BlackMarketUI.BlackMarketItemContainerUI as Shelf
        import NewGUI.GUIView.BlackMarketUI.BlackMarketSlotUI as Slot
        thing, show = Shelf.BlackMarketItemContainerUI._ConvertSlotToItemData, Slot.BlackMarketSlotUI.UpdateConsume

        def convert(self, *a, **k):
            found = thing(self, *a, **k)
            if found:
                found["sellPrice"] = found["initPrice"] = 0
            return found

        def consume(self, *a, **k):
            free = not (getattr(self, "data", None) or {}).get("sellPrice")
            self["PanelPrice01"].setVisible(not free)
            self["TxtFree"].setVisible(free)
            if not free:
                return show(self, *a, **k)
            self["PanelPrice02"].setVisible(False)
            self.tagOff.SetOff(0)
            return None
        swap(Shelf.BlackMarketItemContainerUI, "_ConvertSlotToItemData", convert)
        swap(Slot.BlackMarketSlotUI, "UpdateConsume", consume)

    def store(p):
        """All of the store, when he comes into the game and when the switch changes."""
        shop = p.ShopCenter
        if mem["shop"] is shop and mem["free"] == want["free"]:
            return
        import copy

        import Data.ShopProductData as Products
        first, was = mem["shop"] is not shop, mem["free"]
        mem.update(shop=shop, free=want["free"])
        put_back()
        goods = copy.deepcopy(Products.Data)  # as the client does itself (ShopCenterComponent.Init)
        before = {number for number, row in goods.items() if row.get("price1") and not any(row["price1"].values())}
        todo = [lambda: wares(goods)] if first else []
        if want["free"]:
            todo += [lambda: give_away(p, goods), lambda: no_payment(p), lambda: all_rounds(p), lambda: few_dots(p, before),
                     lambda: journey(p), lambda: exchange(p), lambda: black_market(p)]
        for how in todo:  # one that fails does not stop the others
            try:
                how()
            except BaseException:  # noqa: BLE001
                note("store")
        if want["free"] or was:
            shop.ReceiveGoodsInfo(goods)

    # ---- once, on a button ----
    def hop(p, forward, up):
        to = look()
        to.y = 0.0
        to.length = float(forward) if forward else 0.0
        to.y = to.y + up
        p.translation = p.instance.Translation + to

    def names(made, more):
        """What the places, activities and swords are called in the player's language, for the lists of the menu."""
        import MPatch
        import Public.Localize as Localize
        asked, book = {*more}, Localize.LocalizeManager.Instance()

        def key(text):
            text = str(text) if text else ""
            asked.add(text)
            return text
        spaces, shows, pins, items = table("SpaceData"), table("ActivityShowInfoData"), table("DestinationMapData"), table("ItemData")
        found = {"spaces": {str(k): key(spaces[k]["name"]) for k in spaces.keys()},
                 "activities": {str(k): [key(shows[k].get(n)) for n in ("name", "raidName", "difficultyTab")] for k in shows.keys()},
                 "pins": {str(k): [key(pins[k].get("targetName")), key(pins[k].get("posDesc"))] for k in pins.keys()},
                 "swords": {str(k): key(items[k].get("name")) for k in items.keys() if 31012000 <= int(k) < 31013000}}
        said, words = book._GetJsonFileData(book.GetLanguageFileName(book._curLanguage), book.GetLanguageFilePath(book._curLanguage)), {}
        for tid, text in said.items():
            number = str(MPatch.MurmurHash(tid))
            if number in asked:
                words[number] = text
        found["words"], found["made"] = words, made
        save("/sdcard/lightkeeper_names.json", json.dumps(found))

    SHADES = {3: (78, 138, 214), 4: (142, 84, 200), 5: (214, 90, 70), 6: (226, 178, 62)}  # of the qualities

    def show(p, pictures):
        """The game's own pictures of what the player is on in the menu, beside it: [[icon, quality]]; none: away with them.
        The panel is looked up by its name each time: it goes with its scene."""
        import cc
        import ccui
        scene = cc.Director.getInstance().getRunningScene()
        if scene is None:
            return
        old = scene.getChildByName("lightkeeper_pictures")
        mem["shown"] = time.time() + 3.0 if pictures else 0.0
        if old is not None and pictures and mem["pictures"] == pictures:
            return
        mem["pictures"] = pictures
        if old is not None:
            old.removeFromParent()
        if not pictures:
            return
        whole = scene.getContentSize()
        wide = whole.width * 0.40
        guns, rest = [one for one in pictures if one[0].endswith("_bigsize")], [one for one in pictures if not one[0].endswith("_bigsize")]
        gap = wide * 0.02
        gun = min(wide * 0.52, whole.height * 0.28) if len(guns) > 1 or rest else wide * 0.52
        small = min(wide * 0.45, (wide - gap * (len(rest) + 1)) / len(rest)) if rest else 0.0
        high = len(guns) * (gun + gap) + (small + gap if rest else 0.0) + gap

        def box(shade, clear, x, y, w, h, parent):
            one = cc.LayerColor.create(cc.Color4B(shade[0], shade[1], shade[2], clear), w, h)
            one.setPosition(cc.Vec2(x, y))
            parent.addChild(one)
            return one

        def picture(icon, quality, x, y, w, h):
            shade = SHADES.get(quality, (120, 130, 145))
            box(shade, 60, x, y, w, h, panel)
            box(shade, 255, x, y, w, max(2.0, wide * 0.006), panel)
            view = ccui.ImageView.create()
            LOAD_UI_TEXTURE(view, icon)
            size = view.getContentSize()
            if size.width > 0 and size.height > 0:
                view.setAnchorPoint(cc.Vec2(0.5, 0.5))
                view.setPosition(cc.Vec2(x + w / 2, y + h / 2))
                view.setScale(min(w * 0.94 / size.width, h * 0.94 / size.height))
                view.setTouchEnabled(False)
                panel.addChild(view)

        panel = cc.LayerColor.create(cc.Color4B(8, 14, 28, 225), wide, high)
        panel.setName("lightkeeper_pictures")
        panel.setPosition(cc.Vec2(whole.width * 0.56, (whole.height - high) / 2))
        y = high
        for icon, quality in guns:
            y -= gun + gap
            picture(icon, quality, gap, y, wide - 2 * gap, gun)
        x = (wide - len(rest) * (small + gap) + gap) / 2
        for icon, quality in rest:
            picture(icon, quality, x, gap, small, small)
            x += small + gap
        scene.addChild(panel, 990)

    # ---- emotes of the player's own (server/emotes.py) ----
    TURNED = MType.Matrix4x3  # rows: where the x, y and z of a bone point

    def matrix(x, y, z, at=None):
        m = TURNED()
        m.x_axis, m.y_axis, m.z_axis = V(*x), V(*y), V(*z)
        m.translation = V(at.x, at.y, at.z) if at is not None else V(0.0, 0.0, 0.0)
        return m

    def rows_of(m):
        return [(v.x, v.y, v.z) for v in (m.x_axis, m.y_axis, m.z_axis)]

    def flipped(m):
        """The inverse of a turn, without the place."""
        a, b, c = rows_of(m)
        return matrix((a[0], b[0], c[0]), (a[1], b[1], c[1]), (a[2], b[2], c[2]))

    def dot(a, b):
        return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]

    def crossed(a, b):
        return a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]

    def unit(a, other=(1.0, 0.0, 0.0)):
        size = dot(a, a) ** 0.5
        return (a[0] / size, a[1] / size, a[2] / size) if size > 1e-6 else other

    def framed(along, front):
        """Three directions at right angles: along the bone, its front, and the third one."""
        along = unit(along)
        much = dot(front, along)
        front = unit((front[0] - much * along[0], front[1] - much * along[1], front[2] - much * along[2]), (along[1], along[2], along[0]))
        return along, front, crossed(along, front)

    def nearest(v):
        """The axis that is closest to it."""
        n = max((0, 1, 2), key=lambda k: abs(v[k]))
        return tuple((1.0 if v[k] > 0 else -1.0) if k == n else 0.0 for k in (0, 1, 2))

    def skeleton(p):
        """What the bones of the character are called, and which is which: {ours: number}. By name where that is clear, else by what hangs on what."""
        import re
        actor = p.instance.Skeleton
        names, above = [str(n) for n in actor.GetPoseBones()], [int(n) for n in actor.GetPoseBoneParentIds()]
        low = [n.lower() for n in names]

        def one(*patterns):
            for pattern in patterns:
                for n, name in enumerate(low):
                    if re.fullmatch(pattern, name):
                        return n
            return None

        def chain(n):
            found = []
            while n is not None and 0 <= n < len(above) and n not in found:
                found.append(n)
                n = above[n]
            return found
        extra = re.compile("twist|roll|null|helper|corr|ik|fix|cloth|dyn")
        got = {"pelvis": one("b_pelvis", ".*pelvis", ".*hips?"), "head": one("b_head", ".*[ _]head", "head")}
        if got["pelvis"] is None or got["head"] is None:
            raise ValueError("no pelvis or head: " + ", ".join(names[:40]))
        trunk = chain(got["head"])
        middle = [n for n in trunk[1:trunk.index(got["pelvis"])] if not extra.search(low[n])] if got["pelvis"] in trunk else \
            [n for n in trunk[1:] if "spine" in low[n]]
        necks = [n for n in middle if "neck" in low[n]]
        got["necks"] = necks
        got["spines"] = [n for n in middle if n not in necks][::-1]
        for side, word in ("l", "(l|left)"), ("r", "(r|right)"):
            hand, foot = one(f"b_{side}_hand", f".*[ _]{word}[ _]?hand"), one(f"b_{side}_foot", f".*[ _]{word}[ _]?foot")
            if hand is None or foot is None:
                raise ValueError("no hand or foot: " + ", ".join(names[:60]))
            arm = [n for n in chain(hand)[1:] if n not in trunk and not extra.search(low[n])]
            leg = [n for n in chain(foot)[1:] if n not in trunk and not extra.search(low[n])]
            if len(arm) < 2 or len(leg) < 2:
                raise ValueError(f"arm {[names[n] for n in arm]}, leg {[names[n] for n in leg]}")
            got.update({f"{side}_hand": hand, f"{side}_fore": arm[0], f"{side}_upper": arm[1], f"{side}_foot": foot, f"{side}_calf": leg[0], f"{side}_thigh": leg[1]})
            if len(arm) > 2:
                got[f"{side}_clav"] = arm[2]
            toe = [n for n in range(len(above)) if above[n] == foot and re.search("toe|ball", low[n]) and not extra.search(low[n])]
            if toe:
                got[f"{side}_toe"] = toe[0]
            for finger in "index", "pinky", "middle":
                there = [n for n in range(len(above)) if re.search(finger, low[n]) and hand in chain(n)]
                if there:
                    got[f"{side}_{finger}"] = min(there, key=lambda n: len(chain(n)))
        return names, above, got

    def standing(p, names):
        """Where the bones are now, as seen by the character: {number: matrix}."""
        actor, found = p.instance.Skeleton, {}
        whole = p.instance.Transform
        for n, name in enumerate(names):
            found[n] = actor.GetBoneTransform(name)
        return found, whole

    def seen_from(found, whole, pelvis):
        """The same, if the game has told where they are in the world."""
        a, b = found[pelvis].translation, whole.translation
        away = ((a.x - b.x) ** 2 + (a.y - b.y) ** 2 + (a.z - b.z) ** 2) ** 0.5
        if away < 3.0 and (b.x ** 2 + b.y ** 2 + b.z ** 2) ** 0.5 > 6.0:
            back = whole.inverse
            return {n: m * back for n, m in found.items()}
        return found

    def facing(got, now):
        """For each of our bones, its own axes that point along it, to its front and to the third side; and left, up and forward of the character."""
        def spot(n):
            v = now[n].translation
            return v.x, v.y, v.z

        def way(a, b):
            a, b = spot(a), spot(b)
            return b[0] - a[0], b[1] - a[1], b[2] - a[2]
        up = nearest(way(got["pelvis"], got["head"]))
        left = way(got["r_thigh"], got["l_thigh"])
        left = nearest(tuple(0.0 if up[k] else left[k] for k in (0, 1, 2)))
        ahead = [0.0, 0.0, 0.0]
        for side in "lr":
            step = way(got[f"{side}_foot"], got[f"{side}_toe"]) if f"{side}_toe" in got else (0.0, 0.0, 0.0)
            bend = way(got[f"{side}_thigh"], got[f"{side}_calf"])
            whole_leg = way(got[f"{side}_thigh"], got[f"{side}_foot"])
            much = dot(bend, whole_leg) / max(1e-6, dot(whole_leg, whole_leg))
            for k in (0, 1, 2):  # the toes and the knees are in front
                ahead[k] += step[k] + bend[k] - much * whole_leg[k]
        forward = nearest(tuple(0.0 if up[k] or left[k] else ahead[k] for k in (0, 1, 2)))
        axes = {}

        def learn(bone, n, along, front):
            to = rows_of(now[n])

            def own(v):
                return tuple(dot(v, row) for row in to)
            along, front = unit(own(along)), unit(own(front))
            if max(abs(v) for v in along) > 0.985:  # most bones lie along one of their axes
                along = nearest(along)
                front = nearest(tuple(0.0 if along[k] else front[k] for k in (0, 1, 2)))
            axes[bone] = n, framed(along, front)
        learn("pelvis", got["pelvis"], up, forward)
        for k, n in enumerate(got["spines"]):
            learn(f"spines{k}", n, up, forward)
        for k, n in enumerate(got["necks"]):
            learn(f"necks{k}", n, up, forward)
        learn("head", got["head"], up, forward)
        for side in "lr":
            if f"{side}_clav" in got:
                learn(f"{side}_clav", got[f"{side}_clav"], way(got[f"{side}_clav"], got[f"{side}_upper"]), forward)
            for a, b, c, sign in ("upper", "fore", "hand", 1.0), ("thigh", "calf", "foot", -1.0):
                one, two = unit(way(got[f"{side}_{a}"], got[f"{side}_{b}"])), unit(way(got[f"{side}_{b}"], got[f"{side}_{c}"]))
                much = dot(one, two)
                bent = tuple(sign * (two[k] - much * one[k]) for k in (0, 1, 2))
                if dot(bent, bent) < 0.0225:  # straight: it does not say which way it bends
                    bent = forward
                hinge = crossed(one, bent)
                learn(f"{side}_{a}", got[f"{side}_{a}"], one, bent)
                learn(f"{side}_{b}", got[f"{side}_{b}"], two, crossed(hinge, two))
            fore = way(got[f"{side}_fore"], got[f"{side}_hand"])
            along = way(got[f"{side}_hand"], got[f"{side}_middle"]) if f"{side}_middle" in got else fore
            front = way(got[f"{side}_pinky"], got[f"{side}_index"]) if f"{side}_pinky" in got and f"{side}_index" in got else forward
            learn(f"{side}_hand", got[f"{side}_hand"], along, front)
            step = way(got[f"{side}_foot"], got[f"{side}_toe"]) if f"{side}_toe" in got else forward
            learn(f"{side}_foot", got[f"{side}_foot"], step, up)
            if f"{side}_toe" in got:
                learn(f"{side}_toe", got[f"{side}_toe"], step, up)
        return axes, (left, up, forward)

    def locals_of(now, above, which):
        return {n: now[n] * now[above[n]].inverse if above[n] in now else now[n] for n in which}

    # What the game may do with a change to a bone (`change`), whose place to its parent was `was`; the other way round it is `needed`
    WAYS = {"set": (lambda change, was: change, lambda goal, was: goal),
            "before": (lambda change, was: change * was, lambda goal, was: goal * was.inverse),
            "after": (lambda change, was: was * change, lambda goal, was: was.inverse * goal)}

    def turned_off(a, b):
        return max(abs(x - y) for one, two in zip(rows_of(a), rows_of(b)) for x, y in zip(one, two))

    def moved_off(a, b):
        """The same for their places, in parts of the length of the bone, at most 1."""
        a, b = a.translation, b.translation
        long = (b.x ** 2 + b.y ** 2 + b.z ** 2) ** 0.5
        return min(1.0, ((a.x - b.x) ** 2 + (a.y - b.y) ** 2 + (a.z - b.z) ** 2) ** 0.5 / max(0.01, long))

    def emote_report(e, **more):
        """For whoever has to find out why it looks wrong: a file next to the log."""
        try:
            book = {"names": e.get("names"), "above": e.get("above"), "got": e.get("got"), "way": mem["way"],
                    "axes": {k: [n, a] for k, (n, a) in e.get("axes", {}).items()}, "self": e.get("self"),
                    "pose": {n: rows_of(m) + [(m.translation.x, m.translation.y, m.translation.z)] for n, m in e.get("base", {}).items()}}
            book.update(more)
            save("/sdcard/lightkeeper_emote_report.json", json.dumps(book))
        except BaseException:  # noqa: BLE001
            pass

    def emote(p, path):
        """Begins with the one in that file; without a file: ends."""
        settle()
        if not path or p is None:
            return
        import struct
        f = open(path, "rb")
        data = f.read()
        f.close()
        fps, frames, loop, bones = struct.unpack_from("<f3I", data, 8)
        line = struct.Struct("<%dh" % (3 + 6 * bones))
        if data[:5] != b"LKEM1" or len(data) < 24 + frames * line.size:
            raise ValueError("the file of the emote is not whole")
        mem["emote"] = {"data": data, "line": line, "fps": fps, "frames": frames, "loop": loop, "player": p, "state": "look", "since": time.time(), "tries": 0}

    def settle():
        """The character moves by himself again."""
        e, mem["emote"] = mem["emote"], None
        if e and e["state"] == "play":
            answer(moves=0)
        if e and e.get("modifier") is not None:
            try:
                e["modifier"].RemoveAll()
                if e.get("before") is not None:
                    e["actor"].SetPoseModifier(e["before"])
            except BaseException:  # noqa: BLE001
                note("emote ends")

    ORDER = ("pelvis", "spine0", "spine1", "spine2", "spine3", "neck", "head") + tuple(
        side + "_" + bone for side in "lr" for bone in ("clav", "upper", "fore", "hand", "thigh", "calf", "foot", "toe"))

    def dance(p, now):
        """One frame of it."""
        e = mem["emote"]
        if not e:
            return
        actor = p.instance.Skeleton
        if actor is None:
            answer(emote="Your character is not there yet. Try again in a moment")
            return settle()
        if p is not e["player"] or e.get("actor", actor) is not actor and e["state"] != "look":
            return settle()
        try:
            if e["state"] == "look":
                import MCharacter
                import MObject
                e["actor"] = actor
                e["names"], e["above"], e["got"] = skeleton(p)
                if not mem["way"]:
                    for name in e["names"]:
                        MCharacter.RegisterLocalPoseModifierBoneName(name)
                found, whole = standing(p, e["names"])
                e["base"] = seen_from(found, whole, e["got"]["pelvis"])
                e["axes"], e["self"] = facing(e["got"], e["base"])
                e["place"] = p.instance.Translation
                e["was"] = locals_of(e["base"], e["above"], range(len(e["names"])))
                e["before"] = actor.GetPoseModifier()
                e["modifier"] = MObject.CreateObject("LocalPoseModifier")
                actor.SetPoseModifier(e["modifier"])
                e.update(state="try" if mem["way"] is None else "play", since=now, count=0)
                if e["state"] == "try":  # nobody has written down what the game does with a change: so one bone is moved, to see it
                    # One that lies much turned to its parent: with a straight one, the ways differ only in the place
                    n = e["bone"] = max((e["got"][f"{side}_{bone}"] for side in "lr" for bone in ("fore", "upper", "calf", "thigh")),
                                        key=lambda n: round(min(1.0, turned_off(e["was"][n], TURNED())), 1))
                    e["test"] = matrix((0.8253, 0.4755, -0.3047), (-0.3047, 0.8253, 0.4755), (0.4755, -0.3047, 0.8253), e["was"][n].translation)
                    e["modifier"].SetBoneModifier(e["names"][n], e["test"])
                return None
            if e["state"] == "try":
                e["count"] += 1
                if e["count"] < 5:
                    return None
                found, whole = standing(p, e["names"])
                n = e["bone"]
                seen = locals_of(seen_from(found, whole, e["got"]["pelvis"]), e["above"], [n])[n]
                off = {name: round(turned_off(seen, how[0](e["test"], e["was"][n])), 3) for name, how in WAYS.items()}
                still = round(turned_off(seen, e["was"][n]), 3)
                sure = {name: off[name] + 0.3 * moved_off(seen, how[0](e["test"], e["was"][n])) for name, how in WAYS.items()}
                best = min(sure, key=sure.get)
                e["modifier"].RemoveAll()
                if off[best] < 0.2 and still > 0.2:
                    mem["way"] = best
                    emote_report(e, off=off, still=still)
                    e.update(state="play", since=now)
                    return None
                e["tries"] += 1
                if e["tries"] < 3:
                    e.update(state="look")
                    if e["before"] is not None:
                        actor.SetPoseModifier(e["before"])
                    return None
                emote_report(e, off=off, still=still)
                answer(emote="The game did not move the way it should. Please send lightkeeper_emote_report.json", detail=str((off, still)))
                return settle()
            here, there = p.instance.Translation, e["place"]
            if (here.x - there.x) ** 2 + (here.z - there.z) ** 2 > 0.16 or abs(here.y - there.y) > 0.6:
                return settle()
            play(e, now)
        except BaseException:
            settle()
            answer(emote="That did not work. The log says why")
            raise

    def play(e, now):
        at = (now - e["since"]) * e["fps"]
        last = e["frames"] - 1
        if not e.get("told"):
            e["told"] = True
            answer(moves=1)
        if at > last and e["loop"] >= e["frames"]:  # once is enough
            return settle()
        if at > last:
            around = max(1, last - e["loop"])
            at = e["loop"] + (at - e["loop"]) % around
        first = min(int(at), last - 1)
        part = at - first
        a, b = (e["line"].unpack_from(e["data"], 24 + e["line"].size * n) for n in (first, first + 1))
        blend = min(1.0, (now - e["since"]) / 0.3)
        numbers = [(x + (y - x) * part) / 16384.0 for x, y in zip(a, b)]
        left, up, forward = e["self"]

        def world(k):
            x, y, z = numbers[k:k + 3]
            return tuple(x * left[i] + y * up[i] + z * forward[i] for i in (0, 1, 2))

        def goal(name):
            k = 3 + 6 * ORDER.index(name)
            return world(k), world(k + 3)
        spines, necks, goals = e["got"]["spines"], e["got"]["necks"], {}
        for bone, (n, own) in e["axes"].items():
            if bone.startswith("spines"):
                k = int(bone[6:]) / max(1, len(spines) - 1) * 3 if len(spines) > 1 else 3.0
                one, two, much = goal("spine%d" % int(k)), goal("spine%d" % min(3, int(k) + 1)), k - int(k)
                way = tuple(tuple(x + (y - x) * much for x, y in zip(u, v)) for u, v in zip(one, two))
            else:
                way = goal("neck" if bone.startswith("necks") else bone)
            goals[n] = own, way
        base, was, above, done, change = e["base"], e["was"], e["above"], {}, WAYS[mem["way"]][1]
        hip = e["got"]["pelvis"]
        tall = abs(dot(tuple((base[hip].translation.x - base[e["got"]["l_foot"]].translation.x, base[hip].translation.y - base[e["got"]["l_foot"]].translation.y,
                              base[hip].translation.z - base[e["got"]["l_foot"]].translation.z)), up))

        def place(n):
            """Where this bone is now, with all that it hangs on."""
            if n in done:
                return done[n]
            parent = above[n]
            over = place(parent) if parent in base else None
            if n not in goals:
                done[n] = was[n] * over if over is not None else was[n]
                return done[n]
            own, (along, front) = goals[n]
            if blend < 1.0:
                m = rows_of(base[n])
                old = [tuple(sum(v[i] * m[i][k] for i in (0, 1, 2)) for k in (0, 1, 2)) for v in own[:2]]
                along = tuple(x + (y - x) * blend for x, y in zip(old[0], along))
                front = tuple(x + (y - x) * blend for x, y in zip(old[1], front))
            turned = flipped(matrix(*own)) * matrix(*framed(along, front))
            local = turned * flipped(over) if over is not None else turned
            t = was[n].translation
            local.translation = V(t.x, t.y, t.z)
            if n == hip:
                moved = world(0)
                moved = V(*(v * 2.0 * tall * blend for v in moved))
                if over is not None:
                    moved = flipped(over).transform_v(moved)
                local.translation = V(t.x + moved.x, t.y + moved.y, t.z + moved.z)
            done[n] = local * over if over is not None else local
            e["modifier"].SetBoneModifier(e["names"][n], change(local, was[n]))
            return done[n]
        for n in goals:
            place(n)

    DO = {"hop": hop, "names": lambda p, *what: names(*what), "show": show, "emote": emote}

    # ---- ten or a hundred times a second ----
    def step(dt=0.0):
        if mem["over"]:
            return
        if mem["shown"] and time.time() > mem["shown"]:  # the server does not say it any more
            try:
                show(None, [])
            except BaseException:  # noqa: BLE001
                mem["shown"] = 0.0
                note("pictures")
        p = G.Player
        if p is None or getattr(p, "instance", None) is None:
            return
        now = time.time()
        mem["frame"] = 0.95 * mem["frame"] + 0.05 * min(0.25, now - mem["last"])
        mem["last"] = now
        if p is not mem["player"]:  # another character, or he has come back
            mem.update(player=p, flying=False, size=0.0 if want["size"] != 1.0 else 1.0, glide=None, swing=0.0)
        for what, how in (("fly", lambda: fly(p, dt)), ("size", lambda: grow(p)), ("skate", lambda: glide(p, now)), ("emote", lambda: dance(p, now))):
            try:
                how()
            except BaseException:  # noqa: BLE001
                note(what)
        if now > mem["slow"]:
            mem["slow"] = now + 0.1
            for what, how in (("speed", clock), ("view", lambda: view(p)), ("borders", lambda: borders(p)),
                              ("whole", lambda: scenery(p, now)), ("store", lambda: store(p)), ("ride", lambda: ride(p))):
                try:
                    how()
                except BaseException:  # noqa: BLE001
                    note(what)

    def stop():
        """Everything as it was."""
        want.update(fly=0, noclip=0, speed=1.0, fovon=0, size=1.0, skate=0, noturn=0, whole=0, free=0, ride=0)
        p = G.Player
        settle()
        if p is not None:
            for how in (lambda: fly(p, 0.0), clock, lambda: view(p), lambda: grow(p), lambda: glide(p, time.time()), lambda: borders(p),
                        lambda: scenery(p, time.time()), lambda: store(p), lambda: ride(p)):
                try:
                    how()
                except BaseException:  # noqa: BLE001
                    note("stop")
            p.Behavior.__dict__.pop("CmdJump", None)
        FrameTimer.CancelFrameTimer(mem["timer"])

    def hear(text):
        """A message of the server."""
        try:
            said = json.loads(text)
            todo = said.pop("do", None)
            want.update(said)
            if todo:
                DO[todo[0]](G.Player, *todo[1:])
        except BaseException:  # noqa: BLE001
            note("message " + text[:200])

    mem["stop"] = stop
    mem["want"] = want
    builtins.LKM_STATE, builtins.LKM = mem, hear
    mem["timer"] = FrameTimer.AddFrameTimer(step)
    answer(alive=1)


def _begin():
    """The client says nothing about an error in what the server sends (PlayerAvatar.DoHotfix): so this does."""
    try:
        _install()
    except BaseException:  # noqa: BLE001
        import json
        import traceback

        import Game.Game as G
        G.Player.server.CallServer("Recharge.CheckRechargeValid", "lightkeeper", json.dumps({"error": traceback.format_exc()[-1500:]}), 0)


_begin()
