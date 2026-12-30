"""Takes the mod menu and the custom emotes out of a server and makes a mod of its own from each (server/addmenu.py says what becomes of them).

For a folder: python3 -I tools/split_menu.py SERVER OUT. SERVER is a copy of the folder server, where the stand-ins of server/bare take their place;
OUT/menu and OUT/emotes become the folders with what is in the mods. release.py does the same with what it puts into its zips. One mod goes with all
versions that are made from the same source: Windows, PS5 and Android."""
import json
import os
import re
import shutil
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "server"))
import addmenu  # noqa: E402

PARTS = {"menu": ("mods.py", "loadouts.py", "client/mods.json"), "emotes": ("emotes.py", "emotes_pack.py", "emotes_sound.py", "client/emotes.json")}


def version():
    """The number and the name, which the app for Android has too."""
    with open(os.path.join(ROOT, "android", "app", "java", "AndroidManifest.xml"), encoding="utf-8") as f:
        text = f.read()
    return int(re.search(r'versionCode="(\d+)"', text)[1]), re.search(r'versionName="([^"]*)"', text)[1]


def split(files):
    """files: {name in the folder server: bytes}. Returns the ones that stay, and {mod: those of it}."""
    number, name = version()
    mods = {mod: {part: files[part] for part in parts} for mod, parts in PARTS.items()}
    rest = {one: content for one, content in files.items() if not one.startswith(("bare/", "client/")) and not any(one in parts for parts in PARTS.values())}
    rest.update({one[len("bare/"):]: content for one, content in files.items() if one.startswith("bare/")})
    rest["menu.json"] = json.dumps({"for": number, "sha256": {mod: addmenu.digest(inside) for mod, inside in mods.items()}}).encode()
    for mod, inside in mods.items():
        inside["mod.json"] = json.dumps({"lightkeeper": mod, "name": addmenu.MODS[mod]["name"], "version": name, "for": number}).encode()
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
