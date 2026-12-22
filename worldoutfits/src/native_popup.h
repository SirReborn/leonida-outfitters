// World outfits (Wardrobe Studio, Immersive version): the game's own message for a new outfit. All rights reserved.
#pragma once
#include <cstdint>

bool nativePopup(const char* outfitName, float seconds);

bool nativePopupText(const char* utf8, float seconds);

uint64_t nativeText(const char* utf8);

const char* nativePopupStep();
uint32_t nativePopupId();

void nativePopupClear();

inline constexpr const char* kPopupLabelName = "ws_popup_outfit_added";
inline constexpr uint32_t kPopupLabel = 0xCB88FDB3u;
inline constexpr const char* kPopupLabelText =
    "~b~~1~~b~ has been added to your wardrobe ~BLIP_AMBIENT_WARDROBE~ Visit your safehouse ~BLIP_STYLE_SAFEHOUSE~ to equip it.";
