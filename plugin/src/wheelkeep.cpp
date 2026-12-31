// Wardrobe Studio: owned goggles, hard hats and respirators stay on the gear wheel, the part that touches the game (wheelkeep.h). All rights reserved.
#include "wheelkeep.h"

#include <iterator>

#include "autoadd.h"
#include "common.h"
#include "takeoff.h"

namespace wheelkeep {
namespace {
constexpr uint64_t INV_ID_FROM_PED = 0x5C09919CEC2DCB5Dull;
constexpr uint64_t kLookEvery = 100, kOwnedLasts = 1000;
struct State { uint32_t kit = 0, told = 0; bool owned = false, foreign = false; uint64_t at = 0; };
State g_state[std::size(g_places)];
Ped g_ped{};

bool owned(const Ped& p, State& s, uint32_t kit, uint64_t now) {
    if (s.kit == kit && s.at && now - s.at < kOwnedLasts) return s.owned;
    unsigned slot = 0;
    takeoff::trueMarks(true);
    s.owned = autoadd::markedWorn(vh::invoke<int32_t>(INV_ID_FROM_PED, p), kit, &slot) >= 0;
    takeoff::trueMarks(false);
    s.kit = kit, s.at = now;
    return s.owned;
}
bool asExpected(uint64_t program, const Place& x) {
    __try {
        const auto* code = *reinterpret_cast<const uint8_t* const*>(program + 0xE8);
        return code && *reinterpret_cast<const uint32_t*>(program + 0xF8) >= x.to && *reinterpret_cast<const uint32_t*>(program + 0xF8) >= kSwitchEnd &&
               sumOf(code, x.from, x.to, x.patch.offset) == x.sum && sumOf(code, kSwitch, kSwitchEnd) == kSwitchSum;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
bool stands(uint64_t program, const Place& x) {
    scriptcode::Patch p = x.patch;
    p.game[0] = x.ours();
    return scriptcode::isGame(program, p);
}
void out(Place& x) {
    if (!x.patch.on) return;
    const uint64_t program = scriptcode::shared();
    if (program && !scriptcode::restoreOurs(program, x.patch) && stands(program, x)) return;
    x.patch.on = false;
}
void in(Place& x, State& s, uint32_t kit) {
    const uint64_t program = scriptcode::shared();
    if (!program) return;
    const bool here = stands(program, x);
    if (here && !x.patch.on) x.patch.ours[0] = x.ours(), x.patch.on = true;
    if ((!here && !scriptcode::isGame(program, x.patch)) || !asExpected(program, x)) {
        out(x);
        if (!s.foreign) ws::log("wheel memory: NOT in for the %s: the script is not as expected (another mod?), left alone", x.name);
        s.foreign = true;
        return;
    }
    s.foreign = false;
    const uint8_t byte = x.ours();
    if (!here && !scriptcode::put(program, x.patch, &byte)) return;
    if (s.told != kit) ws::log("wheel memory: %s %08X is owned: it stays on the wheel when it comes off", x.name, kit);
    s.told = kit;
}
}

void tick() {
    static uint64_t next = 0;
    const uint64_t now = ws::now();
    if (now < next) return;
    next = now + kLookEvery;
    const Ped p = ws::me();
    if (!ws::exists(p)) {
        for (Place& x : g_places) out(x);
        return;
    }
    if (memcmp(&p, &g_ped, sizeof p) != 0) {
        g_ped = p;
        for (State& s : g_state) s.at = 0;
    }
    static takeoff::WornPiece worn[512];
    const int n = takeoff::wornPieces(p, worn, 512);
    for (size_t i = 0; i < std::size(g_places); ++i) {
        State& s = g_state[i];
        const uint32_t kit = wanted(g_places[i].category, worn, n, [&](uint32_t k) { return owned(p, s, k, now); });
        if (kit) in(g_places[i], s, kit);
        else out(g_places[i]);
    }
}

void onUnload(bool processExit) {
    if (processExit) return;
    for (Place& x : g_places) out(x);
}
}
