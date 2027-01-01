# Changelog

All notable changes to Leonida Outfitters, called Wardrobe Studio before 2.0. Versions follow [Semantic Versioning](https://semver.org/). Each version's zip is on the
Releases page.

How versions after 1.0.0 work: 1.0.0 has every reviewed piece. Pieces that do not sit right yet are in the
**Experimental** section. Each later version moves a batch of fixed pieces to their proper place and names
them here, under "Fixed" ("these pieces can now be worn properly"), with each piece's new menu path.

## [Unreleased]

## [2.4.2] - 2027-01-01

### Added
- Added support for CNF 2 (`cnf.exe`). It needs VISE 1.2.6 or newer, installed beside `cnf.exe`.
- Added "Hidden outfits" to the add-ons in the installer (both Immersive versions). Turn it off if you do not want to find outfits around the map.

### Fixed
- Fixed hairstyles, tattoos and other salon looks missing from the Salon and Tattoo Parlor pages with some saves.
- Fixed the game's Signature hairstyles and facial hair missing from our Salon page.
- Fixed the Signature tabs staying closed in every salon with some saves.
- Fixed the two watches in the vault of the Decor District store having no prompt, so nobody could buy them there.
- Fixed the cashier and the manager missing from the Decor District store.
- Fixed the hole at the top of the back when Jason wears the Crew T-Shirt with Body Armor Black, in Wear Styles 1 and 2.
- Fixed the back straps of the Tactical Chest Rig sinking into Lucia's back.
- Fixed the back straps of the Shoulder Holster sinking into Lucia's back when she wears it over a sports bra.
- Fixed the wardrobe at home opening slowly with many pieces.
- Fixed taking off one piece also taking off or bringing back another, such as a shrug and a bra. A see-through top now stays see-through when you take off the bra under it.
- Fixed Lucia's own hair showing through wigs.
- Renamed Lucia's outfit "Workout (4)" to "Workout & Hoops". It looked like a copy of "Workout (2)", but it also has hoop earrings.
- Fixed the installer stopping at the wardrobe menus when its folder has [ or ] in the name.
- Fixed the installer stopping with a "NoneType" error when a folder on the PC is named like a launcher's program, such as `darner.exe`.
- Fixed the installer stopping at the wardrobe menus when another mod has changed the game's menu text, such as a translation.
- The installer now warns you when you use VISE 1.2.6, because some players' games freeze or crash with it. Use VISE 1.2.5, unless you play on CNF.
- The installer now checks that all its own files are there before it starts building. If one is missing, it names the file and says what to do.
- Fixed the store in Decor District being left out when Windows refuses for a moment to start a part of the installer ("Access is denied" in Install.log).

## [2.4.1] - 2026-12-31

### Fixed
- Unlocks that a save lost with version 2.2.0 to 2.3.3 come back by themselves, such as registering cars with trackers. Load your save with the mod on, wait about 20 seconds and save the game once. Only one-time rewards that the save says you earned are given back. The snap gun, key cloner, cut-off tool and dye pack jammer are not covered.
- Updating no longer stops with "657 of the 657 model files could not be made" when another mod had changed files of an earlier version of ours.
- Fixed our clothing list not being protected when another mod changes the same part of the game.
- The installer window shows the right version number. In 2.4.0 it still said "2.4.0 beta 5".

## [2.4.0] - 2026-12-31

### The store in Decor District (both Immersive versions)
- Added our own store building in Decor District, with an inside made for it: a sales hall, a garage section, a western section, a fire station section and a vault.
- Added racks and tables to buy from, sorted by kind of clothes, and a rack for the belt buckles.
- Added outfits to buy from the mannequins. The outfit the mannequin wears comes first in the list.
- Added a Changing Room that opens your own wardrobe in the store.
- Added a vault with two watches to buy from their display boxes: Crowex Octane 'Gator' ($45,000) and B&G Ark Royal Quantum 'Apex' ($95,000).
- Added a cashier, a manager and customers in the store. The police come in when you are wanted.
- Added the store's place on the map.
- Added a rack for our cowboy hats and one for our cowboy boots.
- Added two vehicles of our own, always at the store: the Leonida Outfitters Paragon in the bay out front and the Leonida Outfitters Sanchez on the lift inside.
- Added both vehicles as unique vehicles, with their own names.
- Added a garage door that opens by itself when you walk up to it.

### Added
- Added 4,073 of the game's own clothes to the clothes page in the pause menu, 1,923 for Jason and 2,150 for Lucia. In Wardrobe Studio they are free and the rewards are open. In Immersive with the pause menu they cost the game's own prices, and rewards stay locked until you earn them.
- Added a Saved Outfits tab to the clothes page in the pause menu: wear, save and delete your outfits there.
- Added 86 cowboy hats, 42 for Jason and 44 for Lucia, in straw and felt, each with four Wear Styles.
- Added 23 pairs of cowboy boots, 14 for Jason and 9 for Lucia, from plain ranch to python and flamingo.
- Added eight belt buckles, each one for both Jason and Lucia. You find them in Accessories > Belts & Gear > Chains & Buckles.
- Added a second, short Wear Style to 22 of the 23 cowboy boots, for long pants.
- Added brand marks on the new cowboy hats, boots and belt buckles: Stepson, Sham, Al Paca and Bunioni.
- Added flat hair under the new cowboy hats, so it does not come through. Take the hat off and the haircut is full again.
- Added 52 new nail designs for Lucia, for example Kissing Swans, Black Panther and Moss Velvet Gold. 26 of them come in a second length.
- Added a Medium Almond version of 23 nail designs that came in other lengths only.
- Added raised gold, pearls, metal and glitter that catch the light to many nail designs.
- Added the new nails to the salons, $45 to $90 by length (Immersive).
- Added 228 watches for the other character: 154 of Jason's for Lucia and 74 of Lucia's for Jason. Both can wear every watch of the mod now.
- Added two gold and green watches for Jason and Lucia: Crowex Octane 'Gator' and B&G Ark Royal Quantum 'Apex'.
- Added guns in the shoulder holster: put a pistol or revolver away and it sits in the holster you wear.
- Added tabs to the long lists of the clothes page, sorted by type (watches, heels, jeans, caps, glasses, outfits and more).
- Added a message in the game when a newer version of the mod is out. To turn it off, set check to 0 under [Updates] in WardrobeStudio.ini.
- Added the Wear Style button on the items wheel for bulletproof vests that have more than one style.
- Added a window for the installer: go through the pages, see a photo of what you pick, press Install.
- Added a button to our Fluxer server on the last page of the installer, for support and to show your outfits.
- Added add-ons to pick in the installer. Run Install.bat again to change them, without a new install.
- Added two add-ons for the Immersive versions: our own store, and our own vehicles in it. Both on at first.
- Added an add-on: a Clothes page on the weapon wheel, to take clothes off, put them back on and change their Wear Style. On at first.
- Added an add-on for each kind of piece we made ourselves: cowboy hats, cowboy boots, belt buckles, nail designs and luxury watches. Uncheck one and you will not see those pieces anywhere.
- Added an experimental add-on: Wear anything together, for example a dress over jeans. Off at first.
- Added a choice of where you try on clothes: the Studio or the Garage.
- Added a test run and a check of your PC to the installer. They change nothing in your game.
- Added Suspect 3 to the programs the installer knows, with both of its engines. It has not been tried on the real launcher yet, so please tell us how it goes.
- Added more help in the installer for choosing the program you play with: it asks for it by name, tells you which file to choose, and explains a wrong choice.
- Added a warning in the installer when your program lies in another game folder than the one you chose.
- Added a button to our Fluxer server on the installer's progress page.

### Changed
- Changed the prompts in our store: every display around you shows its circle from 6 m away. To change the distance, set store_circles under [Shop] in WardrobeStudio.ini.
- Changed what Jason and Lucia say near an outfit lying in the world: new lines that hint there may be something to find.
- Changed the 59 nail designs from 2.3.0: all are redrawn, with softer colors and finer details. Names and prices are the same, and nails you own stay yours.
- Changed the tiles of 162 tattoos: small or split drawings now fill the tile. The tattoos on the skin are the same.
- Changed the order in Salon > Nails > length > Unique: our designs come first, sorted by theme.
- Changed the name in the pause menu and on the page from Wardrobe Studio to Leonida Outfitters.
- Changed the name of the green Crowex Submerge to 'Brute'.
- Changed the price of the seven eagle belt buckles to $90 in every store (Immersive). Outfits with one of them cost a little more.
- Changed the camera for Jason's belt buckles: it looks at the waist now.
- Changed the installer's progress page: it tells you what is being made instead of guessing the time left.
- Renamed the tattoo Single Feather Wing (Back) to Feather Wing Pair, because it puts a wing on both sides.

### Fixed
- Fixed saves losing some of the game's own unlocks, such as collectable cards, clothes and weapons. The mod's clothes took up places in the save (since 2.2.0). What a save has lost already does not come back by itself.
- Fixed the installer not finding VISE on the Native engine of Suspect.
- Fixed the installer calling VISE 1.0.1 to 1.2.5 untested. VISE 1.2.5 is tested now.
- Fixed the installer not accepting ViceHook 0.37.0 and newer: it said there is no mod loader (#68).
- Fixed the install stopping when one of our own add-ons, such as hats or boots, is switched off (#72).
- The mod's outfits should no longer be missing from the store mannequins and the wardrobe in some saves (#69).
- Fixed the installer saying nothing when an older copy of the mod is in another mods folder of the same program, for example `mods` and `bin\mods`, or the one of its native version. It now stops and names the files.
- Fixed the installer not finding VISE in the `native` folder of Darner, where Darner tells you to put it.
- Fixed the map, the pause menu, getting into a car and the clothes racks breaking on Darner while our two store vehicles were installed. Four small pictures of the vehicles were stored wrong, and that stopped all texture loading.
- Fixed the installer putting part of the mod into another copy of the game when Darner lies in its own game folder.
- Fixed the update from beta 2 on Darner: the installer updates the copy in `native\mods` where it is.
- Fixed the window for choosing a file or folder sometimes opening behind the installer.
- Fixed the installer calling the mod Wardrobe Studio in some texts. It says Leonida Outfitters now.
- Fixed the installer showing a raw error when one of its own files is missing. It now names the file and says what to do.
- Fixed Lucia's Ponytail Cuff (Accessories > Experimental): it now shows when you put it on.
- Fixed the Girardi ES9 / ES18 and Schlamm DRX sticking out of the leg and belt holsters. The Fairview Kalinga sits straighter and lower.
- Fixed open shirts and jackets flapping through a worn shoulder holster.
- Fixed four revolvers sticking out of the holsters: Duke Mustang, Hawk & Little .38, Scorpio Akulus and Wortham WCR1.
- Fixed the tucked Wear Style of polos, shirts and other tops: it did nothing while you wore underwear under your pants. The game may take the underwear off when the tucked top goes on.
- Fixed 20 helmets that showed their logos and stripes only on the tile (Accessories > Helmets), among them the Kryo, AudaCity and Jackal Racing motocross helmets.
- Fixed Lucia's Tactical Chest Rig and the straps of her bags clipping through a bigger chest from a body shape mod.
- Fixed the Fishnet Tights (Base Layers) swapping Lucia's underwear for the black one.
- Fixed the light on the undersides of the backpacks, duffles, totes and the crossbody bag (Accessories > Bags).
- Fixed the items wheel putting on the first vest you own instead of the last one you wore. The vest keeps its Wear Style.
- Fixed a vest you took off in the wardrobe still showing as worn.
- Fixed "Not all clothes are owned" when you save an outfit: clothes you wear when you open a wardrobe count as yours.
- Fixed night vision goggles and hard hats that were gone from the weapon wheel once you took them off there.
- Fixed a case in which the wardrobe page stopped reacting: no Exit, no turning, no Take Off All.
- Fixed Q (cover, previous tab) and the left arrow not working with Kerosene after you opened the wardrobe menu.
- Fixed the install stopping for players who have another mod whose data.rpf was packed with its files out of order.
- Fixed stealing clothes in stores (both Immersive versions): the button did nothing in stores with our clothes.
- Fixed your character talking over a conversation near an outfit in the world: the line stops, and none starts right after people talked (both Immersive versions).
- Fixed the installer stopping at shopwrite.py when another mod had saved the store catalog a little shorter.
- Changed the installer's message when the store in Decor District is left out: it says which folder to move and by how much its path is too long.
- Added a last step in the installer for Coroq: which two files to switch on in its mod manager.
- Fixed car sales and other payouts paying far too much when the clothes are installed but the plugin does not run. The fix now comes with the clothes themselves.

## [2.3.3] - 2026-12-26

### Added
- **You can own several bulletproof vests.** Every vest you buy stays in your wardrobe. Before, buying a new one took the old one away.
- Putting a vest on fills your armor, at a gun store and in the wardrobe.
- Bulletproof vests can be taken off in the wardrobe, like any other piece. You keep them.
- **PC Native Controls:** the character on the wardrobe page turns with the walking keys you set in that mod.
- The installer knows VODKA Continued and the NVIDIA edition of VIctory Bogdy. For the NVIDIA edition it tells you which two files to switch on in the launcher. Neither has been tried on the real launcher yet, so please tell us how it goes.

### Changed
- Immersive: salons that sell makeup for Jason now say "Hair & Makeup" for him too.

### Fixed
- Immersive: an outfit with a skirt or dress can be saved again. It stopped with a message that some of the clothes don't belong to you.
- Lucia: the thong or bikini bottoms you chose stay on under skirts and dresses, instead of turning into the default black thong.
- Immersive: in the game's own salons, the camera goes to the chest, armpit, body or leg while you look at Jason's body hair.
- Lucia's lashes no longer show on Jason for a moment while you scroll through makeup Looks.
- Immersive: an outfit you found around Leonida is no longer offered again after you change your nails, toenails or grillz.
- Immersive: Lucia's outfit in the laundry basket at Jack of Hearts Bar (Crosstown) can be picked up completely.
- The wardrobe page could open but not react: no turning, no Exit, no Take Off All. This should be fixed. Please tell us if it still happens.
- Uninstall.bat no longer says everything was put back when its list of installed files is missing. It names the files that are left and says how to remove them.

### Known issues
- Lucia: the Fishnet Tights in Base Layers still swap your underwear for the black one.

## [2.3.1] - 2026-12-26

### Fixed
- **Crash when opening Clothes, Salon or Tattoo Parlor from the pause menu.** In 2.3.0 the game could close the moment the furnished studio opened (#44).

## [2.3.0] - 2026-12-26

### 💅 New nails
- **59 new nail designs,** 57 for Lucia and 2 for Jason: cat eye, chrome, glitter, French tips, butterflies, flowers, fruit, seashells and more. 14 of them come in a second length, and 9 have matching toenails.
- The new nails shine like the gel nails of the game, and the pearls on Pearl Cuticle, Pink Scallop Shells and Pink Satin Bows stand out from the nail.
- 144 plain color nails for Lucia have the glossy gel finish of the game's salon nails too. If you already wear one, choose another nail and then pick it again to get the shine.
- Immersive: added the new nails to the salons.
- **Salon > Nails for Lucia is a list of nail types now:** Short Round, Medium Almond, Medium Coffin, Long Coffin, Extra Long Coffin and Toenails. Each one starts with a Unique tab, followed by color tabs. Every nail has its own tile, so there is no more Style to go through. The real salons in Immersive keep their own tabs.
- 93 patterned nails show their pattern on the tile, and plain nails show their real color.
- 45 nails have better names. Patterned nails that were listed under a plain color are now named after their pattern, for example Zebra French & Crystals.
- Salon > Nails: the camera goes to the hands and the toenails much quicker. It starts with the right hand and stays on it between tabs and nail types.

### Added
- **A furnished studio for the pause menu pages:** Clothes, Salon and Tattoo Parlor open in a real room with white brick, a wood floor, clothes, plants and working mirrors, instead of the plain white room. The installer builds it from your own copy of the game. If it cannot, Install.log says why and you get the plain white room as before.
- **Contact lenses** in Salon > Contacts, for Jason and Lucia: 145 looks in tabs by color, plus Unique, and Sets, where the two eyes differ. The first tile puts your own eyes back.
- **Lipstick, eyeliner, eyeshadow and blush are separate now,** each with a tab of its own in Salon > Makeup: wear one of each, and take each off on its own.
- **Makeup for Jason** in Salon > Makeup: Looks, Face Paint, Lips, Eyeliner, Eyeshadow and Blush.
- Added 30 lipsticks, 20 eyeshadows, 8 blushes and 7 eyeliners for Lucia.
- Added freckles for Lucia and Jason in Salon > Makeup > Freckles: Light, Golden, Scattered, Auburn and Full. They can be worn with other makeup.
- Added a Brow Color section to the Salon for Jason and Lucia, with 288 colors.
- **Glasses on top of the head:** most glasses and sunglasses have a second Wear Style in the wardrobe at home, pushed up on the head. Put on a hat or helmet and they go down on the nose by themselves. Seven pairs of goggles can be worn up or down.
- Immersive: added our body armor to seven more places: Tequesta Guns & Ammo, Jackson Firearms, Black Eagle, Tactical Outlet Guns, Barrage Gun Supply, Rusty Willis Jr. Hunting Supplies and Rodgers Ranch & Shooting Range.
- Immersive: added more vests for Lucia. Every place that sells our body armor has at least six for her.
- Immersive: added the brow colors, and Lucia's new makeup and freckles to the salons.
- Immersive: added contact lenses to eleven salons for Jason and Lucia, from $45. Your own eyes are free.
- Immersive: added makeup and freckles for Jason to ten salons.

### Changed
- Makeup tiles show their real color, sorted from light to dark.
- Jason's brows and lashes moved to Salon > Makeup, where Lucia has them. Experimental is the last section.
- The Studded Corset moved to Accessories > Experimental. Immersive: our own store no longer sells it.
- Installer: when a step fails unexpectedly, it tries once more, checks its own files for damage and tells you what you can do.

### Fixed
- Body armor you already own can be put on at a gun store again, so you can change its color. The refill is only sold for the vest you are wearing.
- A bulletproof vest stays on when its armor runs out. It came off at the hit that used up the last armor.
- Immersive: clothes and armor you only try on in a store no longer count as owned.
- The wardrobe camera no longer stays on the whole figure when you open the wardrobe inside a home.
- Holding the left mouse button now also zooms in on gloves and other pieces that are shown with the whole figure.
- In both Immersive versions, a new tattoo from the game's tattoo studios takes off the old ones it covers, as on the Tattoo Parlor page.
- The right mouse button no longer leaves the wardrobe. Hold it to zoom out.
- Rings on Lucia's left hand are in the middle of the picture now. Her hand used to be at the top edge, or out of view.
- A saved outfit with a piece left off no longer gets a random shirt when you open Saved Outfits first.
- Neckties stay still under a closed jacket: 28 of Jason's, and Lucia's four under suits and blazers.
- Brows, lashes, makeup and body hair you had before can always be chosen again. Only the one you wear counts as owned, as in the game, so in the Immersive versions going back to an old one costs money again.
- Salon page in the pause menu, Body Hair (Jason): chest, body, armpit and leg hair can be bought. He is shown in underwear, with the camera on the right place.
- Immersive: Jason's body hair can be bought in the salons that sell it: Salon Pérez, Captain Starlings, Kurt's, L. S. Hair & Beauty, Barnacle Beauties and Pearl House.
- Brows and lashes you chose stay visible while you look through the full face makeup.
- Salon > Nails: H only switches between the two hands, or the two feet, and no longer gets stuck on the face.
- On a French (AZERTY) keyboard, A changes the tab in the wardrobe again. Q and D turn the character.
- Updating no longer stops with "clothing_sb_27_sg5532 is in two stores" when the new zip is extracted over the old folder.
- The installer can build on an item catalog that another mod changed, where that is safe. Where it is not, it says so in plain words.
- The installer finds Tequila and its native version, and VISE 1.0 in either. The wardrobe page and the outfits around Leonida no longer refuse the larger game file of native versions such as Tequila's. Not yet tried on a real Tequila.

### Known issues
- Bags are still an early version. Some clip, depending on what you wear under them.
- Take Off All is only on the wardrobe page in the pause menu, not in the wardrobe at home or in stores.

## [2.2.0] - 2026-12-25

### Added
- **166 new outfits,** in the wardrobe under Outfits. In both Immersive versions they are sold in the clothing stores: most branches of Ferruccio Tucci, Nola, Slinger, Alpha Sports and Endzone now have up to five for each character.
- **Take Off All** on the wardrobe page in the pause menu: hold the button to undress down to the underwear. Hair, tattoos, piercings and make-up stay. Off: `take_off_all=0` under `[Wardrobe]` in WardrobeStudio.ini.
- **Wear Styles on the wardrobe page in the pause menu:** up and down change the style of the piece you are looking at, and a worn piece can be worn again in another style.
- **Remove All Tattoos** in the Tattoo Parlor and in every tattoo studio: hold the button to take them all off at once. It is free in Wardrobe Studio. In both Immersive versions, and in the game's own studios, it costs the normal $250 for each. Piercings stay on.
- **Clothes that adjust to what is worn with them:** trousers make room for a leg holster, Jason's Tactical Work Pants fit under leg armor, dress shirts close under a tie, shirts tuck in under aprons and fit under overalls, gloves go under long sleeves, Duty Pants go into riding boots, and holster and bag straps lie on top of jackets. They go back to normal by themselves.
- Added legs tucked into the boots as a Wear Style on 19 of Jason's cargo pants.
- Added 17 tattoos to Tattoo Parlor > Experimental, for Jason and Lucia.
- Added a performance report, off by default: set `perf=1` under `[Log]` in WardrobeStudio.ini and send us `WardrobeStudio_perf.txt` if the game stutters. It holds no names, folders or save data.
- Immersive: added over 600 pieces to the six Alpha Sports stores: shoes, caps, tops, leggings, shorts and team kits.
- Immersive: added Sports Gear to every Alpha Sports, with helmets, goggles, gloves and towels.
- Immersive: added shoes, caps, tanks, shorts and hoodies in team colors to the four Endzone stores, and a rack for low tops and court sneakers. Each store has its own teams.
- Immersive: added three of the game's own team pieces that no store sold to Endzone.
- Immersive: added linen pants, skirts, shoes and earrings at Little Cuba, bags and backpacks at Telegraphe, and jewelry, shades, backpacks and socks at Lost Mines.
- Immersive: added a Bargain Bin with cheap finds to Little Cuba and Telegraphe.
- Immersive: added new racks, such as swimwear at Beach Please, boots at the Slinger stores and overalls at Hamlet Thrift. More racks are open to both Jason and Lucia.
- Immersive: added a Tattoo Studio Shirts rack to Dr Froogal, and biker caps to Dr Froogal and Hamlet Thrift.
- Immersive: added a Big Fit rack to our own store, for clothes made for a bigger body. Bag straps and mannequin parts are sold there now too.

### Changed
- **Immersive: every branch has its own stock.** Stores of the same chain now differ. Each has a smaller range picked for its area, and our own store on Ocean Beach carries the rest, about 11,500 things.
- **Immersive: every store was sorted again.** Tabs hold what they say, similar pieces and colors hang together, and the game's own pieces come first.
- **Immersive: each tattoo studio and salon has its own selection.** 576 tattoos moved to a studio that suits them, and hairstyles, nails, beards and make-up were spread over the salons again.
- Immersive: many prices changed, because the pieces hang in other stores now.
- **Better names:** about 11,000 pieces have a better name or color name.
- **Better tiles:** jewelry, watches, shoes and other pieces show their own colors, such as gold and silver side by side. 37 more uniform shirts show their shoulder patch, and the logo or print sits in the middle on 272 hats, T-shirts and other clothes.
- **Piercings and grillz:** every color is its own tile in the Tattoo Parlor, as in the game's own tabs, and about 200 pieces have a name that says the right color.
- Changing tabs in the wardrobe no longer makes the game stutter: the pieces in a section are counted once, not every time.
- Install.bat no longer refuses when `packs.rpf`, `story000.rpf` or `shared_minigame000.rpf` in your game folder is not the original. It names the file and asks if you want to install anyway. These files are only read, never changed.
- Both Immersive versions: another mod's changes to the places on the map no longer stop the install. Our store's icon is added to that mod's map, or left out when that is not possible.
- Immersive: Ferruccio Tucci and Nifty have one outfit stand for Jason and one for Lucia.

### Fixed
- PlayStation controllers: the window with Clothes, Salon and Tattoo Parlor now works with the controller in more setups, and your character stands still while it is open.
- On a ZQSD (AZERTY) keyboard, A changes the tab again in the wardrobe. The character turns with your own keys for moving left and right.
- A saved outfit without clothes, or with a piece left off on purpose, no longer comes back with clothes added.
- A jacket put on in the pause menu wardrobe stays on while you look at shirts, with the button to show or hide it. Every other layer you put on during the visit works the same way, so the right shirt shows under a blazer.
- Ties, bow ties, neck bows and neckerchiefs no longer take the shirt off while you try them on.
- A shirt no longer keeps the hole of a bib apron after the apron is taken off or swapped. A shirt already saved with the hole has to be put on once more.
- 370 pieces no longer turn into another garment next to certain tops, hoods or hats.
- Neck gaiters and bandanas can be pulled down again. They have only their own two Wear Styles, up and down. The extra ones from 2.1.0 got in the way.
- Jason's five wallet chains are back in Accessories > Belts & Gear, and in the four outfits that had lost one.
- Leg holsters, drop leg pouches, leg armor and knee pads are shown at the leg in the wardrobe, not at the feet.
- Bare feet, legs and other body parts could stop being put right on the character shown in the wardrobe until the game was restarted.
- Toenails, brows, lashes and body hair bought in a salon can be taken off again. Each salon that sells them has a free "Own" tile first in the list, and so does the mirror at home.
- New brows no longer share a slot with toenails, or new lashes with make-up. You can wear them together, and the ones you already own move over by themselves.
- Full face make-up no longer takes off the brows and lashes you chose.
- Lucia's see-through dresses no longer take her bra off.
- Tattoos, piercings and grillz with only one style no longer show their name twice.
- Hairstyles, tattoos and nails with more than one style show their name again, not only the name of the style.
- Nose studs and hoops no longer take out your earrings.
- Silver Nipple Rings are silver now. Jason has a silver and a black pair, Lucia a gold and a black pair.
- The cameras on Jason's right ribs and left foot in the Tattoo Parlor show the tattoo.
- Install.bat no longer stops when our own files were copied in by hand, or were changed later by another mod.
- The pink corner sits in the top right on every tile. On about 280 tiles it could be in another corner.
- Immersive: gloves can be seen in every store that sells them.
- Immersive: the red rhinestone dress is sold only at Ferruccio Tucci.

### Removed
- 27 pieces that never worked as single clothes, among them all the retro outfits. If you own one, you keep it, and it stays in your saved outfits.
- Four shirts that only work as part of a work outfit are off the wardrobe page. The seven outfits that use them stay.
- Six empty tattoos, and piercing styles that showed nothing or looked the same as another one.
- Immersive: about 100 pieces that were the same as another piece on sale are gone from the stores.
- Immersive: clothes you get from the story or from challenges are no longer sold, and neither are the pieces that make an outfit in the world special. You have to find those.
- Immersive: two stained teeth pieces are no longer sold as gold grillz in two tattoo studios.

### Known issues
- Lucia's Studded Corset still lets her skin show through.
- A few earrings have unfinished colors.
- Bags are still an early version. Some clip, depending on what you wear under them.
- Take Off All is only on the wardrobe page in the pause menu, not in the wardrobe at home or in stores.
- In both Immersive versions, a new tattoo from the game's tattoo studios does not replace an old one under it yet.

## [2.1.1] - 2026-12-24

### Fixed
- In both Immersive versions, clothes you wear indoors now become yours for free, so you can save the outfit. Before, saving could stop with a message that some of the clothes don't belong to you.
- Install.bat no longer stops with "UnicodeEncodeError" when a folder name has letters such as Cyrillic, Chinese or Polish ones.

## [2.1.0] - 2026-12-23

### Added
- **Bags you can wear (early version):** some still clip, and we keep improving them. Backpacks for Jason and Lucia, a leather sling bag and a tactical chest rig for Lucia, 28 colors in all. They have their own list, Accessories > Bags, and the fanny packs moved there too. In Immersive, Suburban, This / That, Iron Oak and Leonida Outfitters sell them.
- **The bags of the people in the street:** trail backpacks, canvas and gym duffles, totes and a leather crossbody bag, for Jason and Lucia. In Immersive, Suburban, This / That and Leonida Outfitters sell them.
- **A third version: Immersive + Pause Menu.** Everything from Immersive, plus the Wardrobe Studio pages in the pause menu, at store prices. For the pieces you just cannot find.
- **Tiles that show the piece:** over 24,000 pieces and outfits have a tile with their own color, pattern or print instead of the WS logo.
- **A pink corner on our tiles,** so you can tell our pieces from the game's own. Almost all our tiles have it. Thanks to Vari_Ares for the idea.
- **515 new pieces:** shirts, shoes, boots, jackets and more, 242 for Jason and 273 for Lucia.
- **Red Field Jackets for Jason** in three reds, in the pause menu under Tops > Jackets > Field.
- **Immersive: whole outfits for sale** in 16 clothing stores and at Leonida Outfitters, and 30 more outfits to find in the world.
- **Immersive: our own sign** on the Leonida Outfitters store on Ocean Beach, with our name on the windows and in gold behind the desk.
- **Works together with mods that change the same game files:** if another mod changes `data.rpf`, `common.rpf` or, for the Immersive versions, `script.rpf`, Install.bat finds it and asks if you want to merge. The other mod's changes stay, and ours are added. If both change the same part and it cannot be merged, you choose which one to use.
- **Zoom with the mouse:** hold the left mouse button in the pause menu wardrobe to look closer.
- **547 new outfits** in Wardrobe > Outfits: 280 for Jason, 267 for Lucia, with more police, work, sport and gang looks.
- **More Wear Styles:** 6,195 new shapes on 3,072 pieces, among them trousers shaped for a leg holster. Shapes with holes or missing parts come last.

### Changed
- **A changed `data.rpf` in your game folder** no longer stops the install with "NOT SUPPORTED". Your own file is not changed.
- When a game file is not the original, Install.bat now names it. Before, the name was only in Install.log.
- **Police has a tab for each department**, and Belts & Gear is in a better order.
- **Helmets stay on indoors**, the game's own motorcycle helmets too.
- **Aprons have their own section:** Accessories > Aprons, 21 for Jason and 16 for Lucia. They were under Tops > Jackets > Work.
- **Police sorted by department:** Outfits > Jobs > Police, each department together and with its full name: Vice City Officer, Kelly County Deputy, Highway Patrol Trooper.
- **The Uniforms list is gone:** its outfits, and the security guards, jail officers and coast guards that stood under Police, are now in the list they belong to.
- **Badges, patches and name tags** are named after what is on them, such as Vice City Police Badge. Four uniform shirts with the wrong name are corrected.
- **Clearer names in Belts & Gear:** the Magazine Pouches are now Loaded Battle Belt, and pieces called Duty Belt that are no belt say what they are.
- **Hairstyles in their own color:** 60 hairstyles that come with a special color now have it as "Original Color". The next style, "Your Color", keeps the hair color you have.
- **New hair tiles:** over 900 hairstyle tiles are drawn again from the hair itself. You see the face from the front, fringes, curls, braids and locs look like they do in the game, and dyed hair has its colors in the right place. Clips, ties and beads are not on the tiles.
- **Fewer, better style choices:** 477 hair and beard styles that looked the same as another one on their tile are gone from Style. Hair you already wear stays on.
- **Hair colors you can recognize:** hair and beard color tiles show their real color with hair strands in it like the game's own, two colors where the hair has two, and the numbered ones have real names, such as Royal Blue instead of Dyed 12.
- **Hair colors in the right place:** every hair and beard color stands in the tab of its main color, sorted by tone. The tabs Dyed, Dyed 2 and More Shades are now Dyed Warm, Dyed Cool and Streaks & Tips. Colors that were there twice, and two beard colors that did nothing, are gone.
- **Immersive: 22 signature hair colors.** The most unusual ones, such as Neon Teal and Fire Ombré, are sold in two salons each for $120.
- **Outfits in the world are picked up from the right side:** the button only shows where the animation fits.
- **Immersive:** five of Lucia's corsets are sold only at Leonida Outfitters now.
- **Watches have proper names, colors and prices:** over 300 of them, from cheap digital ones to luxury brands. In Immersive the expensive ones are sold at Nola and Ferruccio Tucci, and every branch has its own selection.
- Watches you can find in the world are no longer in the store or in outfits. You have to find them.

### Fixed
- **481 pieces had the wrong color name,** such as Khaki & Olive on a neon yellow shirt.
- Lucia's tights and stockings no longer take her underwear off.
- Lucia's Corset Tops no longer let her skin show through.
- The salon and tattoo pages ask a second time when they cannot open right after you switch between Jason and Lucia.
- Boots no longer take off Lucia's Laced Latex Pants.
- Two of Lucia's shrugs (boleros) in Tops > Shrug Tops go over a T-shirt, tank top or dress now. Before, they took the top off.
- Football helmets and basketball jerseys show one team logo on their tile.
- **VISE 0.9.8:** the Wardrobe Studio row stands in the pause menu again and opens the wardrobe. With 2.0.0, VISE 0.9.8 moves it into its new "VISE Plugins" list, where it may do nothing. Thanks to kunaiss, who also tracked this down and tested it in game.
- Rings on the left hand are now shown on the left hand.
- 14 of Lucia's headbands and tiaras that did not show.
- Lucia keeps her hair with the headbands in Accessories > Experimental, and the head wraps there and in Accessories > Headwear > Headbands now show.
- Pieces of ours that wrongly said "Free with Ultimate Edition".
- **No more freezing with a big wardrobe:** switching categories in the wardrobe and in stores stays quick, however many clothes you own. With 8,000 pieces a switch took over 6 seconds, now it takes a fraction of one. Off: `owned_index=0` under `[Store]` in WardrobeStudio.ini.
- **Clothes no longer vanish by themselves:** when a piece pushes your shorts, top or shoes off, the game may put something on in their place. What you take off yourself stays off.
- Four colors of Lucia's Corset Top no longer take her pants off.
- The camera now shows Lucia's leg holsters in Accessories > Belts & Gear.
- **Style on hair, beards, brows, lashes, body hair and piercings** no longer switches between two looks that are the same. If you own one of the doubles, you keep it.
- **Uninstall takes the mod out completely or stops before it breaks anything.** If a file is in use, the clothing files stay until the plugin is gone, and running Uninstall.bat again finishes the job.
- **An install that was stopped halfway** can be finished with Install.bat or undone with Uninstall.bat.
- **Two programs on one game folder:** if you play with two programs that use the same game, you can install for both. Uninstall.bat asks if you want to remove the mod from one or from both.
- **A plugin from another version is no longer left behind unnoticed.** Uninstall.bat shows it first and offers to rename it so that it does not load.
- **Files that another mod changed** are named before you say yes, with what to do about them.
- **A launcher moved your game program:** if a launcher update put it in a new folder, run Install.bat once. It moves over to the new folder, offers to copy your mod loader and your other mods, and Uninstall.bat cleans both folders.
- **Launchers with their own mod menu:** Install.bat now sees which loader the launcher uses and puts the plugin where it loads. Before, the Wardrobe Studio row could show in the pause menu and do nothing. Had this? Run Install.bat again.

### Removed
- One locked tile without a picture (Lucia, Tops > Base Layers).

## [2.0.0] - 2026-12-22

**Wardrobe Studio is now Leonida Outfitters.** One zip holds two versions, and Install.bat asks which one you want:
**Wardrobe Studio**, a free store in your pause menu, or **Immersive**, where you buy clothes in stores and find outfits in the world.

### The big ones
- **Immersive (early version).** A second way to play. More than 23,000 pieces hang in over 60 stores, stalls and gas stations around Leonida, for in-game money.
- **Our own store.** Leonida Outfitters on Ocean Beach is on the map, with the pieces no other store has.
- **500 places with an outfit to find.** Outfits wait in lockers, coat racks, bags, boxes and trash cans at places that suit them, and glow a little when you are close. **Take** puts one
  in your wardrobe, **Take and Wear** puts it on right away. One is inside our own store. All places are in `outfit-places.md`.
- **A Salon in your pause menu.** Over 2,100 looks: hair, hair colors, beards, brows, makeup, nails, piercings and grillz.
- **A Tattoo Parlor in your pause menu.** Over 1,500 tattoos for Jason and Lucia, well over a thousand of them new.
- **A bright white room.** The wardrobe no longer opens in a garage. Clothes, Salon and Tattoo Parlor all open in a room of their own.

### Immersive
- Prices fit the place: a thrift store asks thrift store prices.
- The game's salons and tattoo studios sell our hairstyles, colors, makeup, nails, tattoos, piercings and grillz.
- What you buy or find is in your safehouse wardrobe.
- These are only in Wardrobe Studio: Experimental pieces, bag straps, mannequin parts and clothes made for bigger bodies.
- Want to switch? Run Install.bat again and choose the other version.

### Wardrobe Studio
- The row in the pause menu is now called **Wardrobe Studio**, and asks where you want to go: **Clothes**, **Salon** or **Tattoo Parlor**.
- Nails, piercings and grillz are back, sorted and in the right place. Everything is still free.

**Salon**
- Many more hairstyles, beards, brows, makeup looks and nails, and many more colors for hair and beards.
- The camera moves in close on Lucia's hand when you look at nails. Press H to see the other hand.
- When you look at toenails, the camera moves to the foot and the shoes come off. They go back on afterwards.

**Tattoo Parlor**
- A new tattoo takes the place of an old one where the two really cover each other. Tattoos beside it stay.
- The preview shows which tattoos will go before you pick one. To keep them all, set `tattoo_replace=0` under `[Tattoos]` in `WardrobeStudio.ini`.
- Taking a tattoo off is free.
- The tattoos Jason has from the start are under **Mementos**, so you can take them off and put them back on.
- The camera looks properly at Jason's right ribs and the back of his head.

**All three pages**
- No phone calls or texts while a page is open.
- In the Salon and the Tattoo Parlor, hold the right mouse button to zoom out and the left one to zoom in.
- The white room is made ready shortly after your save has loaded.
- Too bright or too dark? Change `room_brightness` (0 to 20) under `[Shop]` in `WardrobeStudio.ini`. With `own_room=0` the wardrobe opens in the garage again.

### Fixed
- The screen could stay black for good when the wardrobe did not open. It now tries once more, and if that fails it brings you back.
- Mannequin heads can be worn again. They work like masks: choose one in the wardrobe, then put it on or take it off from the wheel.
- Hairstyles and makeup from VISE and Kerosene did not work with Wardrobe Studio installed. They should work again now. Tell us if they don't.
- Your saved outfits stay protected when the mod More Saved Outfits is installed as well, whichever of the two loads first. Use its version 1.0.1 or newer.
- The camera shows the neck, not the hand, for Lucia's Layered Choker Set (Black & Silver).
- Misspelled names of 28 pieces and outfits, for example "Brian'S Trucker Cap" and "Lc Baseball Cap".
- If the wardrobe opens in the garage, a car parked there is hidden while you are inside, and is back when you leave.
- On a game build it was not made for, Wardrobe Studio now says so and does nothing.

### Installer
- `Install.bat` and `Uninstall.bat` have a new look: choose with the arrow keys, and one progress bar shows the build. Esc stops at any question.
- An update keeps your settings and outfits. You do not have to remove 1.0 first.
- Ctrl+C no longer interrupts the installer while it puts files in place.
- It tells you when you choose PengVIn. That is a native Linux program and does not load mods made for Windows.
- `ViceHook.log` gets far fewer lines from Wardrobe Studio. For the full log, set `details=1` under `[Log]` in `WardrobeStudio.ini`.

### Known issues
- Outfits in the world are an early version. More places will come and some will move.
- In Immersive, a new tattoo from the game's tattoo studios does not replace an old one under it yet.
- Some tattoos seem to be missing a part, or sit in an odd place. In Wardrobe Studio they are under **Experimental**.
- While you scroll fast through tattoos, your own tattoos can show up in the wrong place. Scroll past and back, and they are right again.
- The camera is off for some rings, and shows one foot instead of both for toenails.
- Aprons are under Tops > Jackets > Work. They will get a place of their own.
- Lucia's hand trembles a little in the close-up of her nails. You only see it there.

## [1.0.9-beta.1] - 2026-12-21

A test version: 1.0.8 with an installer made for Linux as well, not yet tried on a real Linux PC. The mod is the same as in 1.0.8.

### Added
- The installer looks in the usual places on Linux: VODKA's own settings, and the folders of Steam, Lutris, Bottles, Heroic,
  PortProton and Wine.

### Fixed
- On Linux the installer did not let you choose any folder. You can now type or paste the path, also a Linux path such as
  `/home/me/Games/VODKA/vodka.exe`. The same way opens on Windows when the folder window cannot.

## [1.0.8] - 2026-12-19

### Added
- Wear Style for 2,512 more pieces, for Jason and Lucia. Depending on the piece, you can wear it tucked or untucked, open or
  closed, with or without a belt or socks, and more. Choose it under Wear Style in the home wardrobe.
- 479 of the game's own pieces now also have a tile on the Wardrobe Studio page, at the end of their lists.
- New lists: Accessories > Towels for both; Tops > Shirts > Denim and Tops > Shirts > Camp Shirts for Jason; Bottoms > Shorts >
  Lounge Shorts and Accessories > Jewelry > Personal Necklaces for Lucia.
- Underwear has its own list for Lucia: Bottoms > Underwear, next to Bikini Bottoms. It holds 178 pieces that stood among the
  bikini bottoms.
- A new outfit for Jason: **Hazmat Suit**, with its respirator, gloves and boots. It is the last one in Outfits > Jobs >
  Workers & Trades.

### Changed
- The longest lists are split into smaller ones by kind, for example T-Shirts into Oversized & Boxy, Logos & Slogans and more.
  No list has more than 200 pieces now. This is for Wardrobe in the pause menu; the home wardrobe is as before.
- Installing is much faster. Building the wardrobe files takes about a minute now; on our PC it was six to eight. When a step fails,
  the installer names the tool that failed.
- 30 of the game's own pieces that had no price now cost $8 to $1,480, close to what the game asks for similar pieces.
- Thrillbilly MX Gear is there as a whole outfit only. Its pieces have no tiles of their own, because the game takes them off again
  when one is missing.
- Jason's "Duty Belt" that was really a set of magazine pouches is now called "Magazine Pouches". It is in Accessories > Belts & Gear,
  142 to 149. Some other pieces in that list moved a few places.
- 24 of Lucia's outfits in Outfits > Story > Mission Looks are gone from the page. The game itself made them without pants: they were
  only a top and a jacket. Every piece is still there on its own under Tops. Two of Jason's, "Outfit (2)" and "Outfit (13)",
  are gone too: they held only nails or piercings.
- Lucia's outfit 21 in Story > Mission Looks (43 before) has a proper name: "Blue Satin Bandeau Set".
- Nails, piercings and grillz are no longer in Wardrobe Studio. They belong in the salon and the tattoo parlour, where
  ExtendedShops sells them. The Nails and Piercings lists are gone, and so are 56 earrings that ExtendedShops sells as its
  own. They will return in a future update, when they are sorted properly. Outfits no longer hold these pieces; they keep
  all their clothes. Pieces you already own are kept in your save.
  Only the nipple piercings are still here, in One Pieces > Costume. Two small hoop earrings in
  Jason's Experimental list are gone too.
- Jason's hazmat suit and its gloves have proper names: **Hazmat Suit** (One Pieces > Jumpsuits) and **Chemical Gloves**
  (Accessories > Gloves > Work & Sport).

### Fixed
- The game no longer crashes when you put on certain masks from Wardrobe in the pause menu: respirators, ski masks, novelty
  masks and more, 146 in all. It happened at once when you clicked one of them, with or without body armor.
- The mannequins in the shops have their heads again. Wardrobe Studio had taken them away, so caps and masks floated in the air.
  Do you wear a mannequin head in your save? Put it on again after the update. Jason's are in Accessories > Masks > Costume,
  Lucia's are now in One Pieces > Costume.
- Your character's own body no longer shows through mannequin pieces, ghost pieces and the Merman tail, also in the wardrobe
  preview. Set `hide_body=0` in WardrobeStudio.ini to turn this off. Take off mannequin, ghost and tail pieces first, or your
  character's own body parts stay away.
- 225 pieces can now be worn properly and have left Accessories > Experimental; 120 are still there. The new places, as you see them
  in Wardrobe in the pause menu:
  - Jason:
    - Accessories > Badges & Patches: two graphic badges and a patch
    - Accessories > Headwear > Cowboy Hats: 16 cowboy hats
    - Accessories > Jewelry > Ties & Bandanas: eight bow ties, six neckerchiefs and three stethoscopes
    - Accessories > Towels: 11 neck towels and five bath towels
    - One Pieces > Costume: four pairs of demon horns, three costume tails, pasties and nipple piercings
    - Tops > Body Armor: six sets of padded arm guards
    - Tops > Shirts > Camp Shirts: 13 camp shirts
    - Tops > Shirts > Rolled Sleeve Shirts: 24 rolled sleeve shirts
    - Tops > Shirts > Uniform: a lab coat and a maintenance shirt
  - Lucia:
    - Accessories > Belts & Gear: magazine pouches and a pair of suspenders
    - Accessories > Headwear > Headscarves: four shower caps
    - Accessories > Helmets: two helmet cameras
    - Accessories > Jewelry > Ties & Bandanas: 13 neckerchiefs, four neck bows, four neckties and three stethoscopes
    - Accessories > Towels: four bath towels
    - One Pieces > Bodysuits: a bodysuit
    - One Pieces > Costume: 39 mannequin heads, upper bodies and lower bodies, a pyramid hood, demon horns, a demon tail, a
      graphic bodysuit and nipple piercings
    - Tops > Body Armor: three sets of padded arm guards
    - Tops > Jackets > Leather Jackets: seven leather biker jackets
    - Tops > Jackets > Suit: two trench coats
    - Tops > Jackets > Work: 16 aprons
    - Tops > Lingerie: seven sets of pasties and a lace teddy
    - Tops > Shirts > Uniform: a lab coat
    - Tops > Tank Tops > Graphic & Logo Tanks: the Rusty Anchor tank top
- Jason's gloves have a camera view of their own. Before, the camera stayed where it was, for example at the feet after you looked at
  footwear. It now shows the whole body.
- Four of Lucia's leather biker jackets were broken near the legs. They are whole now.
- A and D turn your character for as long as you hold them again, and the arrow keys only move through the pieces. With VISE 0.8.0,
  A and D hardly turned the character; with TrueKeys installed as well, the arrow keys turned it instead. One press of V now
  changes the wear style once, also when you hold the key a little longer.
- Lucia's four "Patchwork Blazers" are cardigans. They are now called "Patchwork Cardigan" and are in Tops > Cardigans, 46 to 49.
  Before, they were in Tops > Jackets > Suit.
- Jason's "Rubber Gloves" are a novelty item. They are now called "Novelty Rubber Gloves" and are in Accessories > Gloves > Costume.
  Before, they were in Accessories > Gloves > Work & Sport.
- An update keeps your settings when the plugin moves to VISE's `plugins` folder. The installer moves them along.
- The wardrobe page is empty when Native mods is off in the VODKA launcher. The installer now tells you so at the end.
- With VISE 0.9.1, the Wardrobe row in the pause menu has its own icon, and a click on it closes the menu and opens the wardrobe.
  Since 0.9.0, VISE no longer passes that click on to the game.
- The installer names VISE 0.9.1 as the version to use, and tells you when yours is 0.9.0 or newer than 0.9.1.
- The installer no longer stops at once when one of its programs crashes, as with `STOPPED: -I failed (3221225477)`. It runs the
  program once more and goes on. If it crashes again, the installer tells you what to try, and it names its own files that are
  damaged or missing.
- Pants, tops and footwear stay off when you take them off in the wardrobe. The game no longer puts default clothes back on
  while you build an outfit. After you load your save, the game may dress your character again.
- A rare crash when opening a list in the wardrobe. The game did not check whether the list had a camera setting.
- Shoes you take off stay off: the game no longer puts a random pair on when you leave home barefoot.
- When an outfit you just bought does not go on, the page no longer ignores every later press. It is free again after about
  10 seconds, without closing the wardrobe.
- Jason's helmet 128 showed "Currently sold out". You can now buy it for $25.
- With ExtendedShops installed, many outfits were bought but never put on. They held nails or piercings that ExtendedShops
  takes as its own.
- Outfits that began with a hat could be bought but never went on. Jason's **M7Mara (4)** (Outfits > Gangs), **Landscaper
  (Budget 1)** (Outfits > Jobs > Workers & Trades) and **Costume Suit & Novelty Mask (2)** (Outfits > Costumes) are three of
  them; these and 12 more outfits now go on like any other outfit.
- On a fresh VISE install, the first run of the installer put the Wardrobe row into the pause-menu layout file instead of
  letting VISE add it; only a second run did it the VISE way. A first install now already uses VISE's own row, so it no
  longer clashes with other mods' rows (such as ExtendedShops) until the installer is run again.
- With VISE beside `vodka.exe`, the plugin files were installed into `mods`, where VISE does not look for them: Pause >
  Wardrobe did nothing. They now go once into VISE's `plugins` folder. If a real `ViceHook.dll` is also in `mods`, the
  installer says that the two mod loaders compete and that it is better to remove ViceHook, so that VISE is the only loader.
- With VISE loading `WardrobeStudio.asi` from its `plugins` folder, VISE could do so before `mods\UiKit.dll` was loaded.
  The plugin now also looks for UiKit.dll beside its own module and in the mods folders next to VISE's plugins folder.

### Known issues
- With VISE 0.9.0, a click on the Wardrobe row may do nothing. Please use VISE 0.9.1 or 0.8.0. Versions newer than 0.9.1 are not
  tested with this release.
- A few other pieces of the game's own may still show "Currently sold out".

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

## [1.0.7] - 2026-12-17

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
