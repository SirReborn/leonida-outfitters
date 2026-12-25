// Wardrobe Studio: objects without a skeleton no longer crash the game when it asks them for a bone. All rights reserved.
#pragma once
#include <cstdint>
namespace boneguard {
bool on();
bool put(uint8_t* check);
long long saved();
}
