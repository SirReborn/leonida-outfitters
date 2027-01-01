// Wardrobe Studio: a wardrobe of the game is ready as soon as it is without our pieces (2027-01-01). All rights reserved.
// Why: before the prompt of a wardrobe at home works, the game makes a list of what it holds (shared type_1E58F9DACAB55B05), and after every change
// of the inventory it makes it again. It does so in two rounds, each with the same 400 steps a frame: the owned pieces (func_5E9D90, 5 steps each),
// then EVERY piece in the wardrobe's menu, owned or not (func_6B1B9B, 5 steps, about 11 for an owned one). The game's menu has 2,321 pieces, ours
// some 16,000: 240 frames instead of about 35, more with many owned pieces. The page waits for the list as well, but 7 seconds at most
// (func_05A87D): on a slow PC it then closes again without a word.
// How: the two numbers are 4000 instead of 400. The list and its order are the game's own. In game since 2026-12-29 for the changing rooms of our
// store only (second number): 42 frames instead of 240. Written once, the code stays as long as the script is loaded. Test: tests\listpace.cpp.
#pragma once
#include "scriptcode.h"

namespace listpace {
constexpr int kPlaces = 2;
constexpr uint32_t kSteps = 4000;

inline scriptcode::Patch g_pace[kPlaces] = {{0x5E9E75, 4, {0x55, 0xF1, 0xA7, 0xB6}}, {0x6B1BE9, 4, {0x55, 0xF1, 0xA7, 0xB6}}};
constexpr uint8_t kFast[4] = {scriptcode::operand(uint8_t(kSteps & 0xFF), 0), scriptcode::operand(uint8_t(kSteps >> 8), 1), scriptcode::operand(0, 2), scriptcode::operand(0, 3)};
static_assert(scriptcode::operand(uint8_t(400 & 0xFF), 0) == 0x55 && scriptcode::operand(uint8_t(400 >> 8), 1) == 0xF1 && scriptcode::operand(0, 2) == 0xA7 && scriptcode::operand(0, 3) == 0xB6);

inline int g_told = 0;
inline uint64_t g_lookAt = 0;

inline void tick() {
    const uint64_t t = ws::now();
    if (t < g_lookAt) return;
    g_lookAt = t + 500;
    const uint64_t program = scriptcode::shared();
    if (!program) return;
    int in = 0;
    for (auto& p : g_pace) in += (p.on && !scriptcode::isGame(program, p)) || scriptcode::put(program, p, kFast);
    const int now = in == kPlaces ? 1 : 2;
    if (g_told != now) ws::log("wardrobe list: read ten times faster, so a wardrobe is ready sooner: %s", now == 1 ? "on" : in ? "only one of its two numbers, the other is not as expected" : "NOT on, its numbers are not as expected");
    g_told = now;
}

inline void unload() {
    bool any = false, back = true;
    for (auto& p : g_pace) if (p.on) any = true, back = scriptcode::restoreOurs(scriptcode::shared(), p) && back;
    if (any) ws::log("wardrobe list: unload: the game's own pace %s", back ? "put back" : "NOT put back");
}
}
