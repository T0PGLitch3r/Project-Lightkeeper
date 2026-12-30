"""What the server needs of the mod menu while the menu is not there: nothing is switched on, and there is nothing to open.

The menu is a file of its own, which the player adds (server/addmenu.py; Mod.java on Android). It brings the whole server/mods.py and what belongs to it,
and the server takes that instead of this. The graphics settings of a phone (pages.py) work either way."""
import json
import os
import time
import urllib.parse

import addmenu
import clientcode
import hotfix

BARE = True
HERE = os.path.dirname(os.path.abspath(__file__))
SAVED = os.path.join(HERE, "..", "runtime", "mod_menu.json")  # it stays as it is for the day the menu comes back
FRESH_NAMES, LOADED = os.path.join(HERE, "..", "runtime", "sdcard", "lightkeeper_names.json"), None  # next to the first is what the emotes write
TURN_BACK = "ClientOfflineLogic_landmineByVolumeMap"  # the areas out of bounds of a place (gate.PLACE_MAPS)
OURS = "lightkeeper"
PAD = TOUCH = False
ROOM = {}
KEPT = ()
START = {"free": 0, "ride": 0, "star": 0}
STATE, SPOTS = dict(START), []


def keep(state, spots):
    """Nothing here changes any of it."""


def kept():
    return {}


def tell(text):
    """There is no line on the screen for it."""


class Mods:
    alive = False

    def __init__(self, session):
        self.session, self.sent, self.at = session, False, 0.0

    def on(self, name):
        return False

    def catches(self, position, yaw):
        return False

    def roams(self, height, floor):
        return False

    def areas(self, found):
        return found

    def answered(self, text):
        """Only the menu's own half in the client would say something."""

    def tick(self):
        """sent: the client is ready for what pages.py has for it."""
        session, now = self.session, time.monotonic()
        if now < self.at or not session.settled or not getattr(session, "avatar_id", None):
            return
        self.at = now + 0.1
        self.sent = self.sent or bool(hotfix.opnames())

    def send(self, tree):
        table = hotfix.opnames()
        if not table:
            return False
        hotfix.send(self.session, [clientcode.body(tree, table)])
        return True

    def change(self, name, value):
        """Nothing to change."""

    def menu(self):
        head = "hud|\nsay|0|\n" + "|".join(map(str, self.session.emotes.line())) + "\n"
        if TOUCH:
            return head + "page|Lightkeeper\ntoggle|star|Gold star on the screen|0|\n"
        return head + PAGE + "".join(f"note|{line}\n" for line in told())


PAGE = "page|Mod menu\n"


def told():
    """What the key for the menu shows on a PC and a console."""
    if addmenu.WHY:
        yield addmenu.WHY
    yield "The mod menu is not added. It is a file of its own: Lightkeeper-mod-menu.zip."
    if PAD:
        yield "Copy it into the folder Lightkeeper on the console, next to the folder server. Leave it zipped. Then start the game again."
    else:
        yield "Close the game. In the launcher, open Mods, press Add mod and choose it. Leave it zipped."


def current():
    """The session of the player who is in the game."""
    import gate
    there = [s for s in gate.GateUdp.here.sessions.values() if not s.over and getattr(s, "avatar_id", None) and s.position]
    return max(there, key=lambda s: s.last_seen, default=None)


def web(path):
    """GET /mods, for the app: only what its graphics settings need."""
    session, asked = current(), dict(urllib.parse.parse_qsl(path.partition("?")[2]))
    if "sound" in asked:
        sound = session and session.emotes.sound
        good = sound and str(sound[0]) == asked["sound"]
        return (200, "application/octet-stream", sound[1]) if good else (404, "text/plain", b"")
    if session is None:
        return 200, "text/plain", b"page|Lightkeeper\n" if TOUCH else (PAGE + "".join(f"note|{line}\n" for line in told())).encode()
    if "set" in asked:
        try:
            session.mods.change(asked["set"], asked.get("v", "press"))
        except Exception as e:  # noqa: BLE001  keep the emulator running
            session.log(f"mods: {json.dumps(asked)}: {type(e).__name__}: {e}")
    return 200, "text/plain", session.mods.menu().encode()
