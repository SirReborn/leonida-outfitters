// Wardrobe Studio: the section Saved Outfits on our clothes page, as the home wardrobe has it. All rights reserved.
#pragma once
#include "common.h"

namespace savedoutfits {
using Page = uint64_t (*)();
void tick(bool up, const Ped& who);
bool step(uint64_t thread, Page page);
bool leave(uint64_t thread, Page page);
bool here();
bool taken(uint32_t button);
void* text(uint32_t name);
}
