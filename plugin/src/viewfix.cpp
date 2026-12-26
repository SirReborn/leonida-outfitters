// Wardrobe Studio: two views the game's pages have but do not give to our pieces. All rights reserved.

#include "viewfix.h"

#include <cstring>
#include <iterator>

#include "scriptcode.h"
#include "undress.h"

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

constexpr uint32_t kOwnedAt = 0x9BB2DA;
constexpr uint8_t kOwnedGame[] = {0xD7, 0x32, 0x96, 0x19, 0xB7, 0x5D, 0x2A, 0x9F, 0x94, 0xA7, 0xB6, 0x01, 0xD9, 0x85, 0x5E, 0xB1, 0xB3, 0x85, 0x4E, 0x40, 0x56, 0xC1, 0x69,
                                  0x19, 0xAA, 0xDD, 0x0B, 0x6F, 0xF2, 0x56, 0x3B, 0xB1, 0xB3, 0x85, 0xF4, 0x6C, 0xA0, 0xC1, 0x20, 0xA6, 0x7C, 0x1A, 0x90, 0x6F, 0xF2};
constexpr uint8_t kOwnedOurs[] = {
    0xD7, 0x32, operand(15, 0),
    0x01, 0xD9, 0x85, 0x5E, 0xB1, 0xB3, 0x85, 0x4E, 0x40, 0x56, 0xC1,
    0x69, 0x19, operand(3, 0), 0xDD, 0x0B,
    0x89, 0x82, operand(0x18, 0), 0x57, 0x14, 0xA0, 0xC4,
    0x20, 0xA6, operand(12, 0),
    0x56, 0x3B, 0xB1, 0xB3, 0x85, 0xF4, 0x6C, 0xA0, 0xC1, 0x1A, 0xCD,
    0x6F, 0xF2, 0x69, 0x19, operand(1, 0)};
static_assert(sizeof kOwnedGame == 45 && sizeof kOwnedOurs == 45 && operand(23, 0) == 0x96 && operand(0x18, 0) == 0xFD && operand(5, 0) == 0x7C);
Patch g_noTile{0x9BB2A4, 4, {0x32, operand(5, 0), 0xDD, 0x0B}};
constexpr uint8_t kNoTile[4] = {0x32, operand(1, 0), 0xDD, 0x0B};
int g_ownedTold = 0;

template <size_t N, size_t kSize = N>
Patch patchOf(uint32_t at, const uint8_t (&game)[N]) {
    static_assert(kSize <= N && kSize <= scriptcode::kMost);
    Patch p{at, uint8_t(kSize), {}};
    memcpy(p.game, game, kSize);
    return p;
}
Patch g_owned = patchOf(kOwnedAt, kOwnedGame);
Patch g_strip = patchOf(undress::kStrip, undress::kStripGame), g_toes = patchOf(undress::kToes, undress::kToesGame), g_into = patchOf(undress::kInto, undress::kIntoGame);
int g_undressTold = 0;
template <size_t kSize, size_t N>
Patch startOf(uint32_t at, const uint8_t (&game)[N]) { return patchOf<N, kSize>(at, game); }

Patch g_real[4] = {startOf<sizeof undress::kPieceOurs>(undress::kSpare, undress::kSpareGame), startOf<sizeof undress::kLookOurs>(undress::kSpare2, undress::kSpare2Game),
                   startOf<sizeof undress::kRealStripOurs>(undress::kStrip, undress::kStripGame), patchOf(undress::kInto, undress::kIntoGame)};
const uint8_t* const kRealOurs[4] = {undress::kPieceOurs, undress::kLookOurs, undress::kRealStripOurs, undress::kRealIntoOurs};
int g_realTold = 0;

int g_thighTold = 0, g_hairTold = 0;

void keepThigh(uint64_t program) {
    if (g_thigh.on && !scriptcode::isGame(program, g_thigh)) return;
    const bool ok = scriptcode::put(program, g_thigh, kNoJump);
    if (g_thighTold != (ok ? 1 : 2)) ws::log("wardrobe camera: thigh view for leg holsters: %s", ok ? "on" : "NOT on, the script is not as expected");
    g_thighTold = ok ? 1 : 2;
}
bool ownedBack(uint64_t program) {
    if (!g_owned.on) return !g_noTile.on || scriptcode::restoreOurs(program, g_noTile);
    if (!g_noTile.on && !scriptcode::put(program, g_noTile, kNoTile)) return false;
    const bool back = scriptcode::restoreOurs(program, g_owned);
    return scriptcode::restoreOurs(program, g_noTile) && back;
}
void keepOwned(uint64_t program) {
    if (g_noTile.on && !scriptcode::restoreOurs(program, g_noTile)) return;
    const bool game = scriptcode::isGame(program, g_owned);
    if (g_owned.on && !game) return;
    bool ok = game && scriptcode::isGame(program, g_noTile) && scriptcode::put(program, g_noTile, kNoTile);
    if (ok) {
        ok = scriptcode::put(program, g_owned, kOwnedOurs);
        if (!ok) scriptcode::restoreOurs(program, g_owned);
        ok = scriptcode::restoreOurs(program, g_noTile) && ok;
    }
    if (g_ownedTold != (ok ? 1 : 2)) ws::log("salons: body hair can be bought: %s", ok ? "on" : "NOT on, the script is not as expected: its tiles stay without an action");
    g_ownedTold = ok ? 1 : 2;
}
bool undressBack(uint64_t program) {
    if (g_into.on && !scriptcode::restoreOurs(program, g_into)) return false;
    const bool toes = !g_toes.on || scriptcode::restoreOurs(program, g_toes), strip = !g_strip.on || scriptcode::restoreOurs(program, g_strip);
    return toes && strip;
}
void keepUndress(uint64_t program, bool ourSalon) {
    if (!ourSalon) { undressBack(program); return; }
    Patch* const all[] = {&g_toes, &g_strip, &g_into};
    const uint8_t* const ours[] = {undress::kToesOurs, undress::kStripOurs, undress::kIntoOurs};
    int in = 0;
    for (const Patch* p : all) in += p->on && !scriptcode::isGame(program, *p);
    if (in == 3) return;
    bool ok = true;
    for (int i = 0; ok && i < 3; ++i) ok = scriptcode::put(program, *all[i], ours[i]);
    if (!ok) undressBack(program);
    if (g_undressTold != (ok ? 1 : 2)) ws::log("salon: the page shows body hair in underwear and toenails without shoes: %s", ok ? "on" : "NOT on, the script is not as expected: pants stay on");
    g_undressTold = ok ? 1 : 2;
}
bool realBack(uint64_t program) {
    for (int i = 3; i >= 0; --i) if (g_real[i].on && !scriptcode::restoreOurs(program, g_real[i])) return false;
    return true;
}
void keepReal(uint64_t program) {
    int in = 0;
    for (const Patch& p : g_real) in += p.on && !scriptcode::isGame(program, p);
    if (in == 4) return;
    bool ok = true;
    for (int i = 0; ok && i < 4; ++i) ok = scriptcode::put(program, g_real[i], kRealOurs[i]);
    if (!ok) realBack(program);
    if (g_realTold != (ok ? 1 : 2)) ws::log("real salon: body and leg hair are shown in underwear at the chair: %s", ok ? "on" : "NOT on, the script is not as expected: pants stay on");
    g_realTold = ok ? 1 : 2;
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

void tick(bool ourSalon, bool realSalons) {
    static uint64_t next = 0;
    static bool was = false, wasReal = false;
    if (ourSalon == was && realSalons == wasReal && ws::now() < next) return;
    const uint64_t program = scriptcode::shared();
    if (!program) return;
    was = ourSalon, wasReal = realSalons;
    next = ws::now() + 1000;
    keepThigh(program);
    keepHair(program);
    keepOwned(program);
    if (ourSalon || !realSalons) realBack(program);
    keepUndress(program, ourSalon);
    if (!ourSalon && realSalons) keepReal(program);
}

bool undresses() { return g_strip.on && g_toes.on && g_into.on; }
bool undressesReal() { return g_real[0].on && g_real[1].on && g_real[2].on && g_real[3].on; }

void onUnload(bool processExit) {
    if (processExit) return;
    const uint64_t program = scriptcode::shared();
    if (g_thigh.on) ws::log("wardrobe camera: thigh view: unload: the game's rule %s", scriptcode::restoreOurs(program, g_thigh) ? "put back" : "NOT put back");
    if (g_owned.on || g_noTile.on) ws::log("salons: body hair for sale: unload: the game's rule %s", ownedBack(program) ? "put back" : "NOT put back");
    if (g_strip.on || g_toes.on || g_into.on) ws::log("salon: underwear: unload: the game's rule %s", undressBack(program) ? "put back" : "NOT put back");
    if (g_real[0].on || g_real[1].on || g_real[2].on || g_real[3].on) ws::log("real salon: underwear: unload: the game's rule %s", realBack(program) ? "put back" : "NOT put back");
    if (g_hair[0].on || g_hair[1].on || g_gate.on) ws::log("salon: body hair: unload: the game's rule %s", hairBack(program) ? "put back" : "NOT put back");
}
}
