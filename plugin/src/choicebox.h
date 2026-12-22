// Wardrobe Studio: the small box after the pause menu's Wardrobe row: Wardrobe / Salon / Tattoo Parlor.
// All rights reserved.
#pragma once
#include "common.h"

namespace choicebox {

void open();
void tick();
bool up();

using Opener = void (*)();
extern Opener salon;
extern Opener tattoo;
}
