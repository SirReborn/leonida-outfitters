// Wardrobe Studio: the game's own shop page for our store, opened anywhere by the plugin (nativeshop.cpp).
// All rights reserved.
#pragma once
#include "common.h"

namespace nativeshop {
void noteFiber();
bool open();

bool busy();
void stop();
bool pageUp();
bool closing();
bool takeFallback();
void tick();
void onTurnKey(DWORD vk, bool down);
void onUnload(bool processExit);
}
