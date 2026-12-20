// Wardrobe Studio: WardrobeStudio.ini beside the .asi. All rights reserved.
#include "config.h"

#include <algorithm>
#include <cstdlib>

namespace cfg {
bool nativeShopTeleport = true;
bool turnKeysBlock = true;
bool turnKeysGuard = true;
int truekeysArrows = 1;
int autoAddPerSecond = 20;
bool autoAddEnabled = false;
bool keepVest = true;
bool takeOffAny = true;
bool ownWorn = true;
bool hideBody = true;
bool noFiller = true;
bool keepSaved = true;
bool wearStyle = false;
bool ownedLog = true;

namespace {

int setting(const wchar_t* section, const wchar_t* key, int preset) {
    const std::wstring file = ws::moduleDir() + L"WardrobeStudio.ini";
    wchar_t value[32] = {};
    GetPrivateProfileStringW(section, key, L"", value, DWORD(std::size(value)), file.c_str());
    if (value[0]) return _wtoi(value);
    WritePrivateProfileStringW(section, key, std::to_wstring(preset).c_str(), file.c_str());
    return preset;
}
}

void load() {
    nativeShopTeleport = setting(L"Shop", L"native_shop_teleport", 1) != 0;
    turnKeysBlock = setting(L"Shop", L"turn_keys_block", 1) != 0;
    turnKeysGuard = setting(L"Shop", L"turn_keys_guard", 1) != 0;
    truekeysArrows = setting(L"Shop", L"truekeys_arrows", 1);
    const int pace = setting(L"AutoAdd", L"per_second", 20);
    autoAddPerSecond = pace > 0 ? std::min(pace, 1000) : 20;

    autoAddEnabled = setting(L"AutoAdd", L"enabled", 0) == 1;
    keepVest = setting(L"Vest", L"keep_worn", 1) != 0;
    takeOffAny = setting(L"Wardrobe", L"take_off_any", 1) != 0;
    ownWorn = setting(L"Wardrobe", L"own_worn", 1) != 0;
    hideBody = setting(L"Wardrobe", L"hide_body", 1) != 0;
    noFiller = setting(L"Wardrobe", L"no_filler", 1) != 0;
    wearStyle = setting(L"Shop", L"wear_style", 0) != 0;
    keepSaved = setting(L"Outfits", L"keep_saved", 1) != 0;
    ownedLog = setting(L"Log", L"owned_log", 1) != 0;
    ws::log("pause row opens the game's shop page %s", nativeShopTeleport ? "at the studio spot" : "where you stand");
}
}
