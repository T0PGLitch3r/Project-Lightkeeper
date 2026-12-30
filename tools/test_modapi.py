"""What the custom emotes need of the server (docs/mods.md). They go with every Lightkeeper that knows their number, so what they use must not change
unnoticed. python -I tools/test_modapi.py"""
import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, "..", "server")
NEEDS = {"session": {"avatar", "avatar_id", "log", "mods", "settled", "wardrobe"}, "wardrobe": {"emotes", "saved", "tell"}, "mods": {"FRESH_NAMES", "send"}}
HAS = {"tick", "answered", "equip", "spread", "line", "sound", "folder"}  # and what the server needs of them
IMPORTS = {"mods"}  # of the server's own files

done = failed = 0


def check(what, got, want):
    global done, failed
    done, failed = done + (got == want), failed + (got != want)
    if got != want:
        print(f"FAILED {what}: {got!r}, not {want!r}. See docs/mods.md, The number")


def tree(name):
    with open(os.path.join(SERVER, name), encoding="utf-8") as f:
        return ast.parse(f.read())


def used(whole):
    """{name: the attributes of it that are used}, also of what is called so in another one: session.mods.send is send of mods."""
    found = {}
    for node in ast.walk(whole):
        if isinstance(node, ast.Attribute):
            of = node.value.attr if isinstance(node.value, ast.Attribute) else node.value.id if isinstance(node.value, ast.Name) else None
            found.setdefault(of, set()).add(node.attr)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "getattr" and isinstance(node.args[0], ast.Name):
            found.setdefault(node.args[0].id, set()).add(node.args[1].value)
    return found


def names(whole, inside):
    """What a class has."""
    one = next(node for node in whole.body if isinstance(node, ast.ClassDef) and node.name == inside)
    found = {node.name for node in one.body if isinstance(node, ast.FunctionDef)}
    return found | {target.id for node in one.body if isinstance(node, ast.Assign) for target in node.targets} | {
        node.attr for node in ast.walk(one) if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "self"}


uses, ours = {}, {name[:-3] for name in os.listdir(SERVER) if name.endswith(".py")}
imports = set()
for file in "emotes.py", "emotes_pack.py", "emotes_sound.py", "emotes_icon.py":
    whole = tree(file)
    for one, attributes in used(whole).items():
        uses.setdefault(one, set()).update(attributes)
    imports |= {alias.name for node in ast.walk(whole) if isinstance(node, ast.Import) for alias in node.names} & ours
for one, wanted in NEEDS.items():
    check(f"what the emotes use of {one}", uses.get(one, set()), wanted)
check("what they import of the server", imports - {"emotes", "emotes_pack", "emotes_sound", "emotes_icon"}, IMPORTS)
for file in "emotes.py", "bare/emotes.py":
    check(f"what the server needs of {file}", HAS - names(tree(file), "Emotes"), set())
for file in "mods.py", "bare/mods.py":
    whole = tree(file)
    check(f"{file} can send", "send" in names(whole, "Mods"), True)
    check(f"{file} says where", any("FRESH_NAMES" in ast.unparse(node) for node in whole.body if isinstance(node, ast.Assign)), True)
print(f"{done} passed, {failed} failed")
sys.exit(bool(failed))
