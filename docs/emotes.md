# Emotes of your own

How to add and equip them, step by step: [`emotes/README.md`](../emotes/README.md).

A mod of its own, `Lightkeeper-custom-emotes.zip`: it goes with or without the mod menu, and is added the same way ([`mod_menu.md`](mod_menu.md)). It brings
three small emotes of Lightkeeper (*Bounce*, *Hello*, *Robot*), and those that you put into the folder `emotes`:

| Version | The folder |
|---|---|
| Windows | `emotes`, next to `lightkeeper.exe` |
| Android | `Lightkeeper/emotes` in the internal storage of the phone |
| PS5 | `emotes` in the Lightkeeper folder, next to `server` |

It takes **`.bvh`** files, and `.bin` packs (those that begin with `VEP1`), which hold many emotes in one file, with their sounds if they have any. Blender writes `.bvh` (*File, Export, Motion Capture*), and most motion capture does. The person in it needs joints with usual names
(hips, head, and for each side arm, forearm, hand, thigh or upper leg, leg, foot), and stands with his arms out or down in the pose of the offsets. Fingers and
faces are not used. At most three minutes of each are played. A new file is there after a few seconds, also while the game runs.

In the game: *Characters*, *Appearance*, the emotes, tab **Custom**, next to *Quick* and *Victory*. The character there shows the one you pick. The button below
sets it: choose one of the nine places, and it is in the game's quick emote wheel like any other. An emote of the game in the same place takes over again. What is
set stays after a restart. If its file or the mod is gone, the place has the game's own emote again.

An emote goes on until you walk or start another one. It looks best with no weapon in your hands, as in Haven. Only you can see it.

Use only movements that you made or have the right to use. The folder is not part of what is shared here: `.gitignore` leaves out everything in it but its README.

## How it is made

`server/emotes.py` makes the same thing of every file: for each picture, where each of 23 bones points and where its front is, as seen by the person. That does
not depend on how a skeleton is built. The client gets it as `/sdcard/lightkeeper_emote.bin`.

`dance` in `server/client/emotes.py` finds the bones of the character by name and by what hangs on what, measures from how he stands which axis of each bone points
along it and which to its front, and turns the bones with a `LocalPoseModifier` of the engine (`SetPoseModifier` of the character's actor). Nothing says what
the engine does with such a change, so before the first emote one bone is moved for a moment, to see it (`WAYS`): it takes the place of the bone's own turn, or
comes before or after it. What was found is in `lightkeeper_emote_report.json`, in `runtime/sdcard` on a PC.

The tab (`tab_page` in `server/client/emotes.py`) is a third one next to those of `CharacterExteriorMainNewUI`, made of the page's own parts. The page
opens in the client without a picture, so it was tried there with a made-up character; with a real one the preview moves the skeleton of the page's own model.

Each emote has a number that the game has no emote for, made of its file and its name, so that it is the same tomorrow. `game_page` puts these numbers into the few
functions of the client that say what an item is (`ItemUtil`, `CAReleaseUtils`) and into the one that plays an emote (`PlayerBehavior.PlayAnim`); the wheel and
the page where one sets it need nothing else. The server keeps them in `looks` under `own`, apart from the emotes of the game (`Emotes.equip`), and tells the client
only once its half answers. So a save goes with a Lightkeeper without this mod as well.

The pictures (`server/emotes_icon.py`) are files next to the client's own, `/sdcard/lightkeeper_icons`, made once. The client registers them with `MUI.AddExternalImageFileWithCallback` and shows
them with `setExternalImage`, as the game does itself for the looks that a player has saved. It says when a picture is there. Until then, or if it cannot be read, a tile has the name.

`python -I tools/test_emotes.py` tries all three on a made-up skeleton, and reads made-up files. A new kind of file is a function in `READERS`.

An emote can have a sound (`Dance.sound`). `server/emotes_sound.py` takes it out of a `.bin` pack that has one. The program plays it next to that of the game: `loader/src/sound.c`, and `Sound.java` on a
phone. The answer to the menu says which one plays and for how long already (`sound|number|ms|volume`), so it is in step with the movement.
