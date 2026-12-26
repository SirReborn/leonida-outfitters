// Wardrobe Studio: shoes and socks off on the salon page's copy of the character while her toes are looked at, and the very same on again.
// The page shows a copy and hides the player; the copy is thrown away when the page closes. The player's own clothes and saved outfits are not
// touched at all, so no way out (death, save load, character switch, plugin reload) can lose a pair of shoes. The rules are in viewlogic.h;
// off and on go the way bodyhide.cpp does it on the wardrobe's copy. All rights reserved.
#include "feet.h"

#include <vector>

#include "bodyhide.h"
#include "viewlogic.h"

namespace feet {
namespace {
constexpr uint64_t kPoseUpdate = 0x624ADDE2767A798Dull;
constexpr int kFreshKeyAfter = 20;
constexpr uint64_t kPageHas = 700;
viewlogic::Barefoot g_rule;
bool g_unread = false;
uint64_t g_since = 0;
Ped g_ped{};

std::string list(const std::vector<viewlogic::Piece>& v) {
    std::string s;
    for (const auto& p : v) s += ws::fmt(" %08X (kind %08X, key %016llX/%08X)", p.item, p.cat, (unsigned long long)p.lo, p.hi);
    return s.empty() ? " none" : s;
}

void step(const Ped& shown, bool off) {
    if (!g_rule.active() && !off) return;
    const bool first = !g_rule.active();
    std::vector<viewlogic::Piece> worn;
    std::string others;
    const bool readable = bodyhide::wearsOnFeet(shown, &worn, first ? &others : nullptr);
    if (!readable && !g_unread) ws::log("salon: shoes: the clothes cannot be read now");
    g_unread = !readable;
    if (first && worn.empty()) return;
    viewlogic::Barefoot::Event event;
    const auto acts = g_rule.step(ws::now(), off, readable, worn, &event);
    if (first && g_rule.active()) ws::detail("salon: shoes: off for now:%s; other clothes (item/kind):%s", list(g_rule.had()).c_str(), others.c_str());
    for (const auto& a : acts) {
        if (a.what == viewlogic::Act::Off) bodyhide::takeOff(shown, a.piece.item);
        else bodyhide::putOn(shown, a.piece, a.tries > kFreshKeyAfter, a.tries % 10 == 1);
    }
    if (event == viewlogic::Barefoot::Nothing) return;
    if (event == viewlogic::Barefoot::TakenOff || event == viewlogic::Barefoot::BackOn) vh::invoke<void>(kPoseUpdate, shown);
    static const char* const said[] = {"", "off, bare", "on again, as before", "did NOT come off", "did NOT come back on the page's copy (the player still has them)"};
    if (event == viewlogic::Barefoot::GaveUpOff || event == viewlogic::Barefoot::GaveUpOn) ws::log("salon: shoes: %s; worn now:%s", said[event], list(worn).c_str());
    else ws::detail("salon: shoes: %s; worn now:%s", said[event], list(worn).c_str());
}
}

void drop(const char* why) {
    if (g_rule.active()) ws::detail("salon: shoes: done with (%s)%s", why, g_rule.owes() ? "; the page's copy was still without them, the player always had them on" : "");
    g_rule.drop();
    g_unread = false;
    g_since = 0;
    g_ped = Ped{};
    bodyhide::bareFeet(false);
}

void tick(const Ped& shown, bool noShoes, bool byPage) {
    if (!g_rule.active() && !noShoes && !g_since) return;
    if (!ws::exists(shown) || shown == ws::me()) return drop("no copy of the character on the screen");
    if (g_rule.active() && !(shown == g_ped)) drop("another copy of the character");
    if (!noShoes) g_since = 0;
    else if (!g_since) g_since = ws::now();
    g_ped = shown;
    bodyhide::bareFeet(noShoes);

    step(shown, noShoes && (!byPage || g_rule.active() || ws::now() - g_since >= kPageHas));
}
}
