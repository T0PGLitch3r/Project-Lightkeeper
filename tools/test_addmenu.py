"""The mod menu and the custom emotes as files of their own (server/addmenu.py, tools/split_menu.py). python -I tools/test_addmenu.py"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sign_mod  # noqa: E402
import split_menu  # noqa: E402

done = failed = 0


def check(what, got, want):
    global done, failed
    done, failed = done + (got == want), failed + (got != want)
    if got != want:
        print(f"FAILED {what}: {got!r}, not {want!r}")


keys = []
for one in "ours", "theirs":
    keys.append(os.path.join(tempfile.mkdtemp(), one))
    subprocess.run(["openssl", "genrsa", "-out", keys[-1], "2048"], capture_output=True, check=True)
os.environ["LK_MOD_KEY"] = sign_mod.public(keys[0])
root = tempfile.mkdtemp()
rest, mods = split_menu.split(split_menu.read(os.path.join(HERE, "..", "server")))
split_menu.write(os.path.join(root, "server"), rest)
mod, dances = mods["menu"], mods["emotes"]
check("each has its own", sorted({*mod} & {*dances}), ["mod.json"])
check("the emotes are gone from the server", [b"class Emotes" in rest[n] and b"bvh" in rest[n] for n in ("emotes.py", "emotes_pack.py")], [False, False])
check("the menu is gone from the server", (b"BARE = True" in rest["mods.py"], [n for n in rest if n.startswith(("client/", "bare/"))]), (True, ["client/passes.json"]))
place = os.path.join(root, "Lightkeeper-mod-menu.zip")


def pack(path, files, key=0, signature=None):
    with zipfile.ZipFile(path, "w") as z:
        if key is not None:
            z.writestr(split_menu.addmenu.SIGNED, signature or sign_mod.signature({k: v for k, v in files.items() if not k.startswith("META-INF/")}, keys[key]))
        for name, content in files.items():
            z.writestr(name, content)
    return path


def run(*what):
    return subprocess.run([sys.executable, "-I", os.path.join(root, "server", "addmenu.py"), *what], capture_output=True, check=False).returncode


def loaded(first="mods"):
    """What the server would take."""
    code = f"import sys; sys.path.insert(0, {os.path.join(root, 'server')!r}); import addmenu; addmenu.attach(False); import importlib.util as u; print(u.find_spec({first!r}).origin); print(addmenu.WHY)"
    lines = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, check=True).stdout.splitlines()
    return os.path.relpath(os.path.dirname(lines[-2]), root), lines[-1]


good = pack(os.path.join(tempfile.mkdtemp(), "é ü.zip"), {"META-INF/A.SF": "signed", **mod})
check("without it", loaded(), ("server", ""))
check("added", (run("add", good), loaded()), (0, ("menu", "")))
about = json.loads(mod["mod.json"])
wrong = {"changed": {**mod, "mods.py": mod["mods.py"] + b"\n"}, "one more": {**mod, "x.py": b""}, "one less": {k: v for k, v in mod.items() if k != "loadouts.py"},
         "elsewhere": {**mod, "../x.py": b""}, "nothing": {}, "a newer number by hand": {**mod, "mod.json": json.dumps({**about, "api": 2}).encode()}, "the other's name": {**mod, "mod.json": dances["mod.json"]}}
right = sign_mod.signature(mod, keys[0])
for name, files in wrong.items():
    bad = pack(os.path.join(root, "bad.zip"), files, signature=right)
    check(name, (run("add", bad), loaded()[0]), (4, "menu"))
    shutil.copy(bad, place)
    check(f"{name}, put there by hand", (loaded()[0], "damaged" in loaded()[1]), ("server", True))
    shutil.copy(good, place)
bad = os.path.join(root, "bad.zip")
check("somebody else's", (run("add", pack(bad, mod, 1)), run("add", pack(bad, mod, None)), run("add", pack(bad, mod, signature=b"\0" * 256)), run("add", pack(bad, mod, signature=b"\xff" * 256)),
                          run("add", pack(bad, mod, signature=b"\1"))), (4, 4, 4, 4, 4))
check("signed, but with a name that leads elsewhere", run("add", pack(bad, {**mod, "../x.py": b""})), 4)
for number, answer, says in ((0, 3, "too old"), (2, 5, "too new")):
    pack(bad, {**mod, "mod.json": json.dumps({**about, "api": number}).encode()})
    check(says, run("add", bad), answer)
    shutil.copy(bad, place)
    check(f"{says}, put there by hand", (loaded()[0], says in loaded()[1]), ("server", True))
check("that of v2.1", run("add", pack(bad, {**mod, "mod.json": b'{"lightkeeper": "menu", "version": "v2.1", "for": 27}'}, None)), 3)
newer = {**mod, "mods.py": mod["mods.py"] + b"# of a later day\n", "mod.json": json.dumps({**about, "version": "v9"}).encode()}
check("a newer one with the same number", (run("add", pack(bad, newer)), loaded(), run("add", good)), (0, ("menu", ""), 0))
with open(os.path.join(HERE, "..", "android", "app", "java", "src", "lightkeeper", "android", "Mod.java"), encoding="utf-8") as f:
    app = re.search(r"FITS = \{ (.*) \};", f.read())[1]
check("the app has the same numbers", [tuple(map(int, two)) for two in re.findall(r"\{ (\d+), (\d+) \}", app)], [its["fits"] for its in split_menu.addmenu.MODS.values()])
check("what is made here goes with it", [lowest <= split_menu.API[one] <= highest for one, its in split_menu.addmenu.MODS.items() for lowest, highest in [its["fits"]]], [True, True])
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
code = f"import sys; sys.path.insert(0, {os.path.join(root, 'server')!r}); import types; sys.modules.update(emotes=types, mods=types); import addmenu; addmenu.attach(False); print(repr(addmenu.WHY))"
check("nothing to say on a phone", subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, check=True).stdout, "''\n")

# one that breaks: the server goes on with the stand-in
for text, first in ((b"import nothing_like_it\n", "emotes"), (b"class Emotes(\n", "emotes")):
    run("add", pack(bad, {**dances, "emotes.py": text}))
    code = f"import sys; sys.path.insert(0, {os.path.join(root, 'server')!r}); import addmenu; addmenu.MODS.pop('menu'); addmenu.attach(); import emotes; print(emotes.Emotes(1).line(), addmenu.WHY)"
    said = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, check=True).stdout.splitlines()[-1]
    check("one that breaks", (said.startswith("('sound', 0, 0, 0)"), "left out" in said), (True, True))
run("remove", "emotes")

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
