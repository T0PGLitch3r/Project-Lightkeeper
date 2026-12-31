# How to add custom emotes

Custom emotes go into the game's own **quick emote wheel**. They are a mod of their own, and work with or without the mod menu.

## 1. Add the mod

Download **`Lightkeeper-custom-emotes.zip`** from the same [release](../../../releases) as your Lightkeeper. **Leave it zipped.**

| Version | How to add it |
|---|---|
| Windows | Close the game. In the launcher, open **Mods**, press **Add mod** and choose the file |
| Android | Close the game. In the app, open **Mods**, press **Add mod** and choose the file |
| PS5 | Close the game. Copy the file into `/data/playden-import/Lightkeeper`, next to the folder `server` |

It works with Lightkeeper v2.2 and later, on all three. Lightkeeper tells you if you need a newer one. Lightkeeper v2.1 only takes the file of its own release.

You now have three emotes: *Bounce*, *Hello* and *Robot*.

## 2. Add your own emotes (optional)

Put your files straight into the `emotes` folder, not into a folder inside it:

| Version | Where the folder is |
|---|---|
| Windows | `emotes`, next to `lightkeeper.exe` |
| Android | From v2.3 on: in the app, open **Mods**, press **Add emotes (.bin)** and choose the files. Or copy them to `Lightkeeper/emotes` in the phone's internal storage |
| PS5 | `/data/playden-import/Lightkeeper/emotes` |

It takes:

- **`.bvh`**: one emote per file. Blender (*File > Export > Motion Capture*) and most motion capture tools can make these.
- **`.bin`**: a pack with many emotes, with sound and pictures if the pack has any. Only packs that begin with `VEP1` work.

New files show up after a few seconds, even while the game is running. Each emote has a picture on its tile: the one from the pack, or one drawn from its own pose.

## 3. Equip an emote

1. In the game, open **Characters**, then **Appearance**, then the emotes.
2. Open the tab **Custom**, next to *Quick* and *Victory*.
3. Pick an emote and press the button below it.
4. Choose one of the nine places.

It is now in your quick emote wheel, and stays there after a restart. Moving stops an emote. Only you can see it.

## If the emotes are missing

| What you see | What to do |
|---|---|
| No **Custom** tab | Wait about 30 seconds after you reach Haven, then open the page again. If it is still not there, check step 1 |
| PS5: no **Custom** tab | Look for a folder `emotemod` next to `server`. Lightkeeper makes it when it accepts the mod. If it is not there, the zip is in the wrong place, was unzipped or renamed, or `server` was not updated |
| Only *Bounce*, *Hello* and *Robot* | Your files are not straight in the `emotes` folder |
| A file has a message in place of an emote | It could not be read. The message says why |

To remove the mod, use **Remove** on the Mods page. On a PS5, delete the zip. Your own files stay, and the wheel has the game's emotes again.

Only use movements and music that you made or have the right to use, above all if you share them. How it works inside: [`docs/emotes.md`](../docs/emotes.md).
