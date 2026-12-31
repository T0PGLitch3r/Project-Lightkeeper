# Android: step by step

The app runs **your own** copy of the game on the phone itself, against a server on the same phone. No root, no computer, no internet.
It has no game files in it. This is a first test version: it was made on a Pixel 10, and other phones have not been tried.

## What you need

- A phone with a 64-bit ARM processor and **Android 11 or newer**, with about **3 GB** of free space besides the game (about 23 GB more if you copy the game's folder instead of moving it)
- **Your own copy of Destiny: Rising**, with everything downloaded in the game: its folder `com.netease.g108na`, and its APK. If the game is still installed on the phone, you do not need the APK

There are no game files in Lightkeeper, and nobody else's copy should be used.

## Without a PC

1. Install **`Lightkeeper.apk`** from the [releases page](../../../releases), open it, and allow what it asks for.
2. Press **Choose the game's folder** and choose your folder `com.netease.g108na`. The game keeps it in `Android/data`. Android does not let other apps look in there, so
   first move or copy it to a place like `Download`, with a file manager that can.
   *Move* is done at once and needs no more space; *Copy* takes a while and about 20 GB.
3. If it asks for it, press **Choose the game's APK**. A file with several parts (`.xapk`, `.apks`) works too.
4. Press **Set up**. The game starts once by itself, and Lightkeeper makes the offline server's files from it. That takes a few minutes; it closes by itself at the end.
5. Press **Play**.

You can also put both into the folder `Lightkeeper` on the phone's internal storage yourself (next to `Download`), or into `Android/obb/lightkeeper.android`. The app finds
them there. Android deletes what is in the second one when you remove the app.

## With the files of the Windows version

If you have the [Windows version](setup_windows.md) ready, its files work as before: double-click **`Make phone folder.bat`** there and copy the folder `phone\Lightkeeper` to the phone's
internal storage by USB. It is about 20 GB. Then the app needs no setting up. **Keep this folder to yourself**: it holds your copy of the game.

## Playing

- **Mods** in the app: what is on when the game starts, such as the free store, God mode or your own field of view.
- **Settings** in the app: more graphics settings than the game has. Start with *Quality level*: the game takes every phone for a weak one, so *Auto* is the lowest. *Medium* is
  a good first try, then go up a step at a time. *Show frames per second* tells how well it runs. The menu in the game has the same page, *Graphics*, so you can see the difference at once.
- The button with the **gold star** opens the mod menu. Drag it to put it somewhere else. See [`mod_menu.md`](mod_menu.md).
- *Whole map always loaded* is off at first. It loads as much as fits into the phone's memory, and the page *Move* shows how much that is.

## If something goes wrong

- **A file is missing or too small:** the copy was interrupted. Choose the folder again, with *Copy*: it goes on where it stopped.
- **Setting up did not work:** try it again and keep the app open. If it goes on like that, press **Send the log**.
- **The game closes by itself:** open the app again and press **Send the log**. Close other big apps first, switch off *Whole map always loaded*, and press
  *All graphics back to Auto* at the end of **Settings**. That works without starting the game.
- **A new version does not install over the old one:** it was signed with another key. The app of the releases page always has the same key; one
  that you have built yourself has your own. Removing the app deletes its save.

How the app works, and how to build it: [`../android/README.md`](../android/README.md).
