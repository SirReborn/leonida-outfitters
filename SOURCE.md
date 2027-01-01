# About this source

This is the code of Leonida Outfitters (called Wardrobe Studio before 2.0), published so you can see what it does. It is source-available, not open source: see
[TERMS.md](TERMS.md).

## What the installer does
`Install.bat` and `Uninstall.bat` only start `setup/easy.py` with the Python that is in the zip. Everything after that is
in these files:

| File | What it does |
|---|---|
| `setup/easy.py` | The questions you see: folders, build, install, uninstall |
| `setup/window.py`, `setup/window/`, `setup/words.py` | The installer's window: a page on your own PC, shown by the browser that comes with Windows |
| `setup/addons.py` | The add-ons you can pick |
| `setup/look.py` | How the installer looks: colors, choices, progress bar |
| `setup/setup.py` | Checks your game version, builds the files, backs up, installs, puts everything back |
| `setup/tools/psinw/` | Writes our pieces, sections, names and prices into copies of the game's lists |
| `setup/tools/psinw/immersive.py` | Both Immersive versions: puts our pieces, prices and racks into copies of the game's stores |
| `setup/tools/psinw/menuprice.py` | Immersive + Pause Menu: gives a price to what no store sells |
| `setup/tools/psinw/paints.py` | Makes the freckles from the skin paints of your own copy of the game |
| `setup/tools/studio/` | Builds the studio of the pause menu pages as a real room from your own copy of the game, and adds it to the copies of two game lists |
| `setup/tools/piclist/picture_list.py` | Writes the list that tells the game about our contact lenses and nail designs |
| `setup/tools/onepass/ours.py` | Makes the store sign, the bags and the studio room at the same time, so that the big files are written once |
| `setup/tools/leonidastore/`, `setup/tools/leonidacars/` | Make our own store and its two vehicles from your own copy of the game |
| `setup/tools/npcbags/`, `setup/tools/watchmodels/`, `setup/tools/watchpaint/`, `setup/tools/holsterguns/` | Make our hats, boots, buckles and watches, and the pistols that sit right in the holsters |
| `setup/icons.py` | Makes the three pictures of the choice box from your own copy of the game |
| `setup/supported.json` | SHA-256 of the game files the setup reads, to check your game version |

The setup scripts send nothing to the internet. The window is served to your own PC only (127.0.0.1, with a random key), and its server button opens our invite in your browser.
The plugin asks GitHub once per game start which release is the newest (`plugin/src/updatecheck.cpp`). To turn that off, set `check = 0` under `[Updates]` in WardrobeStudio.ini. `vicerpf.exe` is a general tool for the game's archives: it also has a window, small web
servers for your own PC and a download of a public name list. The setup uses none of these.

## What the mod is made of

| Folder | What it becomes |
|---|---|
| `plugin/` | `WardrobeStudio.asi`: the Wardrobe Studio row in the pause menu, opens the wardrobe, salon and tattoo pages and puts you back afterwards |
| `uikit/` | `UiKit.dll`: draws messages on the screen and reads keyboard and pad |
| `wsarchives/` | `WardrobeStudioArchives.dll`: lets the game load the files the setup built |
| `viserow/` | `0-WardrobeStudioRow.asi`: the Wardrobe Studio row in the pause menu when you use VISE |
| `cnfstart/` | `0-WardrobeStudioCnf.asi`: starts our file helper on CNF 2 |
| `worldoutfits/` | `WorldOutfits.asi`: the outfits you find in the world (both Immersive versions) |
| `wssign/` | `setup/tools/studio/wssign.exe`: puts our small archives into the copy of a game archive the setup makes |
| `shared/` | The ViceHook plugin SDK and the header of UiKit |

## Files in the zip you cannot read as text

| File | Where it comes from |
|---|---|
| `setup/python/` | The official Python 3.12.10 embeddable package (64-bit) from python.org, unchanged. SHA-256 of their zip: `4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3` |
| `setup/tools/vicerpf/vicerpf.exe` | [vicerpf](https://github.com/0x000NULL/vicerpf) by Ethan Aldrich (MIT), commit `144a3d80cf8a8468e50ae70cc5b759322af81def`, with `setup/tools/vicerpf/wardrobe-studio.patch` |
| `setup/tools/studio/wssign.exe` | Built from `wssign/`: vicerpf's core library (MIT, Ethan Aldrich) with our changes, and our own `src/main.rs`. It checks that every other entry of the archive stays the same. The `wssign.exe` of the other tools are an older build of the same program |
| `mods/WardrobeStudio.asi`, `mods/UiKit.dll`, `mods/WardrobeStudioArchives.dll`, `mods/WorldOutfits.asi` | Built from this source |
| `setup/recipe/pause/0-WardrobeStudioRow.asi` | Built from `viserow/` |
| `setup/recipe/cnf/0-WardrobeStudioCnf.asi` | Built from `cnfstart/` |
| `setup/tools/leonidacars/vehpack.exe`, `setup/tools/leonidacars/signtrial.exe` | Our own programs, in Rust on vicerpf's core library (MIT, Ethan Aldrich). They pack our vehicle files into small archives of their own. Their source is not here yet |
| `setup/tools/vicerpf/rpfsort.exe` | Our own program. After a merge with another mod it puts the list of files in an archive back in order. Its source is not here yet |
| `setup/recipe/pack/data/ttdb/ui/ttdb_ui.ttpf` | Our own pictures: the pink WS tile, the hairstyle tiles and the nail tiles |
| `setup/recipe/pack/data/ttdb/peds/ttdb_peds.ttpf` | Our own pictures: the contact lenses and the nail designs. What some nail designs were traced from is in [setup/THIRD-PARTY.md](setup/THIRD-PARTY.md) |

## What is left out
- **`setup/recipe/`**: the lists with our piece names, sorting, sections and outfits. They are in the zip, because the
  setup needs them, but not here. Without them the setup in this repository does not run.
- **The table of tattoos that cover each other** (`plugin/src/tattoooverlap.inc`). An empty one is here in its place, so a plugin you build
  yourself does not take old tattoos off.
- **Four more lists of pieces**, for the same reason: `plugin/src/salonslots.inc` (which brows, lashes and body hair move to their own
  slot), `plugin/src/wearkinds.inc` (which kind of clothes each group is, for the setting `wear_anything`), `plugin/src/eyerows.inc` (the numbers of the contact lenses) and `plugin/src/salonlooks.inc` (our own hairstyles, makeup and tattoos). Empty ones are here in their place.
- **The bytes of the clothes page on the weapon wheel** (`plugin/src/sectionbytes.inc`), because some are the game's own script. The ones here are zeros, so a plugin you build
  yourself does not have that page.
- **The installer's pictures and fonts, and Python's NumPy and Pillow** (`setup/tools/leonidastore/pkg`). They are in the zip.
- The data files of the setup's tools for the store, the vehicles, the hats and boots, the watches, the holsters, the bags, the store sign and the studio room (`.json`, `.tsv`), and the programs in `setup/tools`. They are in the zip.
- Most comments in `plugin/src`.
- Game files. There are none here or in the zip.

## Check the download
- The release page shows the SHA-256 of the zip. In PowerShell: `Get-FileHash leonida-outfitters-2.4.2.zip`
- `SHA256SUMS.txt` in the zip lists every file. The installer scripts there are the same files as here.

## Build it yourself
You need Visual Studio 2022 Build Tools (C++) and CMake 3.24 or newer.

```
shared\sdk\lib\make_libs.bat
cmake -S plugin -B plugin\build -G "Visual Studio 17 2022" -A x64 -DRELEASE_BUILD=ON
cmake --build plugin\build --config Release
```

`uikit`, `wsarchives`, `viserow`, `cnfstart` and `worldoutfits` build the same way, without the first line and without `-DRELEASE_BUILD=ON`.

For `vicerpf.exe` you need Git and Rust 1.100.1 (`x86_64-pc-windows-msvc`):

```
git clone https://github.com/0x000NULL/vicerpf
cd vicerpf
git checkout 144a3d80cf8a8468e50ae70cc5b759322af81def
git apply <this repository>\setup\tools\vicerpf\wardrobe-studio.patch
cargo build --release --locked
```

The program is then `target\release\vicerpf.exe`. Ours was also built with Rust's `--remap-path-prefix`, which keeps the names of our
folders out of the file.

For `wssign.exe`: `cargo build --release --locked` in the folder `wssign`.

A file you build yourself will not have the same SHA-256 as the one in the zip: the result also depends on the folder
it is built in.
