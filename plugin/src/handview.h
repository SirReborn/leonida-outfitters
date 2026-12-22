// Wardrobe Studio: the close view of her hand while a nail tile is in focus, of her foot on a toenail tile. A camera of our own; the page itself is not touched.
// All rights reserved.
#pragma once
#include "common.h"
#include "viewlogic.h"

namespace handview {
void load();
void begin(float heading, float floor);

void tick(const Ped& shown, viewlogic::Kind tile, bool turning);
void end(const char* why);
bool on();
bool onFeet();
}
