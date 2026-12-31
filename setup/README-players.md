# Leonida Outfitters Setup (version 5)

**Most players do not need this page: double-click `Install.bat` in the folder above.** It does all the steps below.
This page is for doing it by hand in a command window. Python is included: where a command says `python`, use
`python\python.exe` from this folder, or your own Python 3.10 or newer.

Leonida Outfitters adds over 24,000 pieces (colours included), new sections, more than 2,900 outfits in the game's own Outfits page and our own
shop page to the game's own wardrobe, and hairstyles, hair colours, make-up, nails, piercings, grillz and tattoos to its salon and tattoo pages. To do that,
the game's item files have to be changed. Those files belong to the game, so we do not put them in the download.
**This setup makes them on your PC, from your own game.** The download only holds what Leonida Outfitters adds: lists of
piece numbers, section names, our own piece names and prices, and our own pictures of the hairstyles.

## What you need
- The game, version **1.0.2.1** (the setup checks it and stops if your version is different).
- The Leonida Outfitters plugin in your `mods` folder (from the same download).
- About **2.5 GB free disk space** while it runs, 3.5 GB if it merges with another mod (it leaves about 590 MB behind).
- A mod loader: a `ViceHook.dll` in your `mods` folder (whichever one you use), or VISE 1.0.0. It is not in this download.
  VISE 0.9.10, 0.9.8, 0.9.1 and 0.8.0 work too, and 0.6.2 is the oldest that works. With 0.9.0, a click on the Leonida Outfitters row in the pause menu may do nothing.
- The game **closed**.

## Steps
1. Unzip the setup folder into your `mods` folder (the one with `ViceHook.dll`) or anywhere else.
   `python setup.py find` shows which mods folder and game folder the setup would use (if it finds nothing, name them with `--mods "<folder>"` and `--game "<folder>"`). You can leave out
   `--mods` and `--game` below: the setup then shows what it found and asks before it uses it.
2. Open a command window in that folder and check your game first:
   `python setup.py check --game "<your game folder>"`
   It reads the files it needs from your game and compares each one with the version Leonida Outfitters was made for.
   It changes nothing. "game supported" means you can go on.
3. Build the files (one to three minutes, longer on a slow PC):
   `python setup.py build --game "<your game folder>" --mods "<your mods folder>" --out "<a new empty folder>" --keep-work`
   At the end it checks every file it made and writes `setup.log`. With `--mods`, the pause menu gets one row for
   each of our mods it finds there (Leonida Outfitters, Animations, World Builder), and on LarpCity v1.4 or newer
   also LarpCity's own "LARP settings" row (`--layer-row on|off` to choose yourself). The pause menu holds 11 rows at most. `--keep-work` keeps its work
   folder (about 1 GB), so a later change of the pause-menu rows does not need a full build.
   For Immersive add `--edition immersive`, for Immersive + Pause Menu `--edition immersive-menu`. Their outfits plugin and settings are put in place by `Install.bat` only.
4. Install them (game closed):
   `python setup.py install --game "<your game folder>" --mods "<your mods folder>" --from "<the folder of step 3>"`
   Before it copies anything, it makes a backup of every file it would replace.
5. Start the game. Open the wardrobe: the new pieces are in their sections, almost all with a small pink corner on the tile.

## Remove it
`python setup.py uninstall --game "<your game folder>" --mods "<your mods folder>"` (game closed)
puts back every file exactly as it was before step 4, and removes what the setup added.
**Before you remove Leonida Outfitters, take its pieces off your character and save.** If you play and
save without Leonida Outfitters, the added pieces leave that save. The game's own clothes stay. Install it again and you
can take the pieces again for free. In both Immersive versions you have to buy or find them again.

## After you add or remove one of our other mods, or update the program you play with
With VISE, the Leonida Outfitters row is added by VISE each time the game starts, so it stands beside the rows of other VISE mods: the
setup puts `0-WardrobeStudioRow.asi` into VISE's `plugins` folder for that. If you add VISE later, or take it out, run
the setup again, so that the row is there. If another mod of this set has a row in the pause menu too, all of its rows
and Leonida Outfitters's are made the usual way instead.

The pause-menu rows are made by this setup. Build only the rows again (needs the kept work folder):
`python setup.py build --game "<your game folder>" --mods "<your mods folder>" --out "<the folder of step 3>" --keep-work --only pause,pack,verify,manifest`
then step 4 again. Until then a removed mod's row stays in the menu and does nothing but close it.

## After a game update or a Leonida Outfitters update
- **Leonida Outfitters update:** run steps 3 and 4 again with the new setup. Install replaces its own files and keeps
  the first backup.
- **Game update:** run step 2. If it says "not supported", uninstall Leonida Outfitters and wait for an update that
  supports the new game version. Do not use files built for an older game version.

## If it stops
- "not supported": your game is a different version. If only a game file was changed, the setup names it and asks if you
  want to go on.
- "already there and are not ours": another mod uses the same files (for example its own `rpf\data.rpf` in the mods
  folder). Only one mod can own each of those files. You can choose to replace it (`--force`; uninstall puts it
  back), but the other mod's change is then gone while Leonida Outfitters is installed.
- `setup.log` (in the output folder) shows every step. It names your folders only as `<game>`, `<mods>` and `<out>`,
  so you can post it when you ask for help.

## What is in this folder
- `setup.py`: the setup. `recipe\`: what Leonida Outfitters adds (no game files). `supported.json`: fingerprints
  (SHA-256) of the game files the setup reads, to check your game version.
- `tools\psinw\`: our file writers (Python). `tools\vicerpf\vicerpf.exe`: the archive tool vicerpf by Ethan Aldrich,
  MIT licence (see `THIRD-PARTY.md`).
