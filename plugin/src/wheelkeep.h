// Wardrobe Studio: goggles, hard hats and respirators you own stay on the gear wheel when they are taken off there (tests\wheelkeep.cpp, tests\wheelkeep.py). All rights reserved.

#pragma once
#include <cstdint>

#include "scriptcode.h"

namespace wheelkeep {
struct Place {
    uint32_t category;
    const char* name;
    uint32_t style;
    scriptcode::Patch patch;
    uint32_t from, to;
    uint64_t sum;
    uint8_t ours() const { return scriptcode::operand(uint8_t(style + 1), 0); }
};
inline Place g_places[] = {
    {0x7A4CDFC3, "goggles", 0x9B0F15AA, {0x1E1A7A, 1, {0x97}}, 0x1E1A78, 0x1E1A96, 0xFFCD89340F028124ull},
    {0x9925C067, "hat", 0xEDBD9EE7, {0x1E1BD2, 1, {0xA6}}, 0x1E1BD0, 0x1E1BEF, 0x46A1EAD42C55BEFDull},
    {0x7505EF42, "mask", 0xB69C6B60, {0x1E1A06, 1, {0x65}}, 0x1E19E0, 0x1E1A26, 0x4B5106869713AF58ull},
};
constexpr uint32_t kSwitch = 0x1E1934, kSwitchEnd = 0x1E1993;
constexpr uint64_t kSwitchSum = 0xA738734658ECCA07ull;

inline uint64_t sumOf(const uint8_t* code, uint32_t from, uint32_t to, uint32_t without = 0) {
    uint64_t s = 0xCBF29CE484222325ull;
    for (uint32_t i = from; i < to; ++i) if (i != without) s = (s ^ code[i]) * 0x100000001B3ull;
    return s;
}

template <class Piece, class Owned> uint32_t wanted(uint32_t category, const Piece* worn, int n, Owned owned) {
    uint32_t kit = 0;
    for (int i = 0; i < n; ++i) {
        if (worn[i].category != category) continue;
        if (!owned(worn[i].kit)) return 0;
        kit = worn[i].kit;
    }
    return kit;
}

void tick();
void onUnload(bool processExit);
}
