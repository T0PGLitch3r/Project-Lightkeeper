"""Takes the mod menu and the custom emotes out of a server and makes a mod of its own from each (server/addmenu.py says what becomes of them).

For a folder: python3 -I tools/split_menu.py SERVER OUT. SERVER is a copy of the folder server, where the stand-ins of server/bare take their place;
OUT/menu and OUT/emotes become the folders with what is in the mods. release.py does the same with what it puts into its zips. One mod goes with
Windows, PS5 and Android, and with other versions as well, as long as API stays (docs/mods.md). It counts once it is signed (sign_mod.py)."""
import json
import os
import shutil
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "server"))
import addmenu  # noqa: E402

# What the player sees as the version of each. A mod can have a new one without a new Lightkeeper
VERSIONS = {"menu": "v2.2", "emotes": "v2.3"}
# What it needs of the server: one more as soon as a mod does not go with an older server any more, or a server not with an older mod (then addmenu.MODS, too)
API = {"menu": 1, "emotes": 1}
PARTS = {"menu": ("mods.py", "loadouts.py", "client/mods.json"), "emotes": ("emotes.py", "emotes_pack.py", "emotes_sound.py", "emotes_icon.py", "client/emotes.json")}


def key():
    """The public half of the key that the mods are signed with (sign_mod.py): of whoever makes this version. LK_MOD_KEY is that of somebody else."""
    if os.environ.get("LK_MOD_KEY"):
        return os.environ["LK_MOD_KEY"]
    with open(os.path.join(ROOT, "tools", "modkey.pub"), encoding="ascii") as f:
        return f.read().strip()


def split(files):
    """files: {name in the folder server: bytes}. Returns the ones that stay, and {mod: those of it}."""
    mods = {mod: {part: files[part] for part in parts} for mod, parts in PARTS.items()}
    rest = {one: content for one, content in files.items() if not one.startswith("bare/") and not (one.startswith("client/") and one.endswith(".py")) and not any(one in parts for parts in PARTS.values())}
    rest.update({one[len("bare/"):]: content for one, content in files.items() if one.startswith("bare/")})
    fits = {f"{mod}_{end}": number for mod, its in addmenu.MODS.items() for end, number in zip(("from", "to"), its["fits"], strict=True)}
    rest["menu.json"] = json.dumps({"key": key(), **fits}).encode()
    for mod, inside in mods.items():
        inside["mod.json"] = json.dumps({"lightkeeper": mod, "name": addmenu.MODS[mod]["name"], "version": VERSIONS[mod], "api": API[mod]}).encode()
    return rest, mods


def read(folder):
    found = {}
    for place, folders, names in os.walk(folder):
        folders[:] = [one for one in folders if one != "__pycache__"]
        for name in names:
            path = os.path.join(place, name)
            with open(path, "rb") as f:
                found[os.path.relpath(path, folder).replace(os.sep, "/")] = f.read()
    return found


def write(folder, files):
    for name, content in files.items():
        path = os.path.join(folder, *name.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(content)


if __name__ == "__main__":
    rest, mods = split(read(sys.argv[1]))
    shutil.rmtree(sys.argv[1])
    write(sys.argv[1], rest)
    for mod, inside in mods.items():
        write(os.path.join(sys.argv[2], mod), inside)
