# Emotes of your own

The page *Emotes* of the mod menu plays movements on your character: three small ones of Lightkeeper (*Bounce*, *Hello*, *Robot*), and those that you put into
the folder `emotes`:

| Version | The folder |
|---|---|
| Windows | `emotes`, next to `lightkeeper.exe` |
| Android | `Lightkeeper/emotes` in the internal storage of the phone |
| PS5 | `emotes` in the Lightkeeper folder, next to `server` |

It takes **`.bvh`** files, and `.bin` packs (those that begin with `VEP1`), which hold many emotes in one file, with their sounds if they have any. Blender writes `.bvh` (*File, Export, Motion Capture*), and most motion capture does. The person in it needs joints with usual names
(hips, head, and for each side arm, forearm, hand, thigh or upper leg, leg, foot), and stands with his arms out or down in the pose of the offsets. Fingers and
faces are not used. At most three minutes of each are played. After you have put in a file, press *Look into the folder again* or open the page again.

An emote goes on until you walk, press *Stop* or pick another one. It looks best with no weapon in your hands, as in Haven. Only you can see it.

Use only movements that you made or have the right to use. The folder is not part of what is shared here: `.gitignore` leaves out everything in it but its README.

## How it is made

`server/emotes.py` makes the same thing of every file: for each picture, where each of 23 bones points and where its front is, as seen by the person. That does
not depend on how a skeleton is built. The client gets it as `/sdcard/lightkeeper_emote.bin`.

`dance` in `server/client/mods.py` finds the bones of the character by name and by what hangs on what, measures from how he stands which axis of each bone points
along it and which to its front, and turns the bones with a `LocalPoseModifier` of the engine (`SetPoseModifier` of the character's actor). Nothing says what
the engine does with such a change, so before the first emote one bone is moved for a moment, to see it (`WAYS`): it takes the place of the bone's own turn, or
comes before or after it. What was found is in `lightkeeper_emote_report.json`, in `runtime/sdcard` on a PC.

`python -I tools/test_emotes.py` tries all three on a made-up skeleton, and reads made-up files. A new kind of file is a function in `READERS`.

An emote can have a sound (`Dance.sound`). `server/emotes_sound.py` takes it out of a `.bin` pack that has one. The program plays it next to that of the game: `loader/src/sound.c`, and `Sound.java` on a
phone. The answer to the menu says which one plays and for how long already (`sound|number|ms|volume`), so it is in step with the movement.
