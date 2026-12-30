"""The mod menu and the custom emotes, each as a file of its own, which the player adds: Lightkeeper-mod-menu.zip and Lightkeeper-custom-emotes.zip
next to the folder server. Either goes without the other.

What people download comes without them (tools/split_menu.py): server/bare takes their place, and menu.json says which ones go with this server. If a zip is
there and is that one, to the last byte, it is unpacked into a folder of its own, and the server takes it from there. Nothing else is ever run: such a mod is a
program. A copy of the source has both in it and no menu.json; then none of this does anything. The app for Android looks at the files itself (Mod.java) and
has them in the same places.

The launcher uses it as well: python -I server/addmenu.py add FILE, or remove menu, or remove emotes. The answer is a number, see ADDED."""
import glob
import hashlib
import json
import os
import shutil
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OURS = os.path.join(HERE, "menu.json")
# The folder of the emotes is not the one where the player puts his own files. first: what a server imports of it
MODS = {"menu": {"name": "Mod menu", "zip": "Lightkeeper-mod-menu", "folder": "menu", "first": "mods"},
        "emotes": {"name": "Custom emotes", "zip": "Lightkeeper-custom-emotes", "folder": "emotemod", "first": "emotes"}}
MOST = 32 << 20
ADDED, FAILED, OTHER_VERSION, NOT_OURS = 0, 1, 3, 4
SAID = {OTHER_VERSION: "{} for another version of Lightkeeper.", NOT_OURS: "{} not the one of this Lightkeeper, or damaged.",
        FAILED: "{} could not be unpacked."}
WHY = ""  # why one that is there is not used


def ours():
    """{"for": number, "sha256": {mod: of its content}}; {} in a copy of the source."""
    try:
        with open(OURS, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def digest(files):
    """Of what is in it, but not of what it says about itself. files: {name: bytes}"""
    lines = [f"{hashlib.sha256(files[name]).hexdigest()} {name}\n" for name in sorted(files) if name != "mod.json"]
    return hashlib.sha256("".join(lines).encode()).hexdigest()


def look(path):
    """(which mod, {name: bytes}, ADDED) if it is a right one, or (None, None, why not)."""
    try:
        with zipfile.ZipFile(path) as z:
            inside = [one for one in z.infolist() if not one.is_dir() and not one.filename.startswith("META-INF/")]
            if sum(one.file_size for one in inside) > MOST:
                return None, None, NOT_OURS
            files = {one.filename: z.read(one) for one in inside}
        about = json.loads(files["mod.json"])
        mod = about["lightkeeper"]
        if mod not in MODS:
            return None, None, NOT_OURS
        if digest(files) == ours()["sha256"][mod]:
            return mod, files, ADDED
        return None, None, NOT_OURS if about["for"] == ours()["for"] else OTHER_VERSION
    except (OSError, ValueError, LookupError, TypeError, RuntimeError, NotImplementedError, EOFError, zipfile.BadZipFile, getattr(zipfile.zlib, "error", OSError)):
        return None, None, NOT_OURS


def folder(mod):
    return os.path.join(ROOT, MODS[mod]["folder"])


def there(mod):
    """What is unpacked: {name: bytes}"""
    found = {}
    for place, folders, names in os.walk(folder(mod)):
        folders[:] = [one for one in folders if one != "__pycache__"]
        for name in names:
            path = os.path.join(place, name)
            with open(path, "rb") as f:
                found[os.path.relpath(path, folder(mod)).replace(os.sep, "/")] = f.read()
    return found


def unpack(mod, files):
    if there(mod) == files:
        return
    fresh = folder(mod) + ".new"
    shutil.rmtree(fresh, ignore_errors=True)
    for name, content in files.items():  # their names are right: they are part of the digest
        path = os.path.join(fresh, *name.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(content)
    shutil.rmtree(folder(mod), ignore_errors=True)
    os.rename(fresh, folder(mod))


def zips(mod):
    """A download can have a number behind its name."""
    return sorted(glob.glob(os.path.join(glob.escape(ROOT), MODS[mod]["zip"] + "*.zip")))


def attach():
    """Before the first import of mods and emotes: from now on those are the ones that have been added."""
    global WHY
    WHY = ""
    if not ours():
        return
    for mod, its in MODS.items():
        if its["first"] in sys.modules:  # on a phone: the app has seen to it (phone.py)
            continue
        why = ""
        for path in zips(mod):
            what, files, answer = look(path)
            if what == mod:
                try:
                    unpack(mod, files)
                    sys.path.insert(0, folder(mod))
                    why = ""
                    break
                except OSError as e:
                    answer = FAILED
                    print(f"{its['name']}: {type(e).__name__}: {e}", flush=True)
            why = SAID[answer or NOT_OURS].format(its["zip"] + ".zip is" if answer != FAILED else its["zip"] + ".zip")
        WHY = " ".join(filter(None, (WHY, why)))
        print(f"{its['name']}:", why or ("there" if folder(mod) in sys.path else "not added"), flush=True)


def add(path):
    mod, files, answer = look(path)
    if not mod:
        return answer
    place = os.path.join(ROOT, MODS[mod]["zip"] + ".zip")
    unpack(mod, files)
    if os.path.abspath(path) != place:
        shutil.copyfile(path, place + ".new")
        os.replace(place + ".new", place)
    for old in zips(mod):
        if old != place and os.path.abspath(path) != old:
            os.remove(old)
    return ADDED


def remove(mod):
    for path in zips(mod):
        os.remove(path)
    shutil.rmtree(folder(mod), ignore_errors=True)
    return ADDED


if __name__ == "__main__":
    try:
        what, *which = sys.argv[1:] or [""]
        sys.exit(add(which[0]) if what == "add" and which else remove(which[0]) if what == "remove" and which and which[0] in MODS else FAILED)
    except OSError as error:
        print(error)
        sys.exit(FAILED)
