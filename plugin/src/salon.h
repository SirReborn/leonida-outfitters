// Wardrobe Studio: the game's own barber page in our room, on a barber chair we bring. All rights reserved.
#pragma once
#include "common.h"

namespace salon {
void open();
void load();
void tick();
struct Tile { unsigned item = 0, cls = 0; };
Tile tile();
bool busy();
void onUnload(bool processExit);
}
