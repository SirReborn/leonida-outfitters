// Wardrobe Studio: the game's own wardrobe (own clothes, as at home) opened at the changing rooms of our store (homewardrobe.cpp). All rights reserved.
#pragma once
#include "common.h"

namespace homewardrobe {
bool open(const float at[3], float heading);
void tick();
bool busy();
}
