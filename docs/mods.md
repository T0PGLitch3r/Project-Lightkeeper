# Mods as files of their own

The mod menu and the custom emotes are two zips that the player adds. The same ones go with Windows, Android and PS5, and since v2.2 also with later versions of
Lightkeeper: a mod can have a new version without a new Lightkeeper, and the other way round.

## Which ones are taken

A mod is a program, so not every file is taken (`server/addmenu.py`, and `Mod.java` in the app):

1. **It is signed** with the key of whoever made this Lightkeeper, and nothing in it has been changed. `tools/modkey.pub` is the public half.
2. **Its number fits.** `api` in its `mod.json` says what it needs of the server. A Lightkeeper takes those from the lowest to the highest number of `fits` in `addmenu.MODS`.
   One that is too old asks for the newest mod, one that is too new for a newer Lightkeeper.
3. **It loads.** One that breaks is left out, and the game starts without it. The mod menu then says so, and so does the server's output.

Until v2.1 a mod went with exactly one Lightkeeper. Those are too old for v2.2, and v2.1 takes only its own.

## The number

It is in three places: `API` in `tools/split_menu.py` (what is made here needs it), `fits` in `server/addmenu.py`, and `FITS` in `Mod.java`. The version that the player sees is
`VERSIONS` in `tools/split_menu.py`, and has nothing to do with it.

- A mod needs something new of the server: `API` one higher, and both numbers of `fits` with it, as an older server cannot run the mod and the lower end only stays if the server still
  runs the older mods.
- The server no longer has something that a mod needs: the same.
- Anything else: the numbers stay.

**The custom emotes** need little of the server, and `tools/test_modapi.py` has the whole list. It fails as soon as that changes. **The mod menu** reaches into many parts of the server. There is no such
list for it, so after a change to the server it has to be tried with the menu that people have, and the number goes up if that does not work.

## Making them

`android/app/build.sh` makes both next to the app, and signs them with its key. With a key of your own, the app and the mods go together; for Windows and PS5 give `tools/release.py` the public
half as well: `LK_MOD_KEY=$(python3 tools/sign_mod.py KEY.pem)`.
