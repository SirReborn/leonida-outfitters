// World outfits (Wardrobe Studio, Immersive version): puts an outfit on. All rights reserved.
#pragma once

#include <cstdint>
#include <vector>

#include "natives.h"

enum class WearState { Idle, Loading, Dressing, Done, Failed };

bool wearBegin(const Ped& ped, const std::vector<uint32_t>& items, uint32_t outfit = 0);
WearState wearUpdate();

void wearAbort();

const char* wearStep();

bool wearStored();

void wearPreload(const Ped& ped, const std::vector<uint32_t>& items, uint32_t outfit = 0);
