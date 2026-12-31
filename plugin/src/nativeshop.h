// Wardrobe Studio: the game's own shop page for our store, opened anywhere by the plugin (nativeshop.cpp).
// All rights reserved.
#pragma once
#include "common.h"

namespace nativeshop {
void noteFiber();
bool open();

struct Goods { uint32_t storeMale, storeFemale, node, label, typeMale, typeFemale; };
struct Place { float x, y, heading, floor; };
bool open(const Goods& goods, const Place& at);

uint32_t paid();
bool busy();
void stop();
bool pageUp();
bool styleChosen();
bool readsUnworn(uint32_t item);
void wheelStyle(uint32_t kit, uint32_t style);
unsigned wheelSaid();
using WheelStyle = uint32_t (*)(uint32_t kit);
bool wheelStyles(WheelStyle of);
int wheelStyled();
bool closing();
bool takeFallback();
void tick();
void onTurnKey(DWORD vk, bool down);
uint64_t programOf(uint32_t name);
uint64_t scriptThread();
void onUnload(bool processExit);
}
