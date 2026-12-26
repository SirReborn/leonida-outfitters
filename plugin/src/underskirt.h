// Wardrobe Studio: the chosen underwear stays on under a skirt or dress (2026-12-26). All rights reserved.
#pragma once
#include "scriptcode.h"

namespace underskirt {
constexpr int kPlaces = 2;

inline scriptcode::Patch g_jump[kPlaces] = {{0x75E87E, 2, {0x93, 0xF6}}, {0x75EB50, 2, {0x93, 0xF6}}};

constexpr scriptcode::Patch kBefore[kPlaces] = {{0x75E87C, 2, {0xD7, 0x32}}, {0x75EB4E, 2, {0xD7, 0x32}}};
constexpr scriptcode::Patch kGoal[kPlaces] = {{0x75E829, 10, {0x31, 0x95, 0x31, 0x95, 0x6D, 0x7D, 0x1A, 0x90, 0xDC, 0x32}},
                                              {0x75EAFB, 10, {0x31, 0x95, 0x31, 0x95, 0x6D, 0x7D, 0x1A, 0x90, 0xDC, 0x32}}};
constexpr uint8_t kStays[2] = {scriptcode::operand(uint8_t(-85), 0), 0xF6};
static_assert(scriptcode::operand(94, 0) == 0x93);
static_assert(0x75E87E - 85 == 0x75E829 && 0x75EB50 - 85 == 0x75EAFB);

inline int g_told = 0;

inline void keep() {
    const uint64_t program = scriptcode::shared();
    if (!program) return;
    bool ok = true;
    for (int i = 0; i < kPlaces; i++) {
        if (g_jump[i].on && !scriptcode::isGame(program, g_jump[i])) continue;
        ok = scriptcode::isGame(program, kBefore[i]) && scriptcode::isGame(program, kGoal[i]) && scriptcode::put(program, g_jump[i], kStays) && ok;
    }
    if (g_told != (ok ? 1 : 2)) ws::log("underwear under a skirt: %s", ok ? "the chosen one stays: on" : "NOT on, the script is not as expected");
    g_told = ok ? 1 : 2;
}

inline void unload() {
    if (!g_jump[0].on && !g_jump[1].on) return;
    bool back = true;
    for (auto& p : g_jump) if (p.on) back = scriptcode::restoreOurs(scriptcode::shared(), p) && back;
    ws::log("underwear under a skirt: unload: the game's rule %s", back ? "put back" : "NOT put back");
}
}
