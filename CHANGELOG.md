# Changelog

All notable changes to Wardrobe Studio. Versions follow [Semantic Versioning](https://semver.org/). Each version's zip is on the
Releases page.

How versions after 1.0.0 work: 1.0.0 has every reviewed piece. Pieces that do not sit right yet are in the
**Experimental** section. Each later version moves a batch of fixed pieces to their proper place and names
them here, under "Fixed" ("these pieces can now be worn properly"), with each piece's new menu path.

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

[1.0.1]: https://github.com/SirReborn/wardrobe-studio/releases/tag/v1.0.1
[1.0.0]: https://github.com/SirReborn/wardrobe-studio/releases/tag/v1.0.0
