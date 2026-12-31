// Wardrobe Studio: gives back unlocks a save has lost. All rights reserved.
// Versions 2.2.0 to 2.3.3 let the game save only part of its unlock list, so earned unlocks went missing (registering cars
// with trackers, cards, weapons). The awards that gave them are one-time, so the game never gives them again. The save keeps
// the claimed awards in a list of its own, which was never cut: an award held there whose unlock is missing was lost, and is
// set again and saved from then on. Awards whose unlock the story takes away again are not in the list.
#include "unlockrepair.h"

#include "autoadd.h"
#include "common.h"
#include "unlockrepairrule.h"

#include <string>

namespace unlockrepair {
namespace {
constexpr uint64_t INV_HAS_AWARD = 0x97EF00AE2929FDB1ull;
constexpr uint64_t INV_ID_FROM_PED = 0x5C09919CEC2DCB5Dull;
constexpr int32_t kInventories[] = {int32_t(0xC0000001), int32_t(0xC0000002), int32_t(0xC0000003)};
constexpr Row kRows[] = {
#include "unlockrepair.inc"
};
constexpr int kCount = int(sizeof kRows / sizeof kRows[0]);
constexpr int kPerTick = 20;
constexpr uint64_t kEvery = 10000;
constexpr struct { uint32_t item; const char* name; } kTools[] = {
    {0xEE916660, "snap gun"}, {0x80718941, "key cloner"}, {0x4585125A, "cut-off tool"}, {0x8642D967, "dye pack jammer"}};
}

void tick() {
    static uint64_t next = 0;
    static int at = 0, toldHeld = -1, toldNone = -1;
    static bool toolsTold = false;
    static Sum sum;
    const uint64_t t = ws::now();
    if (at == 0 && t < next) return;
    const Ped me = ws::me();

    static std::string who;
    static uint64_t since = 0;
    const std::string now = ws::exists(me) ? ws::who(me) : std::string();
    if (now != who) { who = now, since = t, at = 0, sum = {}; }
    if ((who != "Jason" && who != "Lucia") || t < since + 5000) return;
    const int32_t own = vh::invoke<int32_t>(INV_ID_FROM_PED, me);
    if (own == -1 || own == 0) { at = 0; sum = {}; return; }
    for (int k = 0; k < kPerTick && at < kCount; ++k, ++at)
        step(kRows[at], sum,
             [&](uint32_t award) {
                 if (vh::invoke<bool>(INV_HAS_AWARD, (uint64_t)(int64_t)own, (uint64_t)award)) return true;
                 for (int32_t inv : kInventories)
                     if (inv != own && vh::invoke<bool>(INV_HAS_AWARD, (uint64_t)(int64_t)inv, (uint64_t)award)) return true;
                 return false;
             },
             [](uint32_t id) { return autoadd::unlockFlag(id); },
             [](const Row& r, uint8_t before) {
                 ws::log("unlock repair: %08X given back (award %08X is claimed, flags were %02X)", r.unlock, r.award, before);
             });
    if (at < kCount) return;
    if (sum.back || sum.held != toldHeld || sum.none != toldNone)
        ws::log("unlock repair: %d of %d one-time unlocks earned, %d were missing and are back%s, %d without an entry", sum.held, kCount,
                sum.back, sum.back ? " (save the game to keep them)" : "", sum.none);
    toldHeld = sum.held, toldNone = sum.none;
    if (!toolsTold) {
        toolsTold = true;
        for (const auto& tool : kTools) {
            const uint8_t* f = autoadd::unlockFlag(tool.item);
            if (f && !(*f & 0x02) && autoadd::owned(tool.item)) ws::log("unlock repair: %s is owned but not unlocked (left as it is)", tool.name);
        }
    }
    at = 0, sum = {}, next = t + kEvery;
}
}
