// The page of a real salon is the page our own salon opens (salon.cpp), but the game makes it, keeps it and ticks it. All rights reserved.
#include "realsalon.h"

#include <cmath>
#include <algorithm>
#include <cstring>
#include <string>
#include <vector>

#include "bodyhide.h"
#include "config.h"
#include "feet.h"
#include "handview.h"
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
using pagecall::f64;
using viewlogic::Kind;
constexpr uint32_t kNailTable = 2, kPartner = 64, kFreeStanding = 512;
constexpr uint32_t kFirstLists[2] = {0x08C06145u, 0x24D62CE7u};
constexpr uint64_t kClone = 0x79607531A2CA289Cull;
constexpr uint64_t kItemInfo = 0x4023EC4D016F5443ull;
constexpr uint64_t kPollMs = 100, kOwnLookMs = 300  , kSeekMs = 10000, kLostMs = 500, kHoldMs = 500, kDressedMs = 1000;
constexpr int kFrames = 96;

enum State { kIdle, kSeek, kOn, kWait };
State g_state = kIdle;
bool g_armed = false, g_up = false, g_ended = false, g_armTold = false;
uint64_t g_polledAt = 0, g_at = 0, g_lostAt = 0, g_armNext = 0, g_hairAt = 0, g_dressAt = 0;
pagecall::Found g_page;
uint32_t g_item = 0, g_class = 0;
Kind g_kind = viewlogic::kNone, g_part = viewlogic::kNone;
int g_collected = 0;

pagecall::Found g_seen;
bool look(uint64_t th) {
    if (pagecall::object(g_seen)) return false;
    pagecall::Frame f[kFrames];
    const int n = pagecall::frames(th, f, kFrames);
    for (int i = 0; i < n; ++i)
        if (f[i].offset >= salonpage::kTick && f[i].offset < salonpage::kTickEnd && f32(f[i].program + 0x10) == scriptcode::kShared) return salonpage::note(f[i], &g_seen), false;
    return false;
}
void noStep(uint64_t) {}
bool seen(pagecall::Found* p) {
    return g_armed ? salonpage::take(g_seen, p) : tattoostudio::salonSeen(p);
}
void arm() {
    if (g_armed || !tattoostudio::free() || ws::now() < g_armNext || ws::now() - g_at <= kOwnLookMs) return;
    g_seen = g_page;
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
Ped pedAt(uint64_t at) {
    Ped p{};
    p.a = f64(at), p.b = f64(at + 8);
    return p;
}
float number(uint64_t at) {
    const uint32_t v = f32(at);
    float r;
    memcpy(&r, &v, 4);
    return r;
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
    if (g_up) ws::log("real salon: %s (its place was asked for again %d time(s))", why, g_collected);
    g_up = false;
    g_state = next;
}
void seek() {
    g_page = g_seen = {};
    g_up = g_ended = g_armTold = false;
    g_lostAt = g_armNext = g_hairAt = g_dressAt = 0;
    g_item = g_class = 0;
    g_kind = g_part = viewlogic::kNone;
    g_collected = 0;
    g_at = ws::now();
    g_state = kSeek;
}

struct Now { uint64_t scene; uint32_t flags; bool stands; };
Now read(uint64_t c) {
    Now n{};
    n.scene = f64(c + 0x108);
    n.flags = f32(n.scene + 0x50);
    const uint64_t fsm = f64(c + 0x18);
    n.stands = salonpage::runs(c) && fsm && pagecall::f8(fsm + 0x28) == 3 && f64(c + 0x78) && !(f32(n.scene + 0x80) & 32  );
    return n;
}

bool begin(const Now& n, const Ped& shown) {
    const float heading = number(n.scene + 0x18), x = number(n.scene + 0x28), y = number(n.scene + 0x2C), z = number(n.scene + 0x30);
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
    if (!pagecall::object(g_page)) {
        pagecall::Found p;
        if (seen(&p)) g_page = p, ++g_collected;
    }
    const uint64_t c = pagecall::object(g_page);
    const Now n = c ? read(c) : Now{};
    if (c && !n.stands) {
        if (g_up) endView("the page is closing");
        return;
    }
    const uint64_t copy = f64(n.scene + 0xF8);
    const Ped shown = pagecall::typeHash(copy) == kClone ? pedAt(copy + 0x50) : Ped{};
    if (!ws::exists(shown)) {
        if (!g_lostAt) g_lostAt = now;
        if (now - g_lostAt > kLostMs && g_up) endView(c ? "no copy of the character on the screen" : "the page is out of sight");
        return;
    }
    g_lostAt = 0;
    if (!g_up || g_ended) {
        if (!begin(n, shown)) return stop("left alone", kWait);
        sayClothes(shown, "at the start");
        g_up = true;
        g_ended = false;
    }
    const uint32_t item = f32(n.scene + 0xAC), level = f32(n.scene + 0xA4);
    if (item != g_item) {
        g_item = item;
        g_class = classOf(item);
        g_kind = sees(g_class) ? viewlogic::kindOf(g_class) : viewlogic::kNone;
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
        g_dressAt = now + kDressedMs;
    }
    if (g_dressAt && now >= g_dressAt) {
        sayClothes(shown, g_part == viewlogic::kNone ? "on again" : "for this tile");
        g_dressAt = 0;
    }
    const uint64_t stylist = f64(n.scene + 0x100);
    const Ped twin = stylist ? pedAt(stylist + 0x30) : Ped{};
    handview::other(ws::exists(twin) ? twin : stylist ? pedAt(stylist + 0x20) : Ped{});
    handview::tick(shown, part, item, false, Entity{});
    feet::tick(shown, viewfix::undressesReal() && (part == viewlogic::kBelly || part == viewlogic::kLeg), true);
}
}

void tick() {
    if (pagecall::inStep()) return;
    const uint64_t now = ws::now();
    if (g_state == kIdle || g_state == kWait) {
        if (!cfg::realSalonViews || now - g_polledAt < kPollMs) return;
        g_polledAt = now;
        if (nativeshop::busy() || salon::busy() || tattoopage::busy()) return void(g_state = kWait);
        if (!tattoostudio::menuUp()) return void(g_state = kIdle);
        if (g_state == kIdle) seek();
        return;
    }
    if (g_armed && !tattoostudio::free()) g_armed = false;
    if (!tattoostudio::menuUp()) return stop("the page is gone", kIdle);
    if (g_state == kSeek) {
        if (seen(&g_page)) g_state = kOn;
        else if (now - g_at > kSeekMs) return stop("another page", kWait);
        else arm();
        if (g_state != kOn) return;
    }
    watch();
}

void onUnload(bool processExit) {
    if (processExit) return;
    g_state = kIdle;
}
}
