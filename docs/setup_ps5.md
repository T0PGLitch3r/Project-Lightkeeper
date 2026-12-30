# PS5: step by step

Lightkeeper also runs on a jailbroken PS5, through [Playden](https://github.com/leolobato/playden-ps5), which runs Windows programs there. It is the Windows version with one
more program, `drloader-ps5.exe`, that has the server in the same process as the game. It was tried on one PS5, so other consoles and firmwares may behave differently.

It has no game files in it. You need your **own copy of Destiny: Rising**, as on Windows.

## What you need

- A PS5 with Playden already working on it. What that needs is in [its guide](https://github.com/leolobato/playden-ps5#readme)
- The Windows version, set up, prepared and played once: [`setup_windows.md`](setup_windows.md). The PS5 uses that folder. Stand in Haven for a minute, so that the
  mod menu learns the names of the places
- About 30 GB of free space on the console, and a way to copy files to it, such as FTP

## 1. Add the PS5 files on the PC

1. On the [releases page](../../../releases), download **`Lightkeeper-PS5-playden.zip`**.
2. Extract it **into** your Lightkeeper folder. Let it replace the files of `server`:

| File | What it is |
|---|---|
| `build\loader\drloader-ps5.exe` | The program that Playden starts. The normal `drloader.exe` stays as it is |
| `server\` | The server with the mods, of the same version. `embedded_entry.py` in it starts it inside that program |
| `PS5-START.txt` | The arguments of step 3, to copy |

## 2. Copy the folder to the PS5

Copy the whole folder to `/data/playden-import/` on the console and call it `Lightkeeper`, so that this file exists:

```
/data/playden-import/Lightkeeper/build/loader/drloader-ps5.exe
```

It is about 20 GB, so it takes a while. If you chose the game's data folder by hand on Windows, `dump\data\com.netease.g108na` is only a link to it: check that
the files themselves have arrived.

**Keep this folder to yourself**: it holds your copy of the game.

## 3. Add it in Playden

1. Open **Import games**, choose **Look for games** and pick `Lightkeeper`.
2. As the program that starts the game, choose **`build/loader/drloader-ps5.exe`**. Not `lightkeeper.exe`: it starts other programs, which does not work there.
3. Let it play from the folder where it is. If Playden moves the game to its own storage, the paths below are wrong.
4. In **Game settings**, **Extra arguments**, put this, all in one line:

```
--embedded-server Z:/data/playden-import/Lightkeeper --server 47000 --lib-dir Z:/data/playden-import/Lightkeeper/dump/apk/lib/x86_64 --data-root Z:/data/playden-import/Lightkeeper/runtime-ps5-test --dump-root Z:/data/playden-import/Lightkeeper/dump --apk Z:/data/playden-import/Lightkeeper/dump/apk/base.apk --run-seconds 0 --width 1280 --height 720 --log-level 3
```

If your folder has another name or place, change it in all five paths. `Z:` is the root of the console's files.

## Updating

Close the game and copy the folders `build`, `server` and `emotes` of the new zip over those in `/data/playden-import/Lightkeeper`. All are needed, and so are the new `Lightkeeper-mod-menu.zip` and `Lightkeeper-custom-emotes.zip` if you use them. Your save is not touched.

## 4. Play

Start it in Playden. The server needs some seconds before the game appears.

- **Your save** on the PS5 is `runtime-ps5-test/gate_db.json`, apart from the one of the PC. To go on with the character of the PC, copy `runtime/gate_db.json` into
  `runtime-ps5-test` while the game is closed. Keep a copy of the one that it replaces.
- **Custom emotes:** copy `Lightkeeper-custom-emotes.zip` to the same place as the mod menu, also zipped ([`emotes.md`](emotes.md)).
- **Mod menu:** copy `Lightkeeper-mod-menu.zip`, still zipped, into the folder `Lightkeeper` on the console, next to `server`. **L1 + R3** opens and closes it ([`mod_menu.md`](mod_menu.md) has all buttons). It is drawn into the picture of the game. It opens and can be used on a PS5. Its letters come from a font inside the program, as a console has none.
- **Typing:** a keyboard for the controller appears when the game wants a text, such as the name of a character ([`text_input.md`](text_input.md)). A USB keyboard works too.
- **Colours too bright or pale:** the lines `the screen takes format` and `vkCreateSwapchainKHR` in `runtime-ps5-test/drloader.log` say which kind of picture the console offers and which one the game got.
- `--run-seconds 0` means until you close it. `--width` and `--height` are the size of the picture.

## If something goes wrong

| What you see | What to do |
|---|---|
| It closes at once | Look into `runtime-ps5-test/drloader.log`. It says which file is missing |
| `expected bundled python/python.exe, python314.dll and server/embedded_entry.py` | One of these three is not in the folder, or the path after `--embedded-server` is wrong |
| `embedded server: not ready` | The server did not start within a minute. The log of Playden has the error of Python |
| `cannot open … base.apk` | The path after `--apk` is wrong, or `dump` was not copied |
| Flying, size, view or the FREE labels do nothing | Mod menu, page **Move**: `Mods inside the game` near the end should say `running` about half a minute after you are in Haven. If not, the top of the page says why |
| Haven is empty, no first mission | **Prepare** was not run on the PC, or the folder `runtime` was not copied |

When all is well, the log has `embedded server: TCP and UDP ready on loopback port 47000`.

The logs are `drloader.log` and `server.log` in `runtime-ps5-test`. They can hold data of your session, so read them before you show them to somebody. **Never share** the folder `dump`
or a whole `runtime` folder.

## How it works

On Windows, `lightkeeper.exe` starts the server and the loader as two programs. Under Playden, a program could not start another one (seen with Playden 0.15.0-beta.1), although the
loader, Python and the server each ran on their own. So `drloader --embedded-server ROOT --server PORT` loads `ROOT/python/python314.dll` and runs the server in a thread of its own
(`loader/src/embedded_server.c`). `server/embedded_entry.py` is what it runs there: it starts `drserver` as it is, and tells the loader when TCP and UDP are ready. If that takes more than
60 seconds, the game does not start. When the game ends, the server gets 5 seconds to stop.

Nothing else is different, and without `--embedded-server` the loader does what it always did. The server still listens on 127.0.0.1 only.

- The save goes to the folder of `--data-root`. What **Prepare** has made (`runtime/tables`, `runtime/levels` and so on) is still read from `runtime`.
- What needs another program does not work: the server cannot read in new recordings (`recordings.md`). Do that on the PC.
- What the game writes down for the mod menu goes to the folder of `--data-root`, but the menu looks in `runtime`. So the page *Move* cannot show how much of the map is
  loaded, and the names of the places are those that the PC has found (`runtime/mod_names.json`).

`python -I tools/test_embedded_entry.py` checks the start and the stop with a mock server. How to build `drloader-ps5.exe`: [`release.md`](release.md).
