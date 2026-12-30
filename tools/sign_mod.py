"""Signs a mod that split_menu.py made, for server/addmenu.py: python3 -I tools/sign_mod.py MOD.zip KEY.pem

It adds the signature to the zip. KEY.pem is the private key, which never goes anywhere else; openssl does the work. Without a zip, KEY.pem alone:
prints the public half for tools/modkey.pub, or for LK_MOD_KEY."""
import os
import subprocess
import sys
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "server"))
import addmenu  # noqa: E402


def public(pem):
    return subprocess.run(["openssl", "rsa", "-in", pem, "-noout", "-modulus"], capture_output=True, check=True, text=True).stdout.strip().partition("=")[2].lower()


def signature(files, pem):
    return subprocess.run(["openssl", "dgst", "-sha256", "-sign", pem], input=addmenu.listed(files), capture_output=True, check=True).stdout


if __name__ == "__main__":
    *mod, pem = sys.argv[1:]
    if not mod:
        print(public(pem))
        sys.exit()
    with zipfile.ZipFile(mod[0]) as z:
        files = {name: z.read(name) for name in z.namelist() if not name.endswith("/") and not name.startswith("META-INF/")}
    made = signature(files, pem)
    assert addmenu.genuine(files, made, public(pem))
    with zipfile.ZipFile(mod[0], "a", zipfile.ZIP_DEFLATED) as z:
        z.writestr(addmenu.SIGNED, made)
