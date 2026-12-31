// Wardrobe Studio: puts single pieces on a ped that is not the player. All rights reserved.
#pragma once
#include <cstdint>
#include <string>

#include "natives.h"

namespace staffdress {
struct Key { uint64_t lo = 0; uint32_t hi = 0; };
bool key(const Ped& ped, uint32_t item, uint32_t style, Key* out, std::string* why);
int loaded(const Key& k);
bool request(const Key& k);
bool wear(const Ped& ped, const Key& k);
void takeOff(const Ped& ped, uint32_t item);
}
