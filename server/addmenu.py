"""The mod menu and the custom emotes, each as a file of its own, which the player adds: Lightkeeper-mod-menu.zip and Lightkeeper-custom-emotes.zip
next to the folder server. Either goes without the other.

What people download comes without them (tools/split_menu.py): server/bare takes their place, and menu.json has the public key of whoever made it. If a zip is
there, was signed with that key (tools/sign_mod.py) and has not been changed since, it is unpacked into a folder of its own, and the server takes it from there.
Nothing else is ever run: such a mod is a program. It does not have to be as old as the server. What the two need of each other has a number (docs/mods.md),
and a mod goes with every server that knows its number. A copy of the source has both in it and no menu.json; then none of this does anything. The app for
Android looks at the files itself (Mod.java) and has them in the same places.

The launcher uses it as well: python -I server/addmenu.py add FILE, or remove menu, or remove emotes. The answer is a number, see ADDED."""
import glob
import hashlib
import importlib
import json
import os
import re
import shutil
import sys
import traceback
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OURS = os.path.join(HERE, "menu.json")
SIGNED = "META-INF/lightkeeper.sig"
# The folder of the emotes is not the one where the player puts his own files. first: what a server imports of it. fits: the lowest and the highest number of
# a mod that goes with this server (docs/mods.md); Mod.java has the same ones
MODS = {"menu": {"name": "Mod menu", "zip": "Lightkeeper-mod-menu", "folder": "menu", "first": "mods", "fits": (1, 1)},
        "emotes": {"name": "Custom emotes", "zip": "Lightkeeper-custom-emotes", "folder": "emotemod", "first": "emotes", "fits": (1, 1)}}
MOST = 32 << 20
ADDED, FAILED, TOO_OLD, NOT_OURS, TOO_NEW = 0, 1, 3, 4, 5
SAID = {TOO_OLD: "{} too old for this Lightkeeper. Download the newest one.", TOO_NEW: "{} too new for this Lightkeeper. Update Lightkeeper.",
        NOT_OURS: "{} not a mod of this Lightkeeper, or damaged.", FAILED: "{} could not be unpacked."}
WHY = ""  # why one that is there is not used


def ours():
    """{"key": ..., and for the launcher the numbers of fits}; {} in a copy of the source."""
    try:
        with open(OURS, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def listed(files):
    """What is signed: everything that is in it, with its name. files: {name: bytes}"""
    return "".join(f"{hashlib.sha256(files[name]).hexdigest()} {name}\n" for name in sorted(files)).encode()


def genuine(files, signature, key):
    """Whether whoever has the other half of this key signed exactly these files: RSA with SHA-256, PKCS #1 v1.5 (RFC 8017, 8.2.2). A console has
    nothing that could do this for us. key: the modulus in hexadecimal; the exponent is 65537."""
    modulus = int(key, 16)
    size, number = (modulus.bit_length() + 7) // 8, int.from_bytes(signature, "big")
    if size < 256 or len(signature) != size or number >= modulus:
        return False
    end = bytes.fromhex("3031300d060960864801650304020105000420") + hashlib.sha256(listed(files)).digest()
    return pow(number, 65537, modulus).to_bytes(size, "big") == b"\0\1" + b"\xff" * (size - 3 - len(end)) + b"\0" + end


def look(path):
    """(which mod, {name: bytes}, ADDED) if it is a right one, or (None, None, why not)."""
    try:
        with zipfile.ZipFile(path) as z:
            inside = [one for one in z.infolist() if not one.is_dir()]
            if sum(one.file_size for one in inside) > MOST:
                return None, None, NOT_OURS
            files = {one.filename: z.read(one) for one in inside if not one.filename.startswith("META-INF/")}
            about = json.loads(files["mod.json"])
            mod = about["lightkeeper"]
            if mod not in MODS or any(not re.fullmatch(r"(client/)?[a-z_]+\.(py|json)", name) for name in files):
                return None, None, NOT_OURS
            if "api" not in about and "for" in about:  # until v2.1 a mod went with one version only, and was not signed for this
                return None, None, TOO_OLD
            if not genuine(files, z.read(SIGNED), ours()["key"]):
                return None, None, NOT_OURS
        lowest, highest = MODS[mod]["fits"]
        return (None, None, TOO_OLD) if about["api"] < lowest else (None, None, TOO_NEW) if about["api"] > highest else (mod, files, ADDED)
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


def tell(why):
    global WHY
    WHY = " ".join(filter(None, (WHY, why)))


def use(places):
    """The server takes these mods, {mod: folder}, from now on. One that breaks while it is loaded is left out: then the game starts without it."""
    sys.path[:0] = places.values()
    for mod in sorted(places):  # the emotes first: they need nothing of the server, and it imports them
        before = {*sys.modules}
        try:
            importlib.import_module(MODS[mod]["first"])
        except Exception:  # noqa: BLE001  a mod can be of another time than the server
            traceback.print_exc()
            sys.path.remove(places[mod])
            for name in {*sys.modules} - before:
                del sys.modules[name]
            tell(f"{MODS[mod]['name']}: it does not work with this Lightkeeper and was left out. Download the newest one.")


def attach(start=True):
    """Before the first import of mods and emotes: from now on those are the ones that have been added. start: load them right away (a test does not)."""
    if not ours():
        return
    places = {}
    for mod, its in MODS.items():
        if its["first"] in sys.modules:  # on a phone: the app has seen to it (phone.py)
            continue
        why = ""
        for path in zips(mod):
            what, files, answer = look(path)
            if what == mod:
                try:
                    unpack(mod, files)
                    places[mod], why = folder(mod), ""
                    break
                except OSError as e:
                    answer = FAILED
                    print(f"{its['name']}: {type(e).__name__}: {e}", flush=True)
            why = SAID[answer or NOT_OURS].format(its["zip"] + ".zip is" if answer != FAILED else its["zip"] + ".zip")
        tell(why)
        print(f"{its['name']}:", why or ("there" if mod in places else "not added"), flush=True)
    if start:
        use(places)
    else:
        sys.path[:0] = places.values()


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
