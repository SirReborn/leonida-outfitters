// Wardrobe Studio: small changes to the game's loaded script code. All rights reserved.
// A script program is loaded as its file is: code at [program + 0xE8], 2-byte opcodes, then operand bytes scrambled by
// their place in the operand. So the same instruction has the same bytes anywhere.
#pragma once
#include "common.h"

namespace scriptcode {
constexpr uint32_t kShared = 0x08D17348u;
constexpr uint32_t kGamemodes = 0x17CA1D94u;
uint64_t shared();
uint64_t gamemodes();

constexpr uint8_t operand(uint8_t value, int place) {
    constexpr uint8_t key[8] = {0x85, 0x94, 0xA7, 0xB6, 0xC1, 0xD0, 0xE3, 0xF2};
    uint8_t inverse = 1;
    while (uint8_t(inverse * 0x6D) != 1) inverse = uint8_t(inverse + 2);
    return uint8_t(uint8_t(value * inverse) ^ key[place]);
}
static_assert(operand(0x0B, 0) == 0xD2 && operand(0x12, 0) == 0x9F);

constexpr size_t kMost = 16;

struct Patch {
    uint32_t offset;
    uint8_t size;
    uint8_t game[kMost];
    uint8_t ours[kMost] = {};
    bool on = false;
    uint32_t name = kShared;
};
bool isGame(uint64_t program, const Patch& p);
bool put(uint64_t program, Patch& p, const uint8_t* bytes);
bool restore(uint64_t program, Patch& p);
bool restoreOurs(uint64_t program, Patch& p);
}
