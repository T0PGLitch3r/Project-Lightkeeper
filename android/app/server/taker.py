"""Runs inside the client, once, right after the login (take.py): the client loads each of its tables, the scripts of its quests, the skills of its enemies
and its level scripts, and writes them down for the server. A little at a time, so that the connection stays.

After a change: py -3.11 android/app/server/client.py"""


def _take(folder):
    import builtins
    import importlib
    import json
    import os
    import time
    import Core.Timer.FrameTimerManager as FrameTimer
    old = getattr(builtins, "LKT_TIMER", None)
    if old is not None:  # asked twice, as after a new connection: the first one goes on
        return
    PLAIN = ("dict", "taggeddict", "bindict", "list", "tuple", "str", "int", "bool", "float")
    ELSEWHERE = {"DialogData": "Data.DialogFlowData.DialogData", "SkillLiteTransformData": "Data.SkillLite.CustomLE.SkillLiteTransformData"}
    WHOLE = ("SkillLiteTransformData", "DialogData")  # all of the module, not only its Data
    state = {"todo": None, "all": 0, "bad": [], "said": 0.0, "made": set()}

    def value(v, depth=0):
        if v is None or isinstance(v, (str, bool, int, float)):
            return v
        if depth < 20:
            if isinstance(v, (list, tuple)):
                return [value(x, depth + 1) for x in v]
            if hasattr(v, "items"):
                return {str(value(a, depth + 1)): value(b, depth + 1) for a, b in v.items()}
        return "<%s>" % type(v).__name__

    def module(path, whole):
        it = importlib.import_module(path)
        data = getattr(it, "Data", None)
        if not whole and data is not None and type(data).__name__ in PLAIN:
            data = value(data)
            return data["Prefabs"] if "Prefabs" in data and "_reload_all" in data else data
        found = {k: value(v) for k, v in vars(it).items() if not k.startswith("__") and type(v).__name__ in PLAIN}
        return found["Prefabs"] if "Prefabs" in found and "_reload_all" in found else found

    def save(name, tree):
        path = os.path.join(folder, name + ".json")
        where = os.path.dirname(path)
        if where not in state["made"]:
            os.makedirs(where, exist_ok=True)
            state["made"].add(where)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(tree, f, ensure_ascii=False)
        return tree

    def level(name):
        import Scene.SceneUtils.ParseEtsDataMgr as Parse
        them = Parse.ParseEtsDataMgr.Instance()
        had = name in them._etsName2Data
        tree = them.LoadFromFile(name, "")
        if not tree or "Entities" not in tree:
            raise ValueError("empty")
        save("levels/" + name, value(tree))
        if not had:
            them._etsName2Data.pop(name, None)

    def one(kind, name):
        if kind == "level":
            level(name)
        elif kind == "library":  # only so that it is there: take.py looks at its instructions
            importlib.import_module(name)
        elif kind == "quest":
            save("tables/" + name, module("Universal.UData.TaskFlowData." + name, True))
        else:
            tree = save("tables/" + name, module(ELSEWHERE.get(name, "Data." + name.replace("/", ".")), name in WHOLE))
            if name == "TaskData":  # which quests and which levels there are, the client's own tables say
                more(("quest", "taskData_%s" % quest) for quest in tree)
            elif name == "SpaceData":
                more(("level", script) for place in tree.values() for script in place.get("serverSpaceEvents") or ())
            elif name == "Ets2Data/PyNeedEtsData":
                more(("level", script) for script in tree)

    def more(things):
        for kind, name in things:
            if (kind, name) not in state["known"]:
                state["known"].add((kind, name))
                state["todo"].append((kind, name))
                state["all"] += 1

    def write(name, tree):
        with open(os.path.join(folder, name + ".new"), "w", encoding="utf-8") as f:
            json.dump(tree, f)
        os.replace(os.path.join(folder, name + ".new"), os.path.join(folder, name))

    def step(*_):
        try:
            if state["todo"] is None:
                with open(os.path.join(folder, "want.json"), encoding="utf-8") as f:
                    want = json.load(f)
                state["todo"], state["known"] = [], set()
                more((kind, name) for kind in ("library", "table", "level") for name in want[kind])
            end = time.time() + 0.06
            while state["todo"] and time.time() < end:
                kind, name = state["todo"].pop(0)
                try:
                    one(kind, name)
                except ModuleNotFoundError:
                    state["bad"].append([kind, name, "not there"])
                except BaseException as e:
                    state["bad"].append([kind, name, repr(e)[:200]])
            now = time.time()
            if now - state["said"] > 0.5:
                state["said"] = now
                write("at.json", [state["all"] - len(state["todo"]), state["all"]])
            if not state["todo"]:
                FrameTimer.CancelFrameTimer(builtins.LKT_TIMER)
                write("end.json", {"bad": state["bad"], "all": state["all"]})
        except BaseException as e:
            try:
                FrameTimer.CancelFrameTimer(builtins.LKT_TIMER)
            finally:
                write("end.json", {"error": repr(e)[:300]})
    builtins.LKT_TIMER = FrameTimer.AddFrameTimer(step)


_take("@")
