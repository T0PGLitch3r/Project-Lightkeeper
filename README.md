<p align="center"><img src="docs/images/banner.webp" alt="Lightkeeper" width="100%"></p>

# Project Lightkeeper: Windows, Android and PS5

Play your own copy of **Destiny: Rising** (NetEase, Android) offline: as a normal program on Windows, on an Android phone, or on a jailbroken PS5. NetEase
[closes the servers](docs/setup_windows.md) on 21 February 2027. Here a small server on your own computer, phone or console takes their place, so the game stays playable.

| | |
|---|---|
| **This edition** | **T0PGLitch3r** (main author), **Claude** by Anthropic (co-author) |
| **Built on** | [**Project Lightkeeper** by **KIexster** and contributors](https://github.com/KIexster/Project-Lightkeeper), who made the Windows loader, the server and the launcher |

## This has no game files. Bring your own

You need the game from **your own install**. Nothing of it is in this repository or in the releases, the programs do not download it, and nobody here can give it to you.
Please do not ask for it or post links to it.

**Copy yours before 21 February 2027.** New accounts are off since 20 December 2026 and the game has been taken out of the stores. When the servers close, it cannot download its files any more.

## How to play

| | |
|---|---|
| **Windows** | [`docs/setup_windows.md`](docs/setup_windows.md): copy your game out of MuMu Player with one click, press *Prepare* once, then *Play* |
| **Android** | [`docs/setup_android.md`](docs/setup_android.md): set up Windows first, copy one folder to the phone, install the app |
| **PS5** | [`docs/setup_ps5.md`](docs/setup_ps5.md): set up Windows first, copy the folder to a jailbroken PS5 and start it with [Playden](https://github.com/leolobato/playden-ps5) |

In short, for Windows:

1. Let the game finish all its downloads in MuMu Player, then close MuMu.
2. Download the Windows `.zip` from the [releases](../../releases) and extract it, with about 30 GB free.
3. Double-click `Copy game from MuMu.bat`.
4. Open `lightkeeper.exe`, press **Prepare** (about ten minutes, once), then **Play**.

## What this edition adds

- **Android:** an app that runs the game and the server on the phone itself, without root ([`android/`](android/README.md)). A first test version, made on a Pixel 10.
- **PS5:** runs on a jailbroken console through Playden, with the game and the server in one program ([`docs/setup_ps5.md`](docs/setup_ps5.md)). Tried on one PS5.
- **Custom emotes** in the game's quick emote wheel, three to start with and your own: [**how to add them**](emotes/README.md).
- **A mod menu** on Windows, Android and PS5, as a file of its own that you add: fly, noclip, teleport, field of view, speed of the world, God mode, all activities, no borders ([`docs/mod_menu.md`](docs/mod_menu.md)).
- **A free store:** everything costs nothing, and no payment service is ever asked ([`docs/store.md`](docs/store.md)).
- **The whole map** stays loaded when you are out of bounds.
- **AMD:** a way around a driver fault that closed the game on Radeon RX 9000 cards ([`docs/driver_guard.md`](docs/driver_guard.md)).
- **An easier start:** one click copies the game from MuMu, and another makes the folder for the phone.

What is new, changed and removed: [`docs/changes.md`](docs/changes.md).

It is a modified version of the original, from 29 December 2026. Please do not report problems with this edition to KIexster's project.
What follows is about both projects.

## How it works

The APK already ships `libGame.so` built for **x86_64**. Instead of recompiling or rewriting the
engine, `drloader` is a native Windows program that:

1. Loads the game's ELF libraries into memory (custom ELF loader, `fs:`→`gs:` TLS rewrite).
2. Resolves their Android imports with our own implementations on top of Win32 (a "bionic shim").
3. Provides a minimal fake JVM/JNI that answers the engine's calls into Java, including the NetEase SDK.
4. Bridges Vulkan to a Win32 window, mouse/keyboard to Android input events, OpenSL ES to WASAPI.
5. Keeps networking **off** by default. With `--server PORT`, every connection goes to the local
   server emulator on loopback; nothing ever reaches the official servers.

## Status

| Milestone | State |
|---|---|
| M0 Toolchain (clang, CMake, Ninja) | done |
| M1 Loader: libraries load, all constructors run | done |
| M2 Engine init: fake JNI, APK assets, overlay file system, Python scripts run | done |
| M3 Image: Vulkan on a Win32 window | done |
| M4 Input (mouse as touch, keyboard) and audio (OpenSL ES) | done |
| M5 Server emulator: launcher, patch check, SDK login, login server, game server | **in progress**: most of the game can be played alone (list below). Next: what the bosses do, fireteams |

What works in M5. Many missions and activities are worked out from their level scripts, so they are not exactly as in the live game.

| Part | What you can do |
|---|---|
| Story | the quests ([notes](docs/quests.md)), the first missions ([1](docs/prologue.md), [2](docs/unsheathed.md)) and the later ones ([notes](docs/missions.md)) |
| Haven | talk to its people, sit down, play the arcade machines, pet the cat ([notes](docs/haven.md)), play [football](docs/football.md), [fish](docs/fishing.md), see other players ([notes](docs/others.md)) |
| Other places | enemies, chests and loot, on foot or with a [Sparrow](docs/sparrow.md); [bounties](docs/bounties.md), [daily commissions](docs/commissions.md), [exploration](docs/exploration.md) |
| Characters | 22, with most of their abilities; weapons and artifacts; all can be [upgraded](docs/upgrades.md). [Emanare](docs/emanare.md), [Relic Enchantment](docs/enchant.md), the [wardrobe](docs/wardrobe.md) |
| Strikes and raids | strikes, operations, raids and the Legendary Campaign ([notes](docs/strikes.md)), [Showdown on the Leviathan](docs/leviathan.md), the [shields](docs/shields.md) of the enemies |
| Activities | [Morgran's Prey](docs/prey.md), [Legacy](docs/legacy.md), [Realm of the Nine](docs/nine.md), [Operation Cordon](docs/cordon.md), [Mutated Shield](docs/mutated.md), [Shifting Gates](docs/shifting_gates.md) and [Bulwark Ops](docs/bulwark.md) for one player, [Iron Commander](docs/commander.md), [Training Ground](docs/training.md) |
| Together | [fireteams](docs/fireteams.md), [PvP matches](docs/pvp.md) with bots in the empty places, [Packs](docs/clan.md) with their Wolf Den, [voice chat](docs/voice.md): so far between several games on one PC, the voice only with test sounds |
| Side games | [Sparrow races](docs/races.md) against five bots, [card duels](docs/duels.md) against the characters |
| Season and profile | the season and the Battle Pass ([notes](docs/season.md)), [Triumphs](docs/triumphs.md), the [reputation](docs/reputation.md) of the destinations, [rankings](docs/rankings.md); the profile, mail, friends and chat ([notes](docs/social.md)); shops and draws; the [Download center and the ranks of the Black Market](docs/bonuses.md) |

**Not there yet:** playing together from different PCs, parts of the raids Crota's End and Fall of the Great Spire, wars between Packs, and what is special about many bosses.

Details, findings and decisions: [`docs/port.md`](docs/port.md) and [`docs/network.md`](docs/network.md).

## Layout

| Path | What |
|---|---|
| `loader/` | `drloader` (C17, clang): ELF loader, bionic shims, JNI, Vulkan, input, audio, SDK |
| `launcher/` | `lightkeeper.exe` (Rust): options and saves in a window, then the server and the game together (`docs/launcher.md`) |
| `server/drserver.py` | Local server emulator (HTTP/HTTPS with its own CA, patch files, login, gate logging) |
| `tools/` | Copying your game out of MuMu Player (`mumudump.py`), listing the packs it lacks (`packs.py`), making the files that the emulator needs from it (`gamedata.py`); analysis scripts: disassembly helpers, dex strings, read-only memory search, Python code object dump, ETW/pktmon packet extraction, KCP session decoder |
| `android/` | The Android app: `liblightkeeper.so`, Python for the server, the screens, and how to build them |
| `setup/`, `*.bat` | Copying the game out of MuMu Player, and the folder for the phone |
| `docs/` | Project notes |
| `toolchain/env.ps1` | Puts the local toolchain on `PATH` |

Not in the repository (local only): `dump/` (your device copy of the game, which also holds your
login tokens: **never share it**), `runtime/` (logs, captures, the emulator's CA key), `toolchain/`
downloads and `build/`.

## Building and running

Requirements: Windows 10/11 x64, LLVM/clang, CMake, Ninja, a Vulkan GPU, Python 3 (for the server).

```powershell
. .\toolchain\env.ps1
cmake -S loader -B build\loader -G Ninja
cmake --build build\loader
.\loader\run.ps1                       # offline: starts the launcher
```

With the server emulator (two terminals):

```powershell
python -I server\drserver.py --port 47000
.\loader\run.ps1 --server 47000
```

Or both at once, with one program: [`docs/launcher.md`](docs/launcher.md).

The emulator reads the game's own tables from your copy: who stands where, what things cost, what a hit does. Without them
Haven is empty, and there are no enemies. The launcher takes them from the game with one button (**Prepare**), and so does
`python -I tools\prepare.py` ([`docs/prepare.md`](docs/prepare.md)). By hand, `tools/gamedata.py` takes them from the running game, once (it only reads):

1. Start both as above, log in, and when you stand in Haven: `python -I tools\gamedata.py`
2. Close both. Start the emulator with `$env:DRGATE_LEVELS = "1"` set in its terminal, and the game. Stand in Haven until
   the emulator says that the client has loaded everything (about three minutes), and run `python -I tools\gamedata.py`
   again: now it also gets the places and the skills of the enemies.
3. Close both. From now on start them as always (`$env:DRGATE_LEVELS = ""` in that terminal).

Useful options: `--touch-keys` (WASD, Space, E... press the touch buttons, see `docs/window.md`), `--mouse` (the game's own mouse and keyboard controls, see `docs/mouse.md`), `--upscale MODE` (draws the world at a lower size and scales it with SGSR, FSR 1 or FSR 3.1, see `docs/upscaling.md`), `--run-seconds N`, `--capture-frame N`, `--tap SEC,X,Y`, `--drag SEC,X1,Y1,X2,Y2`, `--log-level 3`, `--debug`.
Do not press **"Repair Game"** in the launcher: it would delete the game's resources.

## Contributing

Contributions are welcome, including AI-assisted ones. Start with [`CONTRIBUTING.md`](CONTRIBUTING.md) (setup and open tasks) and read [`AGENTS.md`](AGENTS.md): it has
the project rules, build/run/debug workflow and conventions, and it is what coding agents should load.

## Ground rules

- No game assets, game binaries or keys are distributed.
- The loader never connects to NetEase's servers, and the project does not touch the live service or
  its anti-cheat.
- Captures, logs and dumps of a personal account stay private.

## License

The code and documentation of this project are licensed under the
[GNU Affero General Public License, version 3](LICENSE) (AGPL-3.0-only). You can use, change and share them. If you
distribute a modified version, or let people play on a server that runs one, you must offer them its source code under
the same license.

An additional permission allows combining the project with the game's own closed-source client. The license covers only
our work: it gives no rights to Destiny Rising, its files or its trademarks, which belong to their respective owners.
This project is not affiliated with NetEase, Bungie or Anthropic. Details: [`NOTICE.md`](NOTICE.md).
