"""The first start on a phone without a PC: makes the files that the server reads (runtime/tables, levels, rpc_names.json, opmap.json) out of the
player's own copy of the game, while that runs. On Windows tools/prepare.py does it, from outside and standing in Haven; here the client helps.

  1. The game starts and logs in. It gets no character, so it stays on its first screen.
  2. Its compiled scripts are read from its memory (native/memory.c): the numbers that this copy has for Python's instructions, found as tools/opmap.py does
     in its first part, and the names of its calls, as tools/rpcnames.py does.
     One instruction is only found when the client has loaded more of the library, so this comes once more at the end.
  3. With those numbers the client can be sent a little program (taker.py), which loads the tables and level scripts and writes them down.

runtime/taking.txt says how far it is, for Game.java: "STEP PERCENT text", and at the end "done" or "failed text". Nothing leaves the phone."""
import asyncio
import collections
import hashlib
import json
import os
import re
import shutil
import socket
import struct
import threading
import time

import clientcode
import gate
import hotfix

HERE = os.path.dirname(os.path.abspath(__file__))
SOCKET = os.path.join(HERE, "..", "state", "memory.sock")
RUNTIME = os.path.join(HERE, "runtime")
FRESH, SAID = os.path.join(RUNTIME, "taking"), os.path.join(RUNTIME, "taking.txt")
PIECE, PAGE, PAGES = 1 << 20, 1 << 14, 6000  # read at once; kept for the many small reads, 100 MB at most
TOP = (1 << 56) - 1
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$")
NEEDED = "SET_UPDATE"  # the mod menu has it, and only xml.etree.ElementTree among the files of cpython311.json: taker.py has the client load that
LIMIT = 900  # seconds for the client's half


class Failed(Exception):
    pass


def say(text):
    with open(SAID + ".new", "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(SAID + ".new", SAID)
    print("take:", text, flush=True)


class Memory:
    """The game's memory, read through its own process."""
    def __init__(self, path=SOCKET):
        self.s = socket.socket(socket.AF_UNIX)
        self.s.settimeout(30)
        self.s.connect(os.path.relpath(path))  # a path in full can be too long for a socket
        self.pages, self.regions = collections.OrderedDict(), []
        for line in self.ask(0, 0).decode("utf-8", "replace").splitlines():
            part = line.split(None, 5)
            start, end = (int(x, 16) for x in part[0].split("-"))
            name = part[5] if len(part) > 5 else ""
            # what the graphics driver has mapped is not read, nor is what belongs to Java
            if part[1][0] != "r" or name.startswith(("/dev", "[anon:dalvik", "[v", "/system", "/apex", "/vendor", "/data/dalvik")):
                continue
            if name.endswith("libGame.so") or part[1][1] == "w" and (not name or name.startswith("[")):
                self.regions.append((start, end - start, name.endswith("libGame.so") or part[1][1] == "w" and "bss" in name))

    def close(self):
        self.s.close()

    def exactly(self, n):
        b = bytearray(n)
        view, at = memoryview(b), 0
        while at < n:
            k = self.s.recv_into(view[at:])
            if not k:
                raise Failed("the game was closed")
            at += k
        return bytes(b)

    def ask(self, at, n):
        self.s.sendall(struct.pack("<QQ", at, n))
        return self.exactly(struct.unpack("<Q", self.exactly(8))[0])

    def read(self, at, n):
        """n bytes, or None if they are not there."""
        at &= TOP
        first, off = at // PAGE, at % PAGE
        if off + n > PAGE:
            b = b"".join(self.page(p) for p in range(first, (at + n - 1) // PAGE + 1))[off:off + n] if n < PIECE * 4 else b""
        else:
            b = self.page(first)[off:off + n]
        return b if len(b) == n else None

    def page(self, p):
        b = self.pages.get(p)
        if b is None:
            b = self.pages[p] = self.ask(p * PAGE, PAGE) if p else b""
            if len(self.pages) > PAGES:
                self.pages.popitem(last=False)
        return b

    def q(self, at):
        b = self.read(at, 8)
        return int.from_bytes(b, "little") & TOP if b else 0

    def pieces(self, extra=0, parts=lambda region: True):
        """All regions, a piece at a time: (address, bytes). extra: so many bytes of the next piece, too."""
        for region in self.regions:
            start, size, _ = region
            if not parts(region):
                continue
            for at in range(0, size, PIECE):
                b = self.ask(start + at, PIECE if at + PIECE <= size else size - at)
                if extra and at + PIECE < size and len(b) == PIECE:
                    b += self.ask(start + at + PIECE, extra)
                if b:
                    yield start + at, b


class Scripts:
    """The code objects of the game's Python (3.11, with longer strings): tools/pydump.py."""
    def __init__(self, memory):
        self.m, self.types = memory, {}
        own = [at + found.start() + 1 for at, b in memory.pieces(8, lambda r: r[2]) for found in re.finditer(rb"\0code\0", b)]
        own += [] if own else [at + found.start() + 1 for at, b in memory.pieces(8) for found in re.finditer(rb"\0code\0", b)]
        self.code = self.type_of(own, lambda r: r[2]) or self.type_of(own, lambda r: True)
        if not self.code:
            raise Failed("the game's Python was not found in its memory")

    def type_of(self, names, parts):
        any_of = re.compile(b"|".join(re.escape(struct.pack("<Q", a)) for a in names)) if names else None
        for at, b in self.m.pieces(8, parts) if any_of else ():
            for found in any_of.finditer(b):
                t = at + found.start() - 24
                if not t % 8 and 0xb0 <= self.m.q(t + 32) <= 0x100:  # tp_basicsize of PyCodeObject
                    return t

    def kind(self, o):
        t = self.m.q(o + 8) if o > 0x10000 else 0
        if t not in self.types:
            s = self.m.read(self.m.q(t + 24), 32) if t else None
            self.types[t] = s.split(b"\0")[0].decode("latin-1") if s else None
        return self.types[t]

    def text(self, o):
        n = self.m.q(o + 16)
        if n > 1 << 16:
            return None
        for head in (56, 48, 40):
            b = self.m.read(o + head, n + 1)
            if b and not b[n] and all(32 <= c < 127 or c in (9, 10, 13) for c in b[:n]):
                return b[:n].decode("latin-1")
        return None

    def items(self, o):
        if self.kind(o) != "tuple":
            return None
        n = min(self.m.q(o + 16), 4000)
        b = self.m.read(o + 24, 8 * n)
        return [x & TOP for x in struct.unpack(f"<{n}Q", b)] if b else [] if not n else None

    def strings(self, o, depth=0):
        kind = self.kind(o)
        if kind == "str":
            if s := self.text(o):
                yield s
        elif kind == "tuple" and depth < 4:
            for x in self.items(o) or ():
                yield from self.strings(x, depth + 1)

    def each(self, progress):
        """(file, qualified name, its last part, first line, not specialised, the strings of its constants, its names, address and size of the instructions)"""
        wanted, whole, done = struct.pack("<Q", self.code), sum(r[1] for r in self.m.regions), 0
        for at, b in self.m.pieces(8):
            for found in re.finditer(re.escape(wanted), b):
                o = at + found.start() - 8
                if o % 8 or found.start() >= PIECE:
                    continue
                n = self.m.q(o + 16)
                if not 0 < n < 1 << 20:
                    continue
                consts, names, variables = (self.items(self.m.q(o + x)) for x in (0x18, 0x20, 0x60))
                if consts is None or names is None or variables is None:
                    continue
                head = self.m.read(o + 0x30, 0x30)
                if not head:
                    continue
                warm, line = struct.unpack_from("<h", head, 4)[0], struct.unpack_from("<i", head, 24)[0]
                yield (self.text(self.m.q(o + 0x70)), self.text(self.m.q(o + 0x80)), self.text(self.m.q(o + 0x78)), line, warm < 0,
                       [s for c in consts for s in self.strings(c)], [self.text(x) for x in names], (o + 0xb8, 2 * n))
            done += len(b)
            progress(done / whole)


def index(name):
    b = hashlib.md5((name + "0").encode()).digest()
    return ((b[-4] & 0x7F) << 24) | (b[-3] << 16) | (b[-2] << 8) | b[-1]


def components(cls):
    """The names that an entity could have this component by (tools/rpcnames.py)."""
    found = {cls}
    for end in ("Component", "Controller", "Comp"):
        found |= {n[:-len(end)] for n in found if n.endswith(end)}
    for start in ("Player", "Avatar", "NonPlayer", "Monster", "Npc", "Entity", "Role", "Skill"):
        found |= {n[len(start):] for n in found if n.startswith(start)}
    return found - {""}


def ours():
    """The names that the server itself knows calls by, so that none of those depends on what the client had loaded just then."""
    for folder, _, files in os.walk(os.path.join(HERE, "server")):
        for name in files:
            if name.endswith(".py"):
                with open(os.path.join(folder, name), encoding="utf-8") as f:
                    yield from re.findall(r"""["']([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)["']""", f.read())


def source(file, known):
    """Which file of Python's own library this is (tools/opmap.py)."""
    if not file:
        return None
    if file.startswith("<frozen ") and file.endswith(">"):
        name = file[8:-1].replace(".", "/")
        return next((p for p in (name + ".py", name + "/__init__.py") if p in known), None)
    file = file.removeprefix("Lib/")
    return file if file.endswith(".py") and file in known else None


def numbers(library, reference):
    """The game's number of each instruction, from the functions of Python's own library that it has: part 1 of tools/opmap.py. That is all that the
    programs for the client need."""
    names, caches, votes = {n: name for name, n in reference["opmap"].items()}, reference["caches"], collections.defaultdict(collections.Counter)
    for (path, qualname, line), theirs in library.items():
        same = [(first, bytes.fromhex(code)) for name, first, code in reference["files"][path] if name == qualname and len(code) == 2 * len(theirs)]
        if not same:
            continue
        right = min(same, key=lambda one: abs(one[0] - line))[1]
        pairs, i = [], 0
        while i < len(right):
            n = caches[right[i]]
            if theirs[i + 1] != right[i + 1] or theirs[i + 2:i + 2 + 2 * n] != bytes(2 * n):
                break
            pairs.append((theirs[i], right[i]))
            i += 2 + 2 * n
        else:
            for a, b in pairs:
                votes[a][b] += 1
    if any(len(count) > 1 for count in votes.values()):
        raise Failed("the numbers of the game's instructions contradict each other")
    table = {a: next(iter(count)) for a, count in votes.items()}
    table[0] = 0  # CACHE
    return {"python": "3.11", "opnames": {f"{a:#04x}": names[b] for a, b in sorted(table.items())},
            "caches": {f"{a:#04x}": caches[b] for a, b in sorted(table.items()) if caches[b]}}


def scan(step=2, text="Reading the game's scripts"):
    """Reads the scripts: (opmap, names of the calls)."""
    with open(os.path.join(HERE, "cpython311.json"), encoding="utf-8") as f:
        reference = json.load(f)
    memory, last = Memory(), [0.0]

    def progress(part):
        if time.monotonic() - last[0] > 1:
            last[0] = time.monotonic()
            say(f"{step} {int(part * 100)} {text}")
    try:
        scripts, library, names, methods, count = Scripts(memory), {}, set(ours()), set(), 0
        for file, qualname, name, line, plain, strings, uses, (at, size) in scripts.each(progress):
            count += 1
            if qualname and re.fullmatch(r"\w+\.\w+", qualname):
                cls, method = qualname.split(".")
                methods.update(f"{n}.{method}" for n in components(cls))
            names.update(s for s in (*strings, *uses, name) if s and IDENT.match(s))
            if plain and qualname and (path := source(file, reference["files"])) and (code := memory.read(at, size)):
                library[path, qualname, line] = code
    finally:
        memory.close()
    opmap = numbers(library, reference)
    print(f"take: {count} scripts, {len(library)} of the library, {len(opmap['opnames'])} instructions", flush=True)
    calls = {}
    for name in (*sorted(names), *sorted(methods - names)):
        calls.setdefault(index(name), name)
    return opmap, {str(k): v for k, v in sorted(calls.items())}


def write(path, tree):
    with open(path + ".new", "w", encoding="utf-8") as f:
        json.dump(tree, f)
    os.replace(path + ".new", path)


def read(name):
    try:
        with open(os.path.join(FRESH, name), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


class Taking:
    def __init__(self):
        self.session = self.job = None
        self.partial = ""  # "how many level scripts, of how many", if many are missing

    def login(self, session):
        """In the place of gate.GateSession.login_reply. After a lost connection the client comes again: the work goes on with the new one."""
        session.entity_call("OnLogin", "local", "local", 1)
        self.session = session
        if not self.job:
            self.job = asyncio.get_running_loop().create_task(self.work())

    async def work(self):
        try:
            await self.make()
        except (Failed, OSError, ValueError, KeyError) as e:
            import traceback
            traceback.print_exc()
            say(f"failed {e}")

    async def make(self):
        say("2 0 Reading the game's scripts")
        opmap, calls = await asyncio.to_thread(scan)
        shutil.rmtree(FRESH, ignore_errors=True)
        os.makedirs(FRESH)
        write(os.path.join(FRESH, "opmap.json"), opmap)
        write(os.path.join(FRESH, "rpc_names.json"), calls)
        with open(os.path.join(HERE, "wanted.json"), encoding="utf-8") as f:
            wanted = json.load(f)
        write(os.path.join(FRESH, "want.json"), wanted)
        with open(os.path.join(HERE, "taker.json"), encoding="utf-8") as f:
            program = json.load(f)
        program["module"]["consts"] = [FRESH if const == "@" else const for const in program["module"]["consts"]]
        try:
            body = clientcode.body(program, opmap)
        except ValueError as e:
            raise Failed(str(e)) from e
        say("3 0 Collecting people, enemies, places and quests")
        begun, sent, asked, far = time.monotonic(), None, 0, 0
        while (end := read("end.json")) is None:
            now = time.monotonic()
            at = read("at.json")
            if sent is not self.session and self.session and (sent is None or not at or now - asked > 20):
                sent, asked = self.session, now
                hotfix.send(sent, [body], sent.entity_id)
            if at and at[1]:
                far = max(far, min(99, at[0] * 100 // at[1]))  # the client finds more to do on the way
                say(f"3 {far} Collecting people, enemies, places and quests")
            elif now - begun > 90:
                raise Failed("the game did not take the program that collects its files")
            if now - begun > LIMIT:
                raise Failed("collecting the files took too long")
            await asyncio.sleep(1)
        if "error" in end:
            raise Failed(end["error"])
        self.check(wanted, end)
        if NEEDED not in opmap["opnames"].values():
            again, calls = await asyncio.to_thread(scan, 4, "Finishing")
            opmap["opnames"].update(again["opnames"])
            opmap["caches"].update(again["caches"])
            write(os.path.join(FRESH, "opmap.json"), opmap)
            write(os.path.join(FRESH, "rpc_names.json"), calls)
            if NEEDED not in opmap["opnames"].values():
                print("take: the number of", NEEDED, "was not found: the mod menu will not work", flush=True)
        self.use()
        say("done")

    def check(self, wanted, end):
        """A newer game may lack a few of them; many missing tables mean that something is wrong. Level scripts are another thing: the game downloads
        most places only later (its Download Center), and the server does without those that are not there. partial.txt says so, for Files.java."""
        for kind, name, why in end["bad"]:
            if name in wanted.get(kind, ()):  # the others are only named by the client: most numbers of quests have no script
                print("take: without", kind, name, why, flush=True)
        missing = {kind: sum(1 for k, name, _ in end["bad"] if k == kind and name in wanted[kind]) for kind in ("table", "level")}
        if missing["table"] > 0.07 * len(wanted["table"]):
            raise Failed(f"{missing['table']} of {len(wanted['table'])} tables could not be read. The copy of the game may not be complete")
        self.partial = f"{len(wanted['level']) - missing['level']} {len(wanted['level'])}" if missing["level"] > 0.15 * len(wanted["level"]) else ""
        lost = [name for name in wanted["must"] if not os.path.exists(os.path.join(FRESH, "tables", name + ".json"))]
        if lost:
            raise Failed(f"{lost[0]} could not be read. The copy of the game may not be complete")

    def use(self):
        """All of it is there: it takes the place of what the server has."""
        os.makedirs(os.path.join(FRESH, "levels"), exist_ok=True)
        for name in ("tables", "levels", "opmap.json", "rpc_names.json"):
            to, old = os.path.join(RUNTIME, name), os.path.join(RUNTIME, name + ".old")
            shutil.rmtree(old, ignore_errors=True)
            if os.path.isdir(to):
                os.rename(to, old)
            os.replace(os.path.join(FRESH, name), to)
            shutil.rmtree(old, ignore_errors=True)
        shutil.rmtree(FRESH, ignore_errors=True)
        with open(os.path.join(RUNTIME, "partial.txt"), "w", encoding="utf-8") as f:
            f.write(self.partial)
        with open(os.path.join(RUNTIME, "take"), encoding="utf-8") as f, open(os.path.join(RUNTIME, "taken.txt"), "w", encoding="utf-8") as o:
            o.write(f.read())  # whose files they are, last (Files.java)


def attach():
    taking = Taking()
    gate.GateSession.login_reply = lambda session: taking.login(session)
    say("1 0 Starting the game")
