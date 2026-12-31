// Wardrobe Studio: the changing rooms of our own store. All rights reserved.

#include "homewardrobe.h"

#include <atomic>
#include <cmath>
#include <cstring>

#include "autoadd.h"
#include "homewardroberule.h"
#include "pagecall.h"
#include "scriptcode.h"

namespace homewardrobe {
namespace {
using pagecall::f32;
using pagecall::f64;
using pagecall::f8;
constexpr pagecall::TypeId kW{0x1BFF, 0x3EDA3A7ABD0045D0ull, "shared wardrobe controller 0x1BFF"};
constexpr uint32_t kFnPreload = 0x65CCB5, kFnLoaded = 0x167CFD, kFnOpen = 0x167C57, kFnRelease = 0x167CD6, kFnStop = 0x167D1E, kFnTick = 0x05B0F7, kFnTickEnd = 0x05B29E;
constexpr uint64_t kZero = 0x200000000ull;
constexpr uint32_t kPoint = 0x2E2FE61Du;
constexpr int kStill = 60, kPolls = 300, kIdleFrames = 30, kFrames = 96;

enum Phase { kIdle, kFind, kPoll, kOpen, kRun, kEnded, kFault, kGive, kGiven };
std::atomic<int> g_phase{kIdle};
std::atomic<bool> g_up{false}, g_leaving{false}, g_stop{false}, g_gameTicks{false};
pagecall::Found g_w;
bool g_prepared = false, g_ours = false;
Stopper g_stopper;
int g_polls = 0, g_frames = 0, g_idle = 0, g_ticker = 0, g_still = 0, g_lost = 0;
int g_stepFrame = -9, g_moved = 0;
uint64_t g_phaseAt = 0, g_openAt = 0, g_pressed = 0, g_idleAt = 0;
float g_pos[3] = {}, g_head = 0.f;
uint32_t g_who = 0;
uint64_t g_listAt = 0;

struct Snap {
    uint32_t f20 = 0;
    int32_t f40 = 0;
    int fsm = -1;
    uint32_t parts = 0;
    bool operator==(const Snap&) const = default;
    bool idle() const { return f40 == -1 && (fsm == 0 || fsm == 255) && !(f20 & 1) && !(parts & (1 | 16)); }
};
Snap g_seen, g_first;

scriptcode::Patch g_pace{0x6B1BE9, 4, {0x55, 0xF1, 0xA7, 0xB6}};
constexpr uint8_t kPace[4] = {scriptcode::operand(uint8_t(4000 & 0xFF), 0), scriptcode::operand(uint8_t(4000 >> 8), 1), scriptcode::operand(0, 2), scriptcode::operand(0, 3)};
static_assert(scriptcode::operand(uint8_t(400 & 0xFF), 0) == 0x55 && scriptcode::operand(uint8_t(400 >> 8), 1) == 0xF1 && scriptcode::operand(0, 2) == 0xA7 && scriptcode::operand(0, 3) == 0xB6);
void pace(bool fast) {
    const uint64_t program = scriptcode::shared();
    if (!program) return;
    if (fast) {
        const bool in = scriptcode::put(program, g_pace, kPace);
        ws::log("changing room: the list of clothes is read %s", in ? "ten times faster until the page stands" : "at the game's pace (its number is not as expected, left alone)");
    } else if (g_pace.on) {
        const bool back = scriptcode::restoreOurs(program, g_pace);
        if (!back) ws::log("changing room: the game's own pace could not be put back");
    }
}
Snap snap(uint64_t w) {
    Snap s;
    s.f20 = f32(w + 0x20);
    s.f40 = static_cast<int32_t>(f32(w + 0x40));
    const uint64_t fsm = f64(w + 0x18);
    if (fsm) s.fsm = f8(fsm + 0x28);
    const uint32_t at[6] = {0x68, 0x70, 0x78, 0x128, 0x130, 0x148};
    for (int i = 0; i < 6; ++i)
        if (f64(w + at[i])) s.parts |= 1u << i;
    return s;
}
unsigned long long since(uint64_t t) { return t ? ws::now() - t : 0; }
void say(const char* tag, const Snap& s) {
    ws::log("changing room: wardrobe %s: state %d, +0x20 %X, +0x40 %d, screen %d menu %d files %d scene %d loader %d (frame %d, %llu ms after the open)", tag, s.fsm, s.f20, s.f40,
            s.parts & 1, (s.parts >> 2) & 1, (s.parts >> 3) & 1, (s.parts >> 4) & 1, (s.parts >> 5) & 1, g_frames, since(g_openAt));
}
void to(Phase p) { g_phaseAt = ws::now(), g_phase = p; }
void fault(const char* why) {
    ws::log("changing room: the game's wardrobe: %s (%llu ms after the press)", why, since(g_pressed));
    to(kFault);
}
bool call(uint64_t th, uint32_t fn, const char* what, const uint64_t* a, uint32_t n, uint64_t* r, uint32_t rn, bool quiet = false) {
    return pagecall::call(th, pagecall::shared(), fn, what, a, n, r, rn, quiet);
}
bool preload(uint64_t th, uint64_t w) {
    const uint64_t a[2] = {w, kZero};
    uint64_t r[4];
    g_ours = true;
    return call(th, kFnPreload, "wardrobe files func_65CCB5", a, 2, r, 1);
}

bool look(uint64_t th) {
    if (g_stepFrame == pagecall::frame()) return false;
    const uint64_t w = g_w.index >= 0 ? pagecall::object(g_w) : 0;
    if (!w) return true;
    pagecall::Frame f[kFrames];
    const int n = pagecall::frames(th, f, kFrames);
    if (n < 0) return false;
    for (int i = 0; i < n; ++i) {
        if (f[i].arg0 != w) continue;
        if (f[i].offset >= kFnTick && f[i].offset < kFnTickEnd && f32(f[i].program + 0x10) == scriptcode::kShared) g_gameTicks = true;
        return false;
    }
    return true;
}
void run(uint64_t th, uint64_t w) {
    ++g_frames;
    Snap s = snap(w);
    if (!g_ticker) {
        if (g_gameTicks || !(s == g_first)) {
            g_ticker = 1;
            ws::log("changing room: THE GAME TICKS the wardrobe by itself (%s, frame %d)", g_gameTicks ? "its tick was seen" : "its state moved", g_frames);
        } else if (++g_still >= kStill) {
            g_ticker = 2;
            ws::log("changing room: NOBODY TICKS the wardrobe: no change in %d frames, we do it from now on", g_still);
        }
    }
    if (g_ticker == 2) {
        if (g_gameTicks) {
            g_ticker = 1;
            ws::log("changing room: the game's own tick was seen after all: ours stops (frame %d)", g_frames);
        } else {
            uint64_t r[4];
            if (!call(th, kFnTick, "wardrobe tick func_05B0F7", &w, 1, r, 1, true)) return fault("a tick failed");
            if (!(w = pagecall::object(g_w))) return;
            s = snap(w);
        }
    }
    if (!(s == g_seen)) say("changed", s), g_seen = s;
    if (const uint64_t list = g_listAt ? 0 : f64(w + 0x148); list && (f32(list + 0x44) & 1)) {
        g_listAt = ws::now();
        ws::log("changing room: the list of clothes is through after %d frames, %llu ms after the open", g_frames, since(g_openAt));
    }
    if (!g_up && s.f40 == -2 && s.fsm == 3) {
        g_up = true;
        ws::log("changing room: WARDROBE UP after %d frames, %llu ms after its open, %llu ms after the press", g_frames, since(g_openAt), since(g_pressed));
    }
    if (g_stop && g_stopper.call(s.f20, s.idle(), ws::now())) {
        uint64_t r[4];
        ws::log("changing room: the wardrobe is told to stop (call %d, +0x20 %X)", g_stopper.calls(), s.f20);
        if (!call(th, kFnStop, "wardrobe stop func_167D1E", &w, 1, r, 0)) return fault("the stop failed");
        return;
    }
    if (!g_stop && s.f40 == -2 && !(s.parts & 8) && g_lost < 5) {
        ++g_lost;
        ws::log("changing room: the wardrobe's files were given back by the game while it runs: asked for again");
        if (!preload(th, w)) return fault("the files could not be asked for again");
        return;
    }
    if (!s.idle()) return void(g_idle = 0);
    if (++g_idle == 1) {
        g_idleAt = ws::now();
        g_leaving = true;
        ws::log("changing room: wardrobe idle after %d frames", g_frames);
    }
    if (g_idle < kIdleFrames) return;
    ws::log("changing room: wardrobe over, %d idle frames took %llu ms, its files are still held", kIdleFrames, since(g_idleAt));
    if (g_up) to(kEnded);
    else fault("it ended before its page came");
}
void step(uint64_t th) {
    g_stepFrame = pagecall::frame();
    const int phase = g_phase;
    if (phase == kIdle || phase == kEnded || phase == kFault || phase == kGiven) return;
    if (!g_prepared) {
        if (const char* why = pagecall::prepare(th)) {
            if (phase == kGive) to(kGiven);
            return phase == kGive ? ws::log("changing room: nothing given back: %s", why) : fault(why);
        }
        g_prepared = true;
    }
    uint64_t w = pagecall::object(g_w), r[4];
    if (phase == kGive) {
        bool mine = false;
        if (g_ours && w && f64(w + 0x128) && snap(w).idle()) mine = call(th, kFnRelease, "wardrobe release func_167CD6", &w, 1, r, 0);
        ws::log("changing room: files given back: %s", mine ? "yes" : g_ours ? "no (not idle, or gone already)" : "not ours");
        g_ours = false;
        return to(kGiven);
    }
    if (phase == kFind || !w) {
        pagecall::Found f;
        const char* why = pagecall::find(kW, &f);
        const bool runs = phase == kRun && f.index >= 0;
        if (why && !runs) return fault(why);
        g_w = f;
        if (!(w = pagecall::object(g_w))) return fault("it is not in its place");
        if (runs) return ws::log("changing room: the wardrobe was found again");
        if (phase != kFind) return;
    }
    if (g_stop && phase != kRun) return fault("stopped before its open");
    const Snap s = snap(w);
    switch (phase) {
    case kFind:
        say("before", s);
        if (!s.idle()) return fault("it is not idle: left alone");
        g_polls = 0;
        return to(kPoll);
    case kPoll:
        if (!(s.parts & 8)) {
            if (!preload(th, w)) return fault("the preload failed");
            return;
        }
        ++g_polls;
        if (!call(th, kFnLoaded, "wardrobe loaded? func_167CFD", &w, 1, r, 1, g_polls > 1)) return fault("loaded? failed");
        if ((r[0] & 0xFF) != 1) return g_polls >= kPolls ? fault("its files did not come") : void();
        ws::log("changing room: wardrobe files ready after %d frame(s), %llu ms", g_polls, since(g_phaseAt));
        return to(kOpen);
    case kOpen: {
        if (!s.idle()) return fault("it is not idle any more: left alone");
        uint32_t c[12] = {};
        memcpy(&c[0], &g_pos[0], 4);
        memcpy(&c[1], &g_pos[1], 4);
        memcpy(&c[2], &g_pos[2], 4);
        memcpy(&c[4], &g_head, 4);
        c[6] = g_who;
        c[8] = kPoint;
        uint64_t a[9] = {w, kZero};
        memcpy(a + 2, c, sizeof c);
        if (!call(th, kFnOpen, "WARDROBE OPEN func_167C57", a, 9, r, 1)) return fault("the open failed");
        g_openAt = ws::now();
        g_frames = g_idle = g_still = g_ticker = g_lost = 0;
        g_gameTicks = false;
        if (!(w = pagecall::object(g_w))) return to(kRun);
        g_first = g_seen = snap(w);
        say("opened", g_first);
        if (!(g_first.f20 & 1) && g_first.f40 != -2) return fault("the open did not start it (pause menu or map still there?)");
        return to(kRun);
    }
    case kRun: return run(th, w);
    }
}

Visit g_visit;
Reason g_reason;
Ped g_visitor{};
Vector3 g_stood{};
const char* g_why = nullptr;
uint64_t g_afterAt = 0;
constexpr uint64_t kAfterMs = 2500, kGoal = 0x5BCEDE49ECAADB25ull, kWantedLevel = 0xF6740262543ACD06ull, kGameplayCam = 0xB7CB1BED799F158Eull, kFadedOut = 0x20D007B80AB8D37Full;
constexpr int kStoryFlow = int(0x21C9DE02u);
Now playerNow(const Ped& me) {
    Now n;
    n.same = ws::exists(me) && me == g_visitor;
    if (!n.same) return n;
    n.dead = ENTITY::IS_ENTITY_DEAD(me);
    n.arrested = TASK::IS_PED_BEING_ARRESTED(me) != 0;
    n.switching = STREAMING::IS_PLAYER_SWITCH_IN_PROGRESS();
    n.mission = vh::invoke<bool>(kGoal, kStoryFlow);
    if (g_up) return n;
    n.wanted = vh::invoke<int>(kWantedLevel, PLAYER::GET_PLAYER_INDEX()) > 0;
    n.fight = PED::IS_PED_IN_MELEE_COMBAT(me) || PED::IS_PED_SHOOTING(me);
    n.vehicle = PED::IS_PED_IN_ANY_VEHICLE(me, FALSE, FALSE, TRUE);
    const Vector3 c = ENTITY::GET_ENTITY_COORDS(me, FALSE);
    n.gone = std::hypot(c.x - g_stood.x, c.y - g_stood.y);
    return n;
}

void lookAfter() {
    if (!g_afterAt || ws::now() < g_afterAt) return;
    g_afterAt = 0;
    const Ped me = ws::me();
    const bool there = ws::exists(me), black = vh::invoke<bool>(kFadedOut), cam = vh::invoke<bool>(kGameplayCam);
    ws::log("changing room: afterwards: %s; picture %s, camera %s, player %s", there && !black && cam ? "all normal" : "NOT NORMAL", black ? "BLACK" : "there", cam ? "the ordinary one" : "NOT the ordinary one",
            !there ? "not there" : ENTITY::IS_ENTITY_DEAD(me) ? "dead" : "there");
}
bool armStep(Phase p) {
    g_prepared = false;
    g_stopper.clear();
    g_up = g_leaving = g_stop = g_gameTicks = false;
    g_stepFrame = -9;
    to(p);
    if (pagecall::arm(&step, 0, &look)) return true;
    to(p == kGive ? kGiven : kFault);
    return false;
}
Visit::Page page() {
    switch (g_phase.load()) {
    case kFind: case kPoll: case kOpen: return Visit::Opening;
    case kRun: return g_leaving ? Visit::Leaving : g_up ? Visit::Stands : Visit::Opening;
    case kEnded: return Visit::Done;
    default: return Visit::Failed;
    }
}
}

bool busy() { return g_visit.on(); }

bool open(const float at[3], float heading) {
    if (g_visit.on() || pagecall::inStep()) return false;
    if (const char* why = pagecall::refused()) return ws::log("changing room: refused: %s", why), false;
    if (autoadd::running()) return ws::notify("The wardrobe opens after adding (%d %%)", autoadd::percent()), false;
    memcpy(g_pos, at, sizeof g_pos);
    g_head = heading;
    g_visitor = ws::me();
    g_stood = ENTITY::GET_ENTITY_COORDS(g_visitor, FALSE);
    g_reason.clear();
    g_why = nullptr;
    g_afterAt = 0;
    g_who = ws::who(g_visitor) == "Jason" ? ws::kJason : ws::kLucia;
    g_w = {};
    g_ours = false;
    g_pressed = ws::now();
    g_openAt = 0;
    g_frames = 0;
    if (!armStep(kFind)) return g_phase = kIdle, false;
    pace(true);
    g_listAt = 0;
    ws::log("changing room: pressed, at %.2f %.2f %.2f, %s", at[0], at[1], at[2], ws::who(g_visitor).c_str());
    g_visit.begin(g_pressed);
    return true;
}

void tick() {
    if (pagecall::inStep()) return;
    if (!g_visit.on()) return lookAfter();
    const bool failed = g_phase == kFault && !g_why;
    if (g_pace.on && (g_up || g_stop || failed)) pace(false);
    const char* why = g_phase == kGive || g_phase == kGiven ? nullptr : g_reason.look(playerNow(ws::me()), g_up, ws::now());

    switch (g_visit.step(ws::now(), page(), !why, g_ours, g_phase == kGiven)) {
    case Visit::Nothing: return;
    case Visit::Stop:
        ws::log("changing room: %s: the wardrobe is asked to end (%s, %llu ms after the press)", why ? why : "it does not come up", g_up ? "it stood" : "it was not up yet", since(g_pressed));
        g_why = why;
        g_stop = true;
        return;
    case Visit::GiveBack:
        if (failed) ws::notify("The wardrobe can't open right now");
        pagecall::disarm();
        armStep(kGive);
        return;
    case Visit::GiveUp:
        ws::log("changing room: the wardrobe DOES NOT END (stop called %d times, last state %d, +0x20 %X, +0x40 %d): it is the game's again", g_stopper.calls(), g_seen.fsm, g_seen.f20, g_seen.f40);
        break;
    case Visit::Over:
        if (failed) ws::notify("The wardrobe can't open right now");
        break;
    }
    pace(false);
    pagecall::disarm();
    g_phase = kIdle;
    g_afterAt = ws::now() + kAfterMs;
    ws::log("changing room: over, %llu ms after the press", since(g_pressed));
}
}
