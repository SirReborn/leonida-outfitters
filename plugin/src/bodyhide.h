// Wardrobe Studio: the own body does not show through mannequin halves, ghost pieces and the Merman tail. All rights reserved.
#pragma once
#include "common.h"
#include "viewlogic.h"

#include <vector>

namespace bodyhide {
void tick();
bool copyStands();

bool wearsOnFeet(const Ped& ped, std::vector<viewlogic::Piece>* worn, std::string* others);
void takeOff(const Ped& ped, uint32_t item);
bool putOn(const Ped& ped, viewlogic::Piece piece, bool freshKey, bool load);
void bareFeet(bool on);
void onUnload(bool processExit);
}
