// Wardrobe Studio: the button that takes all tattoos off, on the tattoo page of the game's own studios. All rights reserved.
#pragma once
#include "common.h"
#include "pagecall.h"

namespace tattoostudio {
void tick();
bool menuUp();
bool free();

bool salonSeen(pagecall::Found* page);
void onUnload(bool processExit);
}
