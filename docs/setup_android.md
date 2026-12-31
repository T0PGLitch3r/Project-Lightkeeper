# Android: step by step

The app runs **your own** copy of the game on the phone itself, against a server on the same phone. No root, no computer, no internet.
It has no game files in it. This is a first test version: it was made on a Pixel 10, and other phones have not been tried.

## What you need

- A phone with a 64-bit ARM processor and **Android 11 or newer**, with about **3 GB** of free space besides the game (about 23 GB if you copy its files instead of moving them)
- **Your own copy of Destiny: Rising**, with everything downloaded in the game (at first it only has a part of itself: open its *Download Center* and download all): its folder `com.netease.g108na`, and its APK. If the game is still installed on the phone, you do not need the APK

There are no game files in Lightkeeper, and nobody else's copy should be used.

## Without a PC

1. Install **`Lightkeeper.apk`** from the [releases page](../../../releases), open it, and allow what it asks for.
2. Press **Get the files automatically**. The game keeps its files in `Android/data/com.netease.g108na`, which Android has locked for every app since version 11. The free app
   [Shizuku](https://shizuku.rikka.app/) can open it, without a PC and without root, and Lightkeeper asks it to. If you do not have it yet, the app says what to do:
   1. Install Shizuku. Switch on Wi-Fi, the phone's *developer options* (tap the build number seven times), and in them *Wireless debugging*.
   2. In Shizuku, tap *Pairing*. In *Wireless debugging*, tap *Pair device with pairing code*, and type the code into Shizuku's notification. Then tap *Start* in Shizuku.
   3. Go back to Lightkeeper, press the button again, and allow it to use Shizuku.

   *Copy* leaves the game as it is and needs about 20 GB. *Move* needs only about 3 GB, but deletes the files from the game itself, which has to download them again to be played
   online. If it is interrupted, press the button once more: it goes on where it stopped. Shizuku is not needed afterwards, and *Wireless debugging* can be switched off again.

   Without Shizuku: move the folder `com.netease.g108na` to a place like `Download` with a file manager that can, and press **Choose the folder myself**.
3. If it asks for it, press **Choose the game's APK**. A file with several parts (`.xapk`, `.apks`) works too.
4. Press **Set up**. The game starts once by itself, and Lightkeeper makes the offline server's files from it. That takes a few minutes; it closes by itself at the end.
5. Press **Play**.

Lightkeeper keeps the game's files in `Android/obb/lightkeeper.android`, where no other app can get at them. **Android deletes that folder when you remove Lightkeeper**, so
update the app by installing the new one over it. You can also put the folder and the APK into a folder `Lightkeeper` next to `Download` yourself: the app moves them from there.
Your own emotes stay in `Lightkeeper/emotes`. **Mods**, **Add emotes (.bin)** puts them there.

## A backup, for a new phone or if the game is gone

**Back up** on the first page writes your game's files, the parts of its app that are needed and your save to a place of your own. Which one, you choose on the page **Settings** under
**Upload provider**. Lightkeeper itself does not sign in anywhere: it gives the backup to the app of that provider, which has to be installed and signed in.

| Provider | Free space (it can change) | How it works |
| --- | --- | --- |
| Google Drive | 15 GB, with Gmail and Photos | Android asks where to save |
| MEGA | about 20 GB | Android asks where to save; leave MEGA open until its uploads are done |
| OneDrive | 5 GB | Android asks where to save, if the app is in the menu there |
| Dropbox | 2 GB | Android asks where to save, if the app is in the menu there |
| MediaFire | about 10 GB | the parts are shared with its app, 1 GB each |
| This phone, SD card or USB | what is free | Android asks where to save |
| Another app | | in the file chooser, or by sharing |

A big game is split into parts. Where Android asks where to save, it asks once for each part; then it runs in the background with a bar in the notifications, and says when it is done. The app
there uploads the parts by itself; until then it keeps a copy of them on the phone, so with little space it takes several goes. Look there if all parts are complete before you delete anything,
and do not share them: it is your own copy of the game.

To get it back, on this phone or a new one: install Lightkeeper, press **Restore a backup**, open the place in the file chooser and mark all the parts. MediaFire is not in the file chooser:
download the parts with its app first, and then choose them in Downloads. They can come in any order and in several goes; the app says which ones are missing. Destiny: Rising does not have to
be installed. Then press **Set up**, as the first time.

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

- **A file is missing or too small:** the copy was interrupted. Do it again: it goes on where it stopped.
- **"Your game has only downloaded a part of itself":** you can play, but many places are missing. Download everything in the Download Center of the **real Destiny: Rising app** (the one inside Lightkeeper cannot download: it is offline), then press **Update the game's files** and **Set up** once more.
- **Setting up did not work:** try it again and keep the app open. If it goes on like that, press **Send the log**.
- **The game closes by itself:** open the app again and press **Send the log**. Close other big apps first, switch off *Whole map always loaded*, and press
  *All graphics back to Auto* at the end of **Settings**. That works without starting the game.
- **A new version does not install over the old one:** it was signed with another key. The app of the releases page always has the same key; one
  that you have built yourself has your own. Removing the app deletes its save.

How the app works, and how to build it: [`../android/README.md`](../android/README.md).
