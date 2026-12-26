// Wardrobe Studio: the button that takes all tattoos off, on the tattoo page of the game's own studios. All rights reserved.
#include "tattoostudio.h"

#include <algorithm>
#include <atomic>

#include "config.h"
#include "nativeshop.h"
#include "pagecall.h"
#include "salon.h"
#include "salonpage.h"
#include "scriptcode.h"
#include "tattooclear.h"
#include "tattoohide.h"
#include "tattoopage.h"
#include "tattooreplace.h"

namespace tattoostudio {
namespace {
using pagecall::f32;
using pagecall::f64;
using pagecall::typeHash;
constexpr uint64_t kPage = 0xC19206478235119Cull, kScene = 0x88EACB4B30C9799Full, kShown = 0x3B9D58F382012AC7ull;
using salonpage::kTick, salonpage::kTickEnd, salonpage::kTickCode;
constexpr uint32_t kRegistry = 0x9E249A8, kMenu = 0x4CE02008  ;
constexpr uint32_t kPartner = 32, kStudioFlags = 2;
constexpr int kFrames = 96;
constexpr uint64_t kPollMs = 100, kSeekMs = 10000, kOtherMs = 2000, kNoStepMs = 5000;

enum State { kIdle, kSeek, kOn, kWait };
State g_state = kIdle;
uint64_t g_polledAt = 0, g_at = 0, g_stoodAt = 0;
Ped g_who{};
std::atomic<bool> g_run{false};
std::atomic<bool> g_same{false};

std::atomic<uint64_t> g_seenAt{0}, g_stepAt{0}, g_otherAt{0};
std::atomic<uint32_t> g_root{0};
std::atomic<int> g_verdict{0};
std::atomic<bool> g_stands{false}, g_fail{false};
std::atomic<uint32_t> g_focus{0};
std::atomic<uint64_t> g_bodyA{0}, g_bodyB{0};
std::atomic<bool> g_notMine{false};
bool g_hides = false;
pagecall::Found g_page;
uint64_t g_thread = 0;
int g_seenFrame = -9, g_stepFrame = -9;
bool g_prepared = false, g_told = false;

}
bool menuUp() {
    const uint64_t base = reinterpret_cast<uint64_t>(getGameBase()), all = base ? f64(base + kRegistry) : 0;
    const uint32_t n = all ? f32(all + 0x38) : 0;
    const uint64_t buckets = n ? f64(all + 0x40) : 0;
    if (!buckets || (n & (n - 1)) || n > 4096) return false;
    for (uint32_t i = kMenu >> 7, tries = 0; tries < n; ++i, ++tries) {
        const uint64_t b = buckets + 0xD0ull * (i & (n - 1));
        bool end = false;
        for (uint32_t k = 0; k < 16; ++k) {
            const uint8_t mark = pagecall::f8(b + k);
            if (mark == (kMenu & 0x7F) && f32(b + 0x10 + 12 * k) == kMenu) return true;
            end |= mark == 0x80;
        }
        if (end) return false;
    }
    return false;
}
namespace {
pagecall::Found g_salon;

struct Parts {
    uint64_t of[9] = {};
    explicit Parts(uint64_t c) {
        const uint64_t menu = f64(c + 0x78), page = menu ? f64(menu + 0x48) : 0;
        const uint64_t all[9] = {c, menu, page, page ? f64(page + 0x40) : 0, f64(c + 0x70), f64(c + 0x128), f64(c + 0x120), f64(c + 0x150), f64(c + 0x18)};
        std::copy(all, all + 9, of);
    }
    bool has(uint64_t o) const { return o && std::find(of, of + 9, o) != of + 9; }
};

bool look(uint64_t th) {
    const int now = pagecall::frame();
    if (g_seenFrame == now && g_stepFrame == now) return false;
    pagecall::Frame f[kFrames];
    const int n = pagecall::frames(th, f, kFrames);
    if (n < 0) return false;
    for (int i = 0; i < n; ++i) {
        if (f[i].offset < kTick || f[i].offset >= kTickEnd || f32(f[i].program + 0x10) != scriptcode::kShared) continue;
        const uint64_t type = typeHash(f[i].arg0);
        if (type != kPage) {
            if (type) g_otherAt = ws::now();
            salonpage::note(f[i], &g_salon);
            return false;
        }
        if (!scriptcode::isGame(f[i].program, kTickCode)) return g_fail = true, false;
        g_page = {};
        g_page.direct = f[i].arg0;
        g_page.record = kPage;
        g_page.gc = pagecall::gcCount();
        if (g_page.gc == ~0ull) return g_fail = true, false;
        g_thread = th;
        g_root = f32(f64(th + 0x20) + 0x10);
        g_seenFrame = now;
        g_seenAt = ws::now();
        return false;
    }
    if (th != g_thread || now - g_seenFrame > 3 || now < g_seenFrame) return false;
    const uint64_t c = pagecall::object(g_page);
    if (!c) return false;
    const Parts parts(c);
    for (int i = 0; i < n; ++i) {
        if (parts.has(f[i].arg0)) return false;
        if (f[i].arg0 >= 0x10000)
            for (const uint32_t at : {8u, 0x10u, 0x18u, 0x20u})
                if (parts.has(f64(f[i].arg0 + at))) return false;
    }
    return true;
}

int verdict(uint64_t c, uint64_t page, std::string* why) {
    const uint32_t flags = f32(c + 0xFC);
    if (flags & ~kStudioFlags) return *why = flags & kPartner ? "the partner sits in the chair" : "not a studio's page", -1;
    const uint64_t mine = f64(c + 0xA0), dressed = f64(c + 0x138);
    if (!mine || !dressed) return 0;
    if (mine != dressed) return *why = "it is about another character's tattoos", -1;
    if (f64(page + 0x80)) return *why = "the page has a partner", -1;
    return 1;
}
void step(uint64_t th) {
    if (!g_prepared) {
        if (const char* why = pagecall::prepare(th)) {
            if (!g_told) ws::log("tattoo studio: no button: %s", why);
            g_told = g_fail = true;
            return;
        }
        g_prepared = true;
    }
    g_stepFrame = pagecall::frame();
    g_stepAt = ws::now();
    const uint64_t c = pagecall::object(g_page), fsm = c ? f64(c + 0x18) : 0, menu = c ? f64(c + 0x78) : 0, page = menu ? f64(menu + 0x48) : 0,
                   scene = c ? f64(c + 0x128) : 0;
    if (!c) return;
    const bool up = int32_t(f32(c + 0x40)) == -2 && fsm && pagecall::f8(fsm + 0x28) == 3 && typeHash(page) == kShown && typeHash(scene) == kScene &&
                    !(f32(scene + 0x60) & 32  );
    std::string why;
    const int whose = verdict(c, page, &why), v = up ? whose : 0;
    if (v && v != g_verdict) {
        ws::log("tattoo studio: the game's tattoo page is up (place flags %u, store %08X / %08X): %s", f32(c + 0xFC), f32(page + 0x4C), f32(page + 0x50),
                v > 0 ? "the player's own tattoos" : ("no button, " + why).c_str());
        g_verdict = v;
    }
    const bool stands = v > 0 && g_same;
    g_stands = stands;
    if (stands) g_focus = f32(scene + 0x8C);
    if (const uint64_t body = stands ? f64(scene + 0xD8) : 0) g_bodyA = f64(body + 0x50), g_bodyB = f64(body + 0x58);
    if (whose < 0) g_notMine = true;
    if (!g_run) return;
    if ((whose > 0 && g_same) || tattooreplace::takingAll()) tattooreplace::step(th, g_page);
    tattooclear::step(th, g_page, stands);
}

void leave(const char* why) {
    if (!g_hides) return;
    g_hides = false;
    tattoohide::off();
    if (!tattooreplace::takingAll()) tattooreplace::end(why);
}
void stop(const char* why, State next) {
    const bool ran = g_run.exchange(false);
    pagecall::disarm();
    if (g_hides) tattoohide::off();
    g_hides = false;
    if (ran) {
        tattooclear::end();
        tattooreplace::end(why);
    }
    if (ran || g_verdict) ws::log("tattoo studio: %s", why);
    g_state = next;
}
void seek() {
    g_seenAt = g_stepAt = g_otherAt = 0;
    g_root = 0;
    g_verdict = 0;
    g_stands = g_fail = g_run = g_same = g_notMine = false;
    g_focus = 0;
    g_bodyA = g_bodyB = 0;
    g_page = g_salon = {};
    g_thread = 0;
    g_seenFrame = g_stepFrame = -9;
    g_prepared = g_told = false;
    g_at = ws::now();
    g_state = pagecall::arm(&step, 0, &look) ? kSeek : kWait;
}
}

bool free() { return g_state == kIdle || g_state == kWait; }
bool salonSeen(pagecall::Found* page) { return g_state == kSeek && salonpage::take(g_salon, page); }

void tick() {
    if (pagecall::inStep()) return;
    if (g_state == kIdle || g_state == kWait) {
        if (!cfg::tattooReplace || ws::now() - g_polledAt < kPollMs) return;
        g_polledAt = ws::now();
        const bool ours = nativeshop::busy() || salon::busy() || tattoopage::busy();
        if (ours) return void(g_state = kWait);
        if (!menuUp()) return void(g_state = kIdle);
        if (g_state == kIdle) seek();
        return;
    }
    const uint64_t now = ws::now();
    if (now - g_polledAt >= kPollMs) {
        g_polledAt = now;
        if (!menuUp()) return stop("the page is gone", kIdle);
    }
    if (g_state == kSeek) {
        if (g_fail) return ws::log("tattoo studio: no button: the game's script is not as expected"), stop("nothing is done here", kWait);
        if (g_verdict < 0) return stop("the page is left alone", kWait);
        if (g_verdict > 0) {
            g_who = ws::me();
            g_same = true;
            g_stoodAt = now;
            tattooreplace::begin();
            tattooclear::begin(true);
            g_run = true;
            g_state = kOn;
            ws::log("tattoo studio: found after %llu ms, %s", (unsigned long long)(now - g_at), ws::who(g_who).c_str());
            return;
        }
        if (g_seenAt && !g_stepAt && now - g_at > kNoStepMs) {
            ws::log("tattoo studio: no button: the page runs in script %08X and there was no safe moment beside it", g_root.load());
            return stop("nothing is done here", kWait);
        }
        if (!g_seenAt && now - g_at > (g_otherAt ? kOtherMs : kSeekMs)) stop("another shop's page", kWait);
        return;
    }

    const Ped me = ws::me();
    if (g_same && (me.a != g_who.a || me.b != g_who.b)) {
        g_same = false;
        ws::log("tattoo studio: another character now: the button is off");
        leave("another character now");
    }
    if (g_notMine.exchange(false)) leave("somebody else's tattoos now");
    if (g_otherAt > g_seenAt && now - g_seenAt > kOtherMs) return stop("another shop's page has the screen now", kWait);
    const bool stands = g_stands && g_same && g_stepAt && now - g_stepAt < 500;
    if (stands && !g_hides) {
        g_hides = true;
        tattoohide::on();
        tattooreplace::stale();
    }
    const uint32_t focus = stands ? g_focus.load() : 0;
    tattooreplace::tick(focus, stands);
    tattooclear::tick(stands);
    if (g_hides) tattoohide::tick(focus, stands, Ped{g_bodyA, g_bodyB});
}
void onUnload(bool processExit) {
    if (processExit) return;
    g_hides = false;
    if (g_run.exchange(false)) tattooreplace::end("unload");
    g_state = kIdle;
}
}
