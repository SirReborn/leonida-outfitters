// Wardrobe Studio: the game's own barber page in our room, on a barber chair we bring. All rights reserved.
#pragma once
#include "common.h"

namespace salon {
void open();
void load();
void tick();
bool busy();
void onUnload(bool processExit);
}
