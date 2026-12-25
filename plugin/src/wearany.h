// Wardrobe Studio: a switch to wear clothes of different kinds together (dress and jeans). All rights reserved.
#pragma once
#include "common.h"

namespace wearany {
void tick();
void onUnload(bool processExit);
void head(uint32_t kit);
void fill(bool leadPiece);
int install(uint64_t base);
}
