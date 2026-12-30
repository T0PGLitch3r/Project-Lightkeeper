"""The mod menu and the custom emotes as files of their own (server/addmenu.py, tools/split_menu.py). python -I tools/test_addmenu.py"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import split_menu  # noqa: E402

done = failed = 0


def check(what, got, want):
    global done, failed
    done, failed = done + (got == want), failed + (got != want)
    if got != want:
        print(f"FAILED {what}: {got!r}, not {want!r}")


root = tempfile.mkdtemp()
rest, mods = split_menu.split(split_menu.read(os.path.join(HERE, "..", "server")))
split_menu.write(os.path.join(root, "server"), rest)
mod, dances = mods["menu"], mods["emotes"]
check("each has its own", sorted({*mod} & {*dances}), ["mod.json"])
check("the emotes are gone from the server", [b"class Emotes" in rest[n] and b"bvh" in rest[n] for n in ("emotes.py", "emotes_pack.py")], [False, False])
check("the menu is gone from the server", (b"BARE = True" in rest["mods.py"], [n for n in rest if n.startswith(("client/", "bare/"))]), (True, []))
place = os.path.join(root, "Lightkeeper-mod-menu.zip")


def pack(path, files):
    with zipfile.ZipFile(path, "w") as z:
        for name, content in files.items():
            z.writestr(name, content)
    return path


def run(*what):
    return subprocess.run([sys.executable, "-I", os.path.join(root, "server", "addmenu.py"), *what], capture_output=True, check=False).returncode


def loaded(first="mods"):
    """What the server would take."""
    code = f"import sys; sys.path.insert(0, {os.path.join(root, 'server')!r}); import addmenu; addmenu.attach(); import importlib.util as u; print(u.find_spec({first!r}).origin); print(addmenu.WHY)"
    lines = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, check=True).stdout.splitlines()
    return os.path.relpath(os.path.dirname(lines[-2]), root), lines[-1]


good = pack(os.path.join(tempfile.mkdtemp(), "é ü.zip"), {"META-INF/A.SF": "signed", **mod})
check("without it", loaded(), ("server", ""))
check("added", (run("add", good), loaded()), (0, ("menu", "")))
about = json.loads(mod["mod.json"])
wrong = {"changed": {**mod, "mods.py": mod["mods.py"] + b"\n"}, "one more": {**mod, "x.py": b""}, "one less": {k: v for k, v in mod.items() if k != "loadouts.py"},
         "elsewhere": {**mod, "../x.py": b""}, "nothing": {}, "the other's name": {**mod, "mod.json": dances["mod.json"]}}
for name, files in wrong.items():
    bad = pack(os.path.join(root, "bad.zip"), files)
    check(name, (run("add", bad), loaded()[0]), (4, "menu"))
    shutil.copy(bad, place)
    check(f"{name}, put there by hand", (loaded()[0], "damaged" in loaded()[1]), ("server", True))
    shutil.copy(good, place)
other = {**mod, "mods.py": b"1", "mod.json": json.dumps({**about, "for": about["for"] - 1}).encode()}
check("another version", run("add", pack(os.path.join(root, "bad.zip"), other)), 3)
with open(place, "w", encoding="utf-8") as f:
    f.write("no zip")
check("no zip", (run("add", place), loaded()[0]), (4, "server"))
os.remove(place)
shutil.copy(good, os.path.join(root, "Lightkeeper-mod-menu (1).zip"))
with open(os.path.join(root, "menu", "mods.py"), "a", encoding="utf-8") as f:
    f.write("# somebody was here\n")
check("by hand, as a browser names it", loaded(), ("menu", ""))
with open(os.path.join(root, "menu", "mods.py"), "rb") as f:
    check("what is unpacked is what is in the zip", f.read(), mod["mods.py"])
code = f"import sys; sys.path.insert(0, {os.path.join(root, 'server')!r}); import types; sys.modules.update(emotes=types, mods=types); import addmenu; addmenu.attach(); print(repr(addmenu.WHY))"
check("nothing to say on a phone", subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, check=True).stdout, "''\n")

# the other one next to it
second = pack(os.path.join(tempfile.mkdtemp(), "emotes.zip"), {"META-INF/A.SF": "signed", **dances})
check("only one of them", (loaded(), loaded("emotes")), (("menu", ""), ("server", "")))
check("both", (run("add", second), loaded(), loaded("emotes")), (0, ("menu", ""), ("emotemod", "")))
shutil.copy(second, os.path.join(root, "Lightkeeper-mod-menu.zip"))
os.remove(os.path.join(root, "Lightkeeper-mod-menu (1).zip"))
check("one under the other's name", (loaded()[0], loaded("emotes")[0], "mod-menu" in loaded()[1]), ("server", "emotemod", True))
check("not this one", (run("remove"), run("remove", "x"), run("add")), (1, 1, 1))
check("the menu again", (run("add", good), loaded()), (0, ("menu", "")))
check("only the emotes go", (run("remove", "emotes"), loaded(), loaded("emotes"), os.path.exists(os.path.join(root, "emotemod"))), (0, ("menu", ""), ("server", ""), False))
check("the emotes alone", (run("remove", "menu"), run("add", second), loaded(), loaded("emotes")), (0, 0, ("server", ""), ("emotemod", "")))
check("removed", (run("remove", "emotes"), loaded(), os.path.exists(os.path.join(root, "menu"))), (0, ("server", ""), False))
print(f"{done} passed, {failed} failed")
sys.exit(bool(failed))
