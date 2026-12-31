"""Starts the server on a phone: server/drserver.py as it is, with the phone's paths.

The folder that this runs in holds runtime/ (what the server reads and writes) next to server/, as on the PC."""
import asyncio
import hashlib
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# The mod menu and the custom emotes, if the player has added them (Mod.java). Without them: the stand-ins of server/bare
MODS = {mod: os.path.join(HERE, folder) for mod, folder, first in (("menu", "menu", "mods.py"), ("emotes", "emotemod", "emotes.py"))
        if os.path.exists(os.path.join(HERE, folder, first))}
sys.path[:0] = [os.path.join(HERE, "server"), HERE]
GAME = "/sdcard/Lightkeeper/files"  # where the app keeps the game's files, if it says nothing else (Files.java)
NOTHING = os.path.join("runtime", "nothing")


OF_GL, OF_VULKAN = ("shadercachelist_es3.txt", "shadercachelist_es2.txt"), ("shadercachelist_vlk.txt",)


def shader_lists(file):
    """The list of updates, as the client needs it for the graphics that it uses now.

    A copy of the game from an emulator has only the shader list of Vulkan. The client misses the one of OpenGL then, asks for it without
    end, and takes the whole game for out of date. So an empty one is put next to the list, and a copy of the list has its checksum. The
    player's own list stays as it is, and so does a shader list that is right already. The other way round it is the same: a copy from a phone whose
    own game used OpenGL, with Vulkan here."""
    try:
        with open(os.path.join(os.path.dirname(file), "shaderDriver"), "rb") as f:
            lists = OF_GL if f.read(2) == b"es" else OF_VULKAN  # native/gl_bc.c
    except FileNotFoundError:
        return file
    with open(file, "rb") as f:
        data = f.read()
    changed = data
    for name in lists:
        entry = re.compile(rb'("%s"\s*:\s*")([0-9a-fA-F]{32})(?=")' % re.escape(name.encode()))
        listed, there = entry.search(data), os.path.join(os.path.dirname(file), name)
        if not listed:
            continue
        try:
            with open(there, "rb") as f:
                own = f.read()
        except FileNotFoundError:
            own = b""
            with open(there, "wb"):
                pass
        if hashlib.md5(own).hexdigest().encode() != listed[2].lower() and not own:
            changed = entry.sub(rb"\g<1>" + hashlib.md5(b"").hexdigest().encode(), changed)
    if changed == data:
        return file
    copy = os.path.join("runtime", "updates_gl.txt")
    with open(copy, "wb") as f:
        f.write(changed)
    return copy


def main():
    import addmenu
    addmenu.use(MODS)
    import emotes  # these two before drserver, which puts its own folder first: that has only the stand-ins
    import mods

    import drserver
    import pages
    import store
    game = GAME
    if os.path.exists(os.path.join("runtime", "game.txt")):
        with open(os.path.join("runtime", "game.txt"), encoding="utf-8") as f:
            game = f.read().strip() or GAME
    drserver.DUMP_PATCH_DIR = os.path.join(game, "LocalData", "Patch")
    # the PC version keeps /sdcard in runtime
    mods.FRESH_NAMES, mods.LOADED = "/sdcard/lightkeeper_names.json", "/sdcard/lightkeeper_world.json"
    store.WARES = "/sdcard/lightkeeper_store.json"
    print("mods:", *(MODS or ["none"]), addmenu.WHY, flush=True)
    mods.TOUCH = True
    emotes.Emotes.folder = "/sdcard/Lightkeeper/emotes"
    mods.START["whole"] = mods.STATE["whole"] = 0  # a whole map may take more memory than a phone has
    mods.ROOM = {"spare": 800 << 10, "least": 500 << 10}
    pages.attach()
    for name in ("recordings", "server_content"):
        os.makedirs(os.path.join("runtime", name), exist_ok=True)
    with open(NOTHING, "w"):
        pass
    file_of = drserver.cdn_file
    # The list of shaders to prepare before the title screen: only the client of a phone asks for it, one with Vulkan for the first, one
    # with OpenGL for one of the others. It is empty here, and they are made when they are needed.

    def answer(host, path):
        if path.endswith(("/shadercachelist_vlk.txt", *("/" + name for name in OF_GL))):
            return NOTHING
        file = file_of(host, path)
        if file and path.startswith("/pl/Global_patchmd5_"):
            try:
                return shader_lists(file)
            except OSError as e:
                print("the shader lists of OpenGL:", e, flush=True)
        return file

    drserver.cdn_file = answer
    if os.path.exists(os.path.join("runtime", "take")):  # the first start without a PC
        import take
        take.attach()
    asyncio.run(drserver.main())


if __name__ == "__main__":
    main()
