// The page of a real salon is the page our own salon opens (salon.cpp), but the game makes it, keeps it and ticks it. All rights reserved.
#include "realsalon.h"

#include <cmath>
#include <algorithm>
#include <cstdarg>
#include <cstring>
#include <string>
#include <vector>

#include "bodyhide.h"
#include "config.h"
#include "feet.h"
#include "handview.h"
#include "homewardrobe.h"
#include "nativeshop.h"
#include "pagecall.h"
#include "salon.h"
#include "salonpage.h"
#include "tattoopage.h"
#include "tattoostudio.h"
#include "viewfix.h"

namespace realsalon {
namespace {
using pagecall::f32;
using viewlogic::Kind;
constexpr uint32_t kNailTable = 2, kPartner = 64, kFreeStanding = 512;
constexpr uint32_t kFirstLists[2] = {0x08C06145u, 0x24D62CE7u};
constexpr uint64_t kClone = 0x79607531A2CA289Cull;
constexpr uint64_t kItemInfo = 0x4023EC4D016F5443ull;
constexpr uint64_t kPollMs = 100, kOwnLookMs = 300  , kSeekMs = 10000, kGoneMs = 500, kHoldMs = 500, kDressedMs = 1000;
constexpr uint64_t kLostMs = 250, kLostLongMs = 1500;
constexpr int kLostFrames = 6, kLostOften = 3, kMostLines = 60, kMostTiles = 8;
constexpr int kFrames = 96;

enum State { kIdle, kSeek, kOn, kWait };
State g_state = kIdle;
bool g_armed = false, g_up = false, g_ended = false, g_armTold = false;
uint64_t g_polledAt = 0, g_at = 0, g_lostAt = 0, g_goneAt = 0, g_armNext = 0, g_hairAt = 0, g_dressAt = 0, g_partAt = 0;
uint32_t g_serial = 0;
salonpage::Now g_now;
int g_lostFrames = 0, g_lostTimes = 0, g_tilesSaid = 0;
uint32_t g_item = 0, g_class = 0;
Kind g_kind = viewlogic::kNone, g_part = viewlogic::kNone;

void say(const char* f, ...) {
    static std::string last;
    static int lines = 0;
    char m[400];
    va_list a;
    va_start(a, f);
    vsnprintf(m, sizeof m, f, a);
    va_end(a);
    if (last == m || lines >= kMostLines) return;
    last = m;
    ws::log("real salon: %s%s", m, ++lines == kMostLines ? " (no more of these lines)" : "");
}

bool look(uint64_t th) {
    if (salonpage::done()) return false;
    pagecall::Frame f[kFrames];
    const int n = pagecall::frames(th, f, kFrames);
    salonpage::g_seen.looks++;
    if (n < 0) salonpage::g_seen.unread++;
    for (int i = 0; i < n; ++i)
        if (f[i].offset >= salonpage::kTick && f[i].offset < salonpage::kTickEnd && f32(f[i].program + 0x10) == scriptcode::kShared) return salonpage::note(f[i]), false;
    return false;
}
void noStep(uint64_t) {}
void arm() {
    if (g_armed || !tattoostudio::free() || ws::now() < g_armNext || ws::now() - g_at <= kOwnLookMs) return;
    g_armed = pagecall::arm(&noStep, 0, &look);
    g_armNext = ws::now() + 1000;
    if (!g_armed && !g_armTold) ws::log("real salon: the page cannot be followed now");
    g_armTold = !g_armed;
}

bool sees(uint32_t cls) { return viewlogic::isHair(viewlogic::kindOf(cls)); }
uint32_t classOf(uint32_t item) {
    alignas(16) uint8_t info[0x40] = {};
    uint32_t cls = 0;
    if (item && vh::invoke<bool>(kItemInfo, uint64_t(item), reinterpret_cast<uint64_t>(info), uint64_t(0))) memcpy(&cls, info + 4, 4);
    return cls;
}
Ped pedOf(const uint64_t (&handle)[2]) {
    Ped p{};
    p.a = handle[0], p.b = handle[1];
    return p;
}

void sayClothes(const Ped& p, const char* when) {
    std::vector<viewlogic::Piece> feet;
    std::string others;
    if (!bodyhide::wearsOnFeet(p, &feet, &others)) return ws::log("real salon: clothes: %s: the page's copy cannot be read", when);
    ws::log("real salon: clothes: %s: the page's copy wears %d pieces, %d of them shoes or socks", when, int(std::count(others.begin(), others.end(), '/') + feet.size()), int(feet.size()));
    ws::detail("real salon: clothes: piece/kind:%s", others.c_str());
}

void endView(const char* why) {
    if (g_ended) return;
    g_ended = true;
    handview::end(why);
    feet::drop(why);
    if (g_part != viewlogic::kNone || g_dressAt) ws::log("real salon: %s: the page's copy goes with it, the player was dressed all the time", why);
    g_part = g_kind = viewlogic::kNone;
    g_item = g_class = 0;
    g_hairAt = g_dressAt = 0;
}
void stop(const char* why, State next) {
    if (g_up) endView(why);
    if (g_armed && !tattoostudio::free()) g_armed = false;
    if (g_armed) pagecall::disarm();
    g_armed = false;
    if (g_up) ws::log("real salon: %s", why);
    g_up = false;
    g_state = next;
}
uint32_t g_before[6] = {};
void counts(uint32_t (&n)[6]) {
    const auto& s = salonpage::g_seen;
    n[0] = s.looks, n[1] = s.unread, n[2] = s.ticks, n[3] = s.salons, n[4] = s.running, n[5] = s.code;
}
void notFound(const char* why) {
    uint32_t n[6];
    counts(n);
    for (int i = 0; i < 6; ++i) n[i] -= g_before[i];
    say("%s: no salon's page: %u looks (%u unreadable), %u in a shop page's tick, %u of them a salon's, %u of those running, %u with other code; hooks %s", why, n[0], n[1], n[2], n[3], n[4], n[5],
        g_armed ? "ours" : tattoostudio::free() ? "NOT on" : "the tattoo side's");
}
void seek() {
    g_up = g_ended = g_armTold = false;
    g_lostAt = g_goneAt = g_armNext = g_hairAt = g_dressAt = g_partAt = 0;
    g_item = g_class = 0;
    g_kind = g_part = viewlogic::kNone;
    g_serial = salonpage::g_seen.serial.load();
    g_now = {};
    g_lostFrames = g_lostTimes = 0;
    counts(g_before);
    g_at = ws::now();
    g_state = kSeek;
}

bool begin(const salonpage::Now& n, const Ped& shown) {
    const float heading = n.heading, x = n.at[0], y = n.at[1], z = n.at[2];
    const char* const why = n.flags & kFreeStanding ? "the mirror at home" : n.flags & kPartner ? "the partner sits there" : n.flags & kNailTable ? "a nail table" : nullptr;
    ws::log("real salon: the page is up, found after %llu ms: scene flags %u, seat %.2f %.2f %.2f, heading %.2f, %s shown: %s", (unsigned long long)(ws::now() - g_at), n.flags,
            double(x), double(y), double(z), double(heading), ws::who(shown).c_str(), why ? (std::string("left alone, ") + why).c_str() : "body hair gets its own view");
    if (why) return false;
    const Vector3 at = ENTITY::GET_ENTITY_COORDS(shown, FALSE);
    handview::beginReal(heading, std::fabs(at.z - z) < 2.f ? z : at.z);
    return true;
}

void watch() {
    const uint64_t now = ws::now();
    arm();
    if (salonpage::take(&g_serial, &g_now)) g_lostAt = 0;
    else {
        if (!g_lostAt) g_lostAt = now, g_lostFrames = 0;
        if (++g_lostFrames > kLostFrames && now - g_lostAt > (g_lostTimes < kLostOften ? kLostMs : kLostLongMs)) {
            if (g_up && !g_ended) ++g_lostTimes, endView("the page is out of sight");
            return say("the page is not ticked now (%s)", g_armed ? "our hooks are on" : tattoostudio::free() ? "our hooks are NOT on" : "the tattoo side's hooks are on");
        }
    }
    const salonpage::Now& n = g_now;
    if (!n.stands()) {
        if (g_up) endView("the page is closing");
        return say("the page runs but does not stand: state %d, menu %s, scene bits %X", n.state, n.menu ? "up" : "-", n.bits);
    }
    const Ped shown = n.copyType == kClone ? pedOf(n.shown) : Ped{};
    if (!ws::exists(shown)) {
        if (!g_goneAt) g_goneAt = now;
        if (now - g_goneAt <= kGoneMs) return;
        if (g_up) endView("no copy of the character on the screen");
        return say("no copy of the character: %s", n.copyType == kClone ? shown.valid() ? "it is not there any more" : "not made yet" : "another object stands in its place");
    }
    g_goneAt = 0;
    if (!g_up || g_ended) {
        if (!begin(n, shown)) return stop("left alone", kWait);
        sayClothes(shown, "at the start");
        g_up = true;
        g_ended = false;
    }
    const uint32_t item = n.item, level = n.level;
    if (item != g_item) {
        g_item = item;
        g_class = classOf(item);
        g_kind = sees(g_class) ? viewlogic::kindOf(g_class) : viewlogic::kNone;
        if (item && g_kind == viewlogic::kNone && g_tilesSaid < kMostTiles) ++g_tilesSaid, say("tile %08X, class %08X: not body hair", item, g_class);
    }

    if (g_kind != viewlogic::kNone) g_hairAt = now;
    const bool between = !g_item && g_part != viewlogic::kNone && now - g_hairAt < kHoldMs && level != kFirstLists[0] && level != kFirstLists[1];
    const Kind part = between ? g_part : g_kind;
    if (part != g_part) {
        static const char* const name[] = {"another section", "", "", "chest hair", "armpit hair", "body hair", "leg hair"};
        ws::log("real salon: %s (tile %08X, class %08X): %s", name[part], g_item, g_class,
                part == viewlogic::kNone ? "the game's own view, the clothes go on again"
                : part != viewlogic::kBelly && part != viewlogic::kLeg ? "tops off" : viewfix::undressesReal() ? "underwear" : "tops off, the pants stay on");
        g_part = part;
        g_partAt = now;
        g_dressAt = now + kDressedMs;
    }
    if (g_dressAt && now >= g_dressAt) {
        sayClothes(shown, g_part == viewlogic::kNone ? "on again" : "for this tile");
        g_dressAt = 0;
    }
    const Ped twin = pedOf(n.twin);
    handview::other(ws::exists(twin) ? twin : pedOf(n.stylist));
    handview::tick(shown, part, item, false, Entity{});
    if (part != viewlogic::kNone && now - g_partAt > 3000 && !handview::on()) say("3 s on this place and our camera is not up (H pressed, somebody in the way, or he does not sit still)");
    feet::tick(shown, viewfix::undressesReal() && (part == viewlogic::kBelly || part == viewlogic::kLeg), true);
}
}

void tick() {
    if (pagecall::inStep()) return;
    const uint64_t now = ws::now();
    if (g_state == kIdle || g_state == kWait) {
        if (!cfg::realSalonViews || now - g_polledAt < kPollMs) return;
        g_polledAt = now;
        if (nativeshop::busy() || homewardrobe::busy() || salon::busy() || tattoopage::busy()) {
            if (g_state == kIdle) ws::detail("real salon: a page of our own is up: nothing to do");
            return void(g_state = kWait);
        }
        if (!tattoostudio::menuUp()) return void(g_state = kIdle);
        if (g_state == kIdle) seek();
        return;
    }
    if (g_armed && !tattoostudio::free()) g_armed = false;
    if (!tattoostudio::menuUp()) {
        if (g_state == kSeek) notFound("the shop screen is gone");
        return stop("the page is gone", kIdle);
    }
    if (g_state == kSeek) {
        if (salonpage::take(&g_serial, &g_now) && g_now.state >= 0) g_state = kOn;
        else if (now - g_at > kSeekMs) return notFound("10 s of a shop screen"), stop("another page", kWait);
        else return arm();
    }
    watch();
}

void onUnload(bool processExit) {
    if (processExit) return;
    g_state = kIdle;
}
}
