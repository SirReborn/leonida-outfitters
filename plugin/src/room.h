// Wardrobe Studio: the wardrobe's own room, built from the game's props under the map. All rights reserved.
#pragma once
#include "store.h"

namespace room {
void load();
bool open(const Ped& p);
void prepare();
void ahead(bool page);
void hurry();
void rest();
void close();
bool inside();
void tick();
void helperMain();
constexpr int kHelpers = 6;
}
