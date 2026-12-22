// Wardrobe Studio: the game's own tattoo studio page in our room, on a tattoo chair we bring. All rights reserved.
#pragma once
#include "common.h"

namespace tattoopage {
void open();
void load();
void tick();
bool busy();
void onUnload(bool processExit);
}
