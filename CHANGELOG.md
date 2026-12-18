# Changelog

All notable changes to Wardrobe Studio. Versions follow [Semantic Versioning](https://semver.org/). Each version's zip is on the
Releases page.

How versions after 1.0.0 work: 1.0.0 has every reviewed piece. Pieces that do not sit right yet are in the
**Experimental** section. Each later version moves a batch of fixed pieces to their proper place and names
them here, under "Fixed" ("these pieces can now be worn properly"), with each piece's new menu path.

## [1.0.8-beta.3] - 2026-12-18

Installer test build. Same pack as 1.0.7 (round 9); the plugin (still 1.0.6) is rebuilt with one startup fix.

### Fixed
- With VISE loading WardrobeStudio.asi from its `plugins` folder (1.0.8-beta.1 and beta.2), VISE did so before `mods\UiKit.dll`
  was loaded, so the plugin wrote `UiKit.dll (UiKit 1.1.0 or newer) is not in the mods folder: WardrobeStudio does not start`
  and did nothing. The plugin now also looks for UiKit.dll beside its own module and in the mods folders next to VISE's
  plugins folder.

## [1.0.8-beta.2] - 2026-12-18

Installer test build. Same mod files as 1.0.7.

### Fixed
- With both VISE and a real `ViceHook.dll` in `mods` installed, the installer now keeps the plugin files in `mods` for
  ViceHook, as in 1.0.7, and VISE adds the Wardrobe row. (beta.1 put them in VISE's plugins folder in this case as well,
  where VISE 0.8.0 does not load them while the real ViceHook is loaded.)
- VISE-only installs (no real `ViceHook.dll` in `mods`) still get the plugin files once in VISE's `plugins` folder.

## [1.0.8-beta.1] - 2026-12-18

Installer test build. Same mod files as 1.0.7.

### Fixed
- With VISE beside `vodka.exe`, the plugin files were installed into `mods`, where VISE does not look for them: Pause >
  Wardrobe showed the row but did nothing. They now go once into VISE's `plugins` folder; the old copies in `mods` are
  removed by the same install.
- If a real `ViceHook.dll` is also in `mods`, the installer now says that the two mod loaders compete, that Wardrobe
  Studio is installed for VISE, and to remove ViceHook so that VISE is the only loader. It does not touch ViceHook's files.
- On a fresh VISE install (no `plugins` folder yet), the first run of the installer now already uses VISE's own row
  instead of the pause-menu layout file.

## [1.0.7-beta.1] - 2026-12-17

### Fixed
- With VISE 0.7.1 or newer, Install.bat put in the old Wardrobe row, so Pause > Wardrobe opened ExtendedShops (or another
  VISE mod's menu) instead of the wardrobe. It now knows every VISE from 0.6.0 on, including later versions. Run Install.bat
  of this version again; nothing else changes.

## [1.0.6] - 2026-12-17

Fixes for the empty wardrobe and for pause rows of other mods. It has everything from the three 1.0.6 test versions. The clothes
are the same as in 1.0.5.

### Fixed
- The wardrobe could open empty, with only Exit. The game has a shop list of its own, and when that one finished loading after
  ours, it took the place of ours. Wardrobe Studio now keeps its own. Cause found by DeSynkro and Archie; fix by Archie
  ([#2](https://github.com/SirReborn/wardrobe-studio/pull/2)).
- With Homestead installed, its **Homestead** row was missing from the pause menu. The installer now finds Homestead and
  puts the Wardrobe row under Pause menu > Game, below Exit, so both rows show. Installed Homestead after Wardrobe Studio?
  Run Install.bat again. Found and fixed by Syarx ([#1](https://github.com/SirReborn/wardrobe-studio/pull/1)).
- With `native_shop_teleport=0` the screen stayed black after you closed the wardrobe. Found by DeSynkro.
- From the test versions: "The wardrobe didn't open. Try again." beside mods that use the same parts of the game; rows of other mods
  missing with VISE and ViceHook together; the installer stopping with "expected one f2ff6f6f5c5564c9.rpf".

### Changed
- From the test versions: without ViceHook, VISE must be 0.6.2 or newer.

## [1.0.6-beta.3] - 2026-12-17

A test version: 1.0.6-beta.2 with one fix in the installer. The mod itself is the same as in 1.0.6-beta.2.

### Fixed
- The installer no longer stops with "expected one f2ff6f6f5c5564c9.rpf" on a PC where vicerpf has a name list of its own.

## [1.0.6-beta.2] - 2026-12-16

A test version: 1.0.6-beta.1 with one more fix. The clothes are the same as in 1.0.5.

### Changed
- VISE must now be 0.6.2 or newer when you use it without ViceHook, because menus are not always drawn in 0.6.0. If yours is
  older, the installer names your version and asks you to update VISE.

### Fixed
- With both VISE and ViceHook installed, the row of another mod such as ExtendedShops could be missing from the pause menu, and
  Wardrobe could open that mod instead. Both rows now show and work. Run Install.bat again to get the fix.

## [1.0.6-beta.1] - 2026-12-16

A test version with one fix. The clothes are the same as in 1.0.5.

### Fixed
- "The wardrobe didn't open. Try again." could come up every time when another mod uses the same parts of the game. Wardrobe
  Studio now works beside that mod.

### Changed
- The log now shows the version of Wardrobe Studio, and the file name of a mod that uses the same parts of the game.

### Known issues
- We could not cause this fault on our own PC. If the wardrobe still does not open, please send us your log.

## [1.0.5] - 2026-12-16

Fixes for the Wardrobe row and for opening the wardrobe. It has everything from the two test versions below. The clothes are
the same as in 1.0.4.

### Fixed
- "The wardrobe didn't open. Try again." could come up every time until the game was restarted. This came with 1.0.5-beta.2.
- The crash when opening the wardrobe from the pause menu while another script mod, such as a trainer, was running.
- With VISE, the Wardrobe row in the pause menu was missing when another mod stopped VISE from adding pause-menu rows.
- Wardrobe Studio could run twice at the same time when both the launcher and ViceHook loaded it.

## [1.0.5-beta.2] - 2026-12-16

A test version with two more fixes. It also has the fix of 1.0.5-beta.1. The clothes are the same as in 1.0.4.

### Fixed
- A crash that could happen when opening the wardrobe from the pause menu while another script mod, such as a trainer, was running.
- Wardrobe Studio could run twice at the same time when both the launcher and ViceHook loaded it, for example with LARP More
  Better. A second copy now waits and does nothing.

### Known issues
- The check for a second copy is tested outside the game only, and it works only when both copies are this version or newer.

## [1.0.5-beta.1] - 2026-12-16

A test version with one fix. The clothes are the same as in 1.0.4.

### Fixed
- With VISE, the Wardrobe row in the pause menu was missing when another mod stopped VISE from adding pause-menu rows. Wardrobe
  Studio now adds the row itself in that case.

### Known issues
- We tested the new row outside the game only. If it does not show, or the game crashes in the pause menu, please tell us.

## [1.0.4] - 2026-12-16

The clothes are the same as in 1.0.3.

### Added
- The installer works with other programs than VODKA, LarpCity and LMB. Choose the `.exe` that runs the game, whatever its name
  is; the installer finds the `mods` folder and the mod loader from there. If we have not tested the program, it says so
  and asks first. If something is missing, it names the folders it looked in.
- At the end the installer names the program it installed for.

### Fixed
- With VISE, Pause menu > Wardrobe has its own row beside the rows of other VISE mods, such as ExtendedShops and GyroVI, and
  each row opens its own menu. Run `Install.bat` again after you add or remove VISE.
- With ExtendedShops installed, patches, belts and holsters worn together can be taken off again.
- The installer finds a copy of VISE's own `ViceHook.dll` in the `mods` folder and takes it out of use. With that copy there,
  the Wardrobe row in the pause menu only resumed the game.
- The installer checks the version of VISE. If it is older than 0.6.0, it names your version and asks you to update VISE.
- The installer recognizes the Ryzen 9000 versions of VODKA and LMB, also when it checks that the game is closed.

### Known issues
- With LarpCity, or with ViceHook in the `mods` folder, the Wardrobe row in the pause menu can still open ExtendedShops or
  GyroVI instead.

## [1.0.3] - 2026-12-16

### Fixed
- The installer works with LMB, where `larp.exe` and the `mods` folder are both inside `bin`. With VISE in `bin\vise`, the
  plugin goes into `bin\vise\plugins`.

### Known issues
- With ExtendedShops installed, the Wardrobe row in the pause menu can open ExtendedShops instead, and the ExtendedShops
  row is missing.

## [1.0.2] - 2026-12-16

### Fixed
- Tops that showed nothing at all, or hid parts of the chest, stomach or forearms, now use a version that fits the
  player. About 880 pieces for Jason and Lucia, most of them in Tops > Polo Shirts, Tops > Shirts > Casual,
  Tops > Shirts > Hawaiian, Tops > Hoodies, Tops > Tank Tops and Tops > T-Shirts.
- Outfits that were missing pieces are complete again, among them Police Officer (VC 1) and (VC 2) for both
  characters, SWAT Officer (2), Prison Guard, Dirtycop 01 (2), Dirtycop 02 (1), Bar Aviator2 and Rosebud (1).
- Nate Bozer (2): the vest no longer clips through the jacket.
- Sweat Juicy (3) has shorts.
- The installer accepts VISE 0.6.0 or newer as the mod loader. ViceHook is no longer needed next to it.
- Car sales and other payouts pay the game's normal amount again. They could pay thousands of times too much.
- Saved outfits should no longer be emptied when they hold a piece you do not own. We had no save with this problem to
  test on: if it still happens to you, please open an issue.
- Every piece that comes with an outfit you choose in the wardrobe page is added to your wardrobe, so the outfit can be
  saved.
- Holsters, duty belts, patches and badges worn together can each be taken off, without putting them on again first.
- Bulletproof vests stay on when you come home, when you get wasted and when you load a save while playing. A vest with no armor left is
  filled again when you respawn or put it on.
- Outfits with a bulletproof vest that you already own can be worn again from the wardrobe. Choosing one did nothing.
- With the TrueKeys mod, the left and right arrow keys move through the wardrobe page again, and holding Control closes
  the whole page.
- The mermaid tail and the mannequin body parts show again. The player's own body still shows through them.

### Added
- Worn pieces can be taken off on the Wardrobe Studio page and in the home wardrobe, tops and footwear too.
- 81 baseball caps can be worn backwards (28 for Jason, 53 for Lucia). Choose it under Wear Style in the home wardrobe.

### Changed
- Seven rolled sleeve shirts are now in Tops > Shirts > Tactical.
- Three sleeveless denim-style shirts are now in Tops > Shirts > Costume.
- Seven low-detail camp shirts are now in Accessories > Experimental.
- Outfits made of a single piece or only shoes (Easter Eggs Outfit 1-11, Boat Shoes, Flip Flops, Uniforms Outfit 2-4) are
  now in Outfits > Experimental. The three uniforms are named Outfit (12), (13) and (14) there.
- The outfit "Costume Suit" is now named "Merman".

### Removed
- One of two identical Velvet Robes.

### Known issues
Not fixed in this version. They are next on the list.
- Nails from Wardrobe Studio do not show if you have had your nails done at a salon.
- A bulletproof vest can be gone after you close and restart the game, and vests are not saved with an outfit. Armor put
  on in the weapon wheel can be a different vest from the one you wore.
- Some helmets come off by themselves, because the game treats them as motorcycle helmets.
- The camera can sit too close behind the player when the Wardrobe Studio page opens. Leave the page and open it again.
- Taking footwear off puts on a plain pair of shoes instead of showing bare feet.
- With the TrueKeys mod, A and D do not turn the player in the home wardrobe.
- Two players reported crashes. The cause is not known yet: if it happens to you, please open an issue and attach
  `ViceHook.log` from the mods folder, or `vise.log` from the folder with `vodka.exe`.
- Saved outfits that an earlier version emptied cannot be brought back. A save from before that still has them.
- If the clothing pack is installed but the plugin does not run, payouts are far too high. Keep ViceHook or VISE
  installed, and remove Wardrobe Studio with its uninstaller, not by deleting files.

## [1.0.1] - 2026-12-15

### Fixed
- Install.bat stopped with an error at the last stage when the game and the mods folder are on different drives.

## [1.0.0] - 2026-12-15

First public release.

### Added
- A **Wardrobe** row in the pause menu that opens the game's own shop page with the whole catalogue for Jason and
  Lucia, all free; what you take shows in your home wardrobe.
- New pieces and new sections in the game's own menus (for example One Pieces > Costume, Accessories > Gloves >
  Costume).
- Every reviewed piece. Pieces that do not sit right yet are in **Experimental**, wearable now.
- More than 2,300 complete outfits on the same page.
- **Install.bat** and **Uninstall.bat**: the wardrobe files are built on your PC from your own copy of the game. Every
  stage asks first, and replaced files are backed up. There are no game files in the zip.
- Works with VODKA and LarpCity. One zip fits both.
- Saves that hold their money as hundreds of separate cash items (some premade saves do) no longer run the game out of
  script memory on the wardrobe page. On such a save, a piece with a real price shows as not affordable while the page
  is open. Pieces on our page are free.

### Known issues
- Pieces made for other characters can clip or float on Jason or Lucia.
- The first open after starting the game failed once in testing; opening again works.
- Loading a save without Wardrobe Studio removes the added pieces from the inventory.
- No shop in the world yet.

[1.0.3]: https://github.com/SirReborn/wardrobe-studio/releases/tag/v1.0.3
[1.0.2]: https://github.com/SirReborn/wardrobe-studio/releases/tag/v1.0.2
[1.0.1]: https://github.com/SirReborn/wardrobe-studio/releases/tag/v1.0.1
[1.0.0]: https://github.com/SirReborn/wardrobe-studio/releases/tag/v1.0.0
