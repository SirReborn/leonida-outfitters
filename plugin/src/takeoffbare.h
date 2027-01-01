// Leonida Outfitters: a piece taken off takes nothing else off and brings nothing back (2027-01-01, GitHub 63 and 80).
// Shared func_75DB3A picks what goes with the piece in focus from the last pieces seen on each place. On "take off" it sets, for a
// woman's upper body, "no see-through piece without something under it" (local_26 = 1): an old top that is not worn is put on again,
// and a worn see-through one (kit tag 74077CA0: shrugs, mesh) without a lined version comes off. The game never lets the last piece
// off, so it needs that; with take_off_any the player decides. 75E7BE, "push 1" of the take-off branch, now is "push 0".
// Looking at a see-through piece keeps the game's rule (the other branch, func_5E35AF). Tests: tests\takeoffbare.cpp. All rights reserved.
#pragma once
#include "scriptcode.h"

namespace takeoffbare {
inline scriptcode::Patch g_push = {0x75E7BE, 2, {0x1A, 0x90}};

constexpr scriptcode::Patch kBefore = {0x75E7A8, 22, {0xDC, 0x32, 0xDF, 0xE5, 0xD3, 0xD7, 0x32, 0x6E, 0xE8, 0x21, 0x85, 0x5E, 0xB1, 0xB3, 0x85, 0x9F, 0x4E, 0xA0, 0xC1, 0x69, 0x19, 0xAD}};
constexpr scriptcode::Patch kAfter = {0x75E7C0, 8, {0x69, 0x19, 0xAA, 0xDD, 0x0B, 0x7B, 0xE1, 0xC7}};
constexpr uint8_t kNo[2] = {0xDD, 0x0B};
static_assert(scriptcode::operand(0x1A, 0) == 0xC7);

inline int g_told = 0;

inline void keep() {
    const uint64_t program = scriptcode::shared();
    if (!program) return;
    if (g_push.on && !scriptcode::isGame(program, g_push)) return;
    const bool ok = scriptcode::isGame(program, kBefore) && scriptcode::isGame(program, kAfter) && scriptcode::put(program, g_push, kNo);
    if (g_told != (ok ? 1 : 2)) ws::log("take off: only the piece itself, no other top with it: %s", ok ? "on" : "NOT on, the script is not as expected");
    g_told = ok ? 1 : 2;
}

inline void unload() {
    if (!g_push.on) return;
    ws::log("take off: unload: the game's rule for other tops %s", scriptcode::restoreOurs(scriptcode::shared(), g_push) ? "put back" : "NOT put back");
}
}
