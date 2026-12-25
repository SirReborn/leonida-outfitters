// Wardrobe Studio, the wardrobe page: hold one button to take off everything. All rights reserved.
#pragma once
#include "common.h"

namespace takeoffall {
using Page = uint64_t (*)();
void tick(bool up, const Ped& who);
bool step(uint64_t thread, Page page);
bool leave(uint64_t thread, Page page);

constexpr uint32_t kPiercings = 0x0C1E65EE, kGrillz = 0xAE8A68C5, kTattoos = 0x81DA4472;

constexpr bool comesOff(uint32_t cls, uint32_t type, uint32_t clothing) {
    return type == clothing && cls != kPiercings && cls != kGrillz && cls != kTattoos;
}
constexpr uint32_t kHoldBit = 16384, kLayerBit = 16;
constexpr uint32_t kPageBusy = 3;
constexpr uint32_t kPageDeaf = 64 | 128;
constexpr bool wanted(int pieces, bool bare, uint32_t shown, uint32_t state, bool partner) {
    return pieces > 0 && !bare && !(shown & kLayerBit) && !(state & kPageBusy) && !partner;
}
}
