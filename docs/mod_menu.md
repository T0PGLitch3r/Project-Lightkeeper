# The mod menu

For playing alone, against the server on your own computer or phone.

**Windows:** F1 or Insert opens and closes it. Use the mouse, or Tab, the arrows and Enter. **Controller** (Windows and PS5): see below. **Android:** the button with the gold star.

The download comes without it. It is a file of its own, **`Lightkeeper-mod-menu.zip`**, the same one for all three. Leave it zipped.

| Version | How to add it |
|---|---|
| Windows | Launcher, *Mods*, **Add mod**. *Remove* takes it away |
| Android | App, *Mods*, **Add mod**. *Remove the mod menu* takes it away |
| PS5 | Copy it into the `Lightkeeper` folder on the console, next to `server`. Delete it there to be without the menu |

It goes with one version of Lightkeeper only: after an update, add the new one. How that works is in `server/addmenu.py`. In a copy of the source the menu is always there.

| Page | What is there |
|---|---|
| Move | Fly, noclip, sword skating, your Sparrow in social spaces ([`sparrow.md`](sparrow.md)), no *Turn Back* areas, the whole map always loaded, your position |
| View | Your size, field of view, speed of the world |
| Cheats | God mode, infinite ammo, a free store ([`store.md`](store.md)), swords |
| Teleport | Saved spots, the next goal of a mission, the places of the map you are on |
| Places | All maps, with a search |
| Activities | Missions, strikes, raids and the rest, with a search |

| Controller | Xbox | PlayStation |
|---|---|---|
| Open and close | **LB + R3** (press the right stick in) | **L1 + R3** |
| Up and down, change a slider | D-pad or left stick | D-pad or left stick |
| Choose | A | Cross |
| Other page | LB, RB | L1, R1 |
| Scroll | LT, RT | L2, R2 |
| Close | B | Circle |

While you fly, the **D-pad** takes you up and down and **L3** (held) makes you faster.

While it is open, the game sees nothing of the controller. Searching needs a keyboard; on the PS5 one appears on the screen when you choose the search.

While it is closed (Windows): **F2** fly, **F3** noclip, **F4** God mode, **F5** save this spot, **F6** go to the last saved spot, **F7** slow motion,
**F8** own field of view, **F9** everything back to normal. Flying: WASD, Space up, Ctrl down, Shift faster.

Trips, activities and swords do not work in the first story mission. Finish it, or press *Skip the first mission* on the page Teleport. Saved spots, the
sliders, the whole map, the Sparrow in social spaces and the free store stay after a restart (`runtime/mod_menu.json`). Everything else is off again.

## How it works

- `server/mods.py` has the pages, as lines of text, and does what the server can do: trips, activities, damage, ammo, items.
- `server/client/mods.py` is the half inside the client: flight, camera, clock, borders, the map, the prices of the store. The server sends it when the player is in a place. The client
  does not compile text, so `py -3.11 tools/clientmods.py` makes `mods.json` of it, and `server/clientcode.py` changes that into the game's own numbers for the instructions
  with `runtime/opmap.json`, which the player's own copy of the game gives. Nothing of the game is changed on the disk.
- `loader/src/menu.c` draws it on Windows (a layered window over that of the game; with `--menu-in-picture`, and always with `--embedded-server`, into the picture of the game: `menu_vk.c`), and `Overlay.java` and `MenuView.java` on Android. Both ask `GET http://drloader.local/mods`.

### Loadouts

The page *Loadout* (`server/loadouts.py`) changes what you wear, from anywhere outside the first mission and races:

* the character, and his primary and power weapon: one of yours, or any of the game. One that you do not have is yours for good then;
* its gear level, stars, perks (only those that this weapon can have) and three mods;
* the four artifacts, or the best ones that you own and no other character wears.

*Save what I wear now* keeps all of that, up to 40 times, in the save of your character. Picking a saved one puts it on: character, weapons with the perks and mods
that they had, artifacts. If something of it has been dismantled, it says so and puts on the rest.

While you are on a weapon, mod, artifact or saved loadout, the game shows its picture beside the menu: with the mouse or a controller at once, on a phone with the
first tap (the second one takes it). They are the game's own icons, loaded by the game from your files: the menu says which line you are on (`set=look`),
`Loadouts.look` finds the names of the icons, and `show` in `client/mods.py` draws them. Nothing of the game comes with Lightkeeper.

The changes go the way of the game's own inventory, so the game shows them everywhere. The names come from the client, which writes them down once.

### Maps that are not there

*Places* and *Activities* only show maps whose files your copy of the game has. The tables name 44 more, tests of the developers whose files were never released, and
the client goes back to the title screen when it is sent to a map without files. When it logs in, it says which ones it lacks (`Space.UploadNonexistentMap`,
`GateSession.no_maps`). If a released map is among them, because its pack was not downloaded, the page says so.

### When something does not run

The half in the client answers the server (`Mods.answered`): that it runs, or what went wrong. Without an answer it is sent again, up to 8 times, and the page *Move*
says why at the top. `Mods inside the game` at the end of that page says `running`. Every job of the server's clock has its own safety net (`GateSession.work`):
before, one that failed kept the mods, the store and all later jobs from running at all.

### The whole map

The client leaves out what cannot be seen from where a player may be, and every part of the map whose box he is not in. Out of bounds the ground is gone, then.
With the switch on, all parts are asked for one after the other and kept, except those that belong to quests, events, weather or the steps of a mission.

On Windows it stops while less than 3 GB of memory are free. On a phone that is often so from the start. There it goes on until 800 MB are left; then it keeps the
nearest parts and changes them as the player moves, and below 500 MB it lets the farthest go (`fit` in `client/mods.py`). `tools/test_map.py` tries both with a made-up map.
