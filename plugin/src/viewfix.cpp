// Wardrobe Studio: two views the game's pages have but do not give to our pieces. All rights reserved.

#include "viewfix.h"

#include "scriptcode.h"

namespace viewfix {
namespace {
using scriptcode::Patch;
using scriptcode::operand;

Patch g_thigh{0x056BBC, 4, {0x68, 0x45, 0x4C, 0x9F}};
constexpr uint8_t kNoJump[4] = {0x68, 0x45, 0x4C, operand(4, 0)};

constexpr int kHairPlaces = 2;
Patch g_gate{0x822780, 4, {0x0D, 0xC8, 0xE5, 0xD3}};
Patch g_hair[kHairPlaces] = {{0x822788, 8, {0x8C, 0x68, 0x40, 0xE0, 0xF1, 0xDA, 0xB6, 0xF6}}, {0x822790, 8, {0xC2, 0xEE, 0x74, 0xED, 0xDC, 0x45, 0x4C, 0x6E}}};
constexpr uint8_t kShut[4] = {0xDD, 0x0B, 0xA0, 0xC4};
constexpr uint8_t kHair[kHairPlaces][8] = {{0x8C, 0xB1, 0xB3, 0x85, 0xF4, 0x6C, 0xA0, 0xC1}, {0x20, 0xA6, operand(20, 0), 0x69, 0x19, operand(6, 0), 0x4C, 0x6E}};
static_assert(operand(18, 0) == 0x9F && operand(32, 0) == 0x25 && operand(15, 0) == 0x6E);

int g_thighTold = 0, g_hairTold = 0;

void keepThigh(uint64_t program) {
    if (g_thigh.on && !scriptcode::isGame(program, g_thigh)) return;
    const bool ok = scriptcode::put(program, g_thigh, kNoJump);
    if (g_thighTold != (ok ? 1 : 2)) ws::log("wardrobe camera: thigh view for leg holsters: %s", ok ? "on" : "NOT on, the script is not as expected");
    g_thighTold = ok ? 1 : 2;
}
bool hairBack(uint64_t program) {
    bool any = g_gate.on;
    for (const Patch& p : g_hair) any = any || p.on;
    if (!any) return true;
    if (!g_gate.on && !scriptcode::put(program, g_gate, kShut)) return false;
    bool all = true;
    for (Patch& p : g_hair) all = scriptcode::restoreOurs(program, p) && all;
    return all && scriptcode::restoreOurs(program, g_gate);
}
void keepHair(uint64_t program) {
    int game = 0, ours = 0;
    for (const Patch& p : g_hair) {
        if (scriptcode::isGame(program, p)) ++game;
        else if (p.on) ++ours;
    }
    if (ours == kHairPlaces && !g_gate.on) return;
    if (g_hairTold == 2) return;
    bool ok = game == kHairPlaces && scriptcode::isGame(program, g_gate) && scriptcode::put(program, g_gate, kShut);
    for (int i = 0; ok && i < kHairPlaces; ++i) ok = scriptcode::put(program, g_hair[i], kHair[i]);
    if (ok) ok = scriptcode::restoreOurs(program, g_gate);
    if (!ok) hairBack(program);
    if (g_hairTold != (ok ? 1 : 2)) ws::log("salon: body hair is shown without clothes: %s", ok ? "on" : "NOT on, the script is not as expected: left alone");
    g_hairTold = ok ? 1 : 2;
}
}

void tick() {
    static uint64_t next = 0;
    if (ws::now() < next) return;
    const uint64_t program = scriptcode::shared();
    if (!program) return;
    next = ws::now() + 1000;
    keepThigh(program);
    keepHair(program);
}

void onUnload(bool processExit) {
    if (processExit) return;
    const uint64_t program = scriptcode::shared();
    if (g_thigh.on) ws::log("wardrobe camera: thigh view: unload: the game's rule %s", scriptcode::restoreOurs(program, g_thigh) ? "put back" : "NOT put back");
    if (g_hair[0].on || g_hair[1].on || g_gate.on) ws::log("salon: body hair: unload: the game's rule %s", hairBack(program) ? "put back" : "NOT put back");
}
}
