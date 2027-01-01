// Wardrobe Studio: WardrobeStudio.ini beside the .asi. All rights reserved.
#include "config.h"

#include <algorithm>

#include "inifile.h"

namespace cfg {
bool nativeShopTeleport = true;
bool pages = true;
bool choiceBox = true;
bool ownRoom = true;
int roomBrightness = 15;
bool mouseZoom = true;
bool zoomPresets = true;
bool viewAgain = true;
bool realSalonViews = true;
int leftHandView = 1;
bool turnKeysBlock = true;
bool turnKeysGuard = true;
int truekeysArrows = 1;
int autoAddPerSecond = 20;
bool autoAddEnabled = false;
bool manyCash = true;
bool pageCounts = true;
bool keepVest = true;
bool takeOffAny = true;
bool mannequinHeads = true;
bool helmetsStay = true;
bool ownWorn = true;
bool hideBody = true;
bool ownLashes = true;
bool salonWords = true;
bool noFiller = true;
bool wearAnything = false;
int clothesWheel = 0;
int shoulderHolster = 0;
bool ringCamera = true;
bool tattooReplace = true;
bool keepSaved = true;
bool wearStyle = true;
bool vaultWatches = true;
int storeCircles = 6;
bool storeGoods = true;
bool storeStaff = true;
bool storeVehicles = true;
bool storeStaffReports = false;
bool takeOffAll = true;
bool savedOutfits = true;
bool details = false;
int perf = 0;
bool updateCheck = true;

namespace {
int setting(const wchar_t* section, const wchar_t* key, int preset, const char* about) {
    return inifile::number(ws::moduleDir() + L"WardrobeStudio.ini", section, key, preset, about);
}
}

void load() {
    nativeShopTeleport = setting(L"Shop", L"native_shop_teleport", 1, "1 = the pages open in their own room or in the garage, 0 = where you stand") != 0;
    pages = setting(L"Shop", L"pages", 1, "1 = the pause menu row opens the clothes, salon and tattoo pages, 0 = they stay closed, for the Immersive version") != 0;
    choiceBox = setting(L"Shop", L"choice_box", 1, "1 = the pause menu row asks for wardrobe, salon or tattoo parlor, 0 = it opens the wardrobe at once") != 0;
    ownRoom = setting(L"Shop", L"own_room", 1, "1 = the pages open in the white room, 0 = in the garage") != 0;
    roomBrightness = std::clamp(setting(L"Shop", L"room_brightness", 15, "how bright the white room is, 0 to 20"), 0, 20);
    storeGoods = setting(L"Shop", L"store_goods", 1, "1 = clothes are sold at the displays of the Leonida Outfitters store in Decor District, if it is installed, 0 = no prompts there") != 0;
    storeCircles = setting(L"Shop", L"store_circles", 6, "from how many metres the displays of the Leonida Outfitters store show their circle, 2 to 12; 0 = only the nearest one, when you stand at it");
    storeCircles = storeCircles <= 0 ? 0 : storeCircles < 2 ? 2 : storeCircles > 12 ? 12 : storeCircles;

    vaultWatches = setting(L"Shop", L"vault_prompts", 1, "1 = the two watches in the vault of the Leonida Outfitters store can be bought at their boxes, 0 = no prompt there") != 0;
    storeStaff = setting(L"Shop", L"store_people", 1, "1 = a cashier and a manager stand in the Leonida Outfitters store, 0 = nobody") != 0;
    storeVehicles = setting(L"Shop", L"store_vehicles", 0, "1 = a Paragon and a Sanchez stand at the Leonida Outfitters store, if it is installed, 0 = none") != 0;
    storeStaffReports = setting(L"Shop", L"store_staff_reports", 0, "1 = the staff of that store warns you and calls the police when you threaten them or stay in a staff room, 0 = only what the game does by itself") != 0;
    pageCounts = setting(L"Shop", L"page_counts", 1, "1 = the wardrobe page counts a section once and remembers it, 0 = it counts every piece again at each tab change") != 0;
    manyCash = setting(L"Shop", L"many_cash_parts", 1, "1 = a save with its money in hundreds of parts shows the right balance on the pages, 0 = it shows $0 there") != 0;
    mouseZoom = setting(L"Shop", L"mouse_zoom", 1, "1 = hold the left mouse button to zoom in on the wardrobe page and the right one to zoom out, 0 = the mouse does not zoom there") != 0;
    zoomPresets = setting(L"Shop", L"zoom_whole_figure", 1, "1 = the wardrobe page zooms in as well where it shows the whole figure on a piece, 0 = as the game does it (the zoom goes nowhere there)") != 0;
    viewAgain = setting(L"Shop", L"view_again", 1, "1 = the wardrobe page asks again when a piece with a close view is shown as the whole figure, and keeps the game's camera file loaded, 0 = neither") != 0;
    realSalonViews = setting(L"Shop", L"real_salon_views", 1, "1 = the salons of the game show the place a body hair style is on, body and leg hair in underwear, 0 = the game's own view and clothes") != 0;
    leftHandView = setting(L"Shop", L"left_hand_view", 1, "the close view of Lucia's hands is raised until the ring or the watch is in the picture: 1 = in the Leonida Outfitters store only, 2 = on every page, 0 = nowhere");
    turnKeysBlock = setting(L"Shop", L"turn_keys_block", 1, "1 = the turn keys (A and D, on a French keyboard Q and D) only turn the character on the page, 0 = they move in the grid as well") != 0;
    turnKeysGuard = setting(L"Shop", L"turn_keys_guard", 1, "1 = the grid stands still while A or D is held, 0 = it can move") != 0;
    truekeysArrows = setting(L"Shop", L"truekeys_arrows", 1, "arrow keys in the grid beside the mod TrueKeys: 1 = when it is installed, 2 = always, 0 = off");
    const int pace = setting(L"AutoAdd", L"per_second", 20, "how many pieces a second are added when enabled is 1");
    autoAddPerSecond = pace > 0 ? std::min(pace, 1000) : 20;

    autoAddEnabled = setting(L"AutoAdd", L"enabled", 0, "0 = you take the pieces yourself for $0, 1 = every piece is put into your wardrobe at once") == 1;
    keepVest = setting(L"Vest", L"keep_worn", 1, "1 = an empty bulletproof vest stays on, 0 = the game takes it off") != 0;
    takeOffAny = setting(L"Wardrobe", L"take_off_any", 1, "1 = every worn piece can be taken off, 0 = only what the game allows") != 0;
    takeOffAll = setting(L"Wardrobe", L"take_off_all", 1, "1 = hold a button on the wardrobe page to take off everything but underwear, 0 = no such button") != 0;
    mannequinHeads = setting(L"Wardrobe", L"mannequin_heads", 1, "1 = a mannequin head goes on when you choose it, 0 = it does not") != 0;
    helmetsStay = setting(L"Wardrobe", L"helmets_stay", 1, "1 = a helmet stays on when you walk indoors, 0 = the game takes it off") != 0;
    ownWorn = setting(L"Wardrobe", L"own_worn", 1, "1 = pieces you wear count as yours, so the look can be saved as an outfit, 0 = they do not") != 0;
    hideBody = setting(L"Wardrobe", L"hide_body", 1, "1 = your own body does not show through mannequin, ghost and tail pieces, 0 = it does") != 0;
    ownLashes = setting(L"Wardrobe", L"own_lashes", 1, "1 = full face makeup leaves Jason's own brows and lashes on while you look through it, 0 = Lucia's show on him for a moment") != 0;
    salonWords = setting(L"Wardrobe", L"salon_prompt", 1, "1 = salons that sell Jason makeup say Hair & Makeup for him too, 0 = they always say Hair") != 0;
    noFiller = setting(L"Wardrobe", L"no_filler", 1, "1 = the game adds no pants, top or shoes by itself, 0 = it does") != 0;
    wearAnything = setting(L"Wardrobe", L"wear_anything", 0, "1 = wear anything with anything, a dress over jeans too (expect clothes to poke through each other), 0 = the game's rule") == 1;
    clothesWheel = setting(L"Wardrobe", L"clothes_wheel", 2, "2 = the clothes you wear have a page of their own on the weapon wheel, one more press of the tab button after the items, 1 = they are on its items page, behind the vest, 0 = they are not on the wheel");
    if (clothesWheel != 1 && clothesWheel != 2) clothesWheel = 0;
    shoulderHolster = setting(L"Wardrobe", L"shoulder_holster", 1, "1 = a pistol or revolver you put away sits in the shoulder holster you wear, 0 = the game hides it");
    if (shoulderHolster) shoulderHolster = 1;
    ringCamera = setting(L"Wardrobe", L"ring_camera", 1, "1 = rings on the left hand are shown by the left-hand camera, 0 = the game's own view") != 0;
    wearStyle = setting(L"Shop", L"wear_styles", 1, "1 = up and down change the wear style of a piece on the page, 0 = they do not") != 0;
    tattooReplace = setting(L"Tattoos", L"tattoo_replace", 1, "1 = a new tattoo takes off the ones it covers, 0 = all of them stay") != 0;
    savedOutfits = setting(L"Outfits", L"saved_section", 1, "1 = the section Saved Outfits on the clothes page works as in the home wardrobe, 0 = its rows are left to the game's own page") != 0;
    keepSaved = setting(L"Outfits", L"keep_saved", 1, "1 = the game does not empty a saved outfit that holds a piece you do not own, 0 = it does") != 0;
    details = setting(L"Log", L"details", 0, "1 = much more is written to ViceHook.log, only useful when looking for a fault") != 0;
    perf = std::clamp(setting(L"Log", L"perf", 0, "1 = measures what the mod costs and writes WardrobeStudio_perf.txt, 2 = also compares with and without it once, 0 = off"), 0, 2);
    updateCheck = setting(L"Updates", L"check", 1, "1 = asks GitHub once per game start if a newer version is out and tells you, 0 = never asks") != 0;
    ws::log("the pages %s", !pages ? "are switched off in WardrobeStudio.ini" : nativeShopTeleport ? "open at the studio spot" : "open where you stand");
}
}
