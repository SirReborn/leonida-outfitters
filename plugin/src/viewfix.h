// Wardrobe Studio: two views the game's pages have but do not give to our pieces. All rights reserved.
#pragma once

namespace viewfix {

void tick(bool ourSalon, bool realSalons = false);
bool undresses();
bool undressesReal();
void onUnload(bool processExit);
}
