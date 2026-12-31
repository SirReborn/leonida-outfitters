// Wardrobe Studio: the game's own barber page, opened at our spot. All rights reserved.

#include "salon.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <cstring>

#include "config.h"
#include "feet.h"
#include "floorhere.h"
#include "mousezoom.h"
#include "handview.h"
#include "pagecall.h"
#include "room.h"
#include "salonpress.h"
#include "salonway.h"
#include "studio.h"
#include "ui.h"
#include "viewfix.h"
#include "third_party/kerosene/spawn.h"

namespace salon {
namespace {
using pagecall::f32;
using pagecall::f64;
using pagecall::f8;

constexpr pagecall::TypeId kBarber{0x2B93, 0x621F871517D46182ull, "barber controller 0x2B93"};

constexpr uint32_t kFnPreload = 0x697C01  , kFnLoaded = 0x21E702  , kFnOpen = 0x8C1CD9  ,
                   kFnRelease = 0x21E6DB  , kFnClose = 0x1F07EC  , kFnBackExit = 0x21E8D0  ;
constexpr uint64_t kCloneHash = 0x79607531A2CA289Cull;
constexpr uint64_t kChairModel = 0xC219AE313022EC1Dull;

constexpr uint32_t kHeader = 0x69294698u  , kStoreLucia = 0x67EE52E1u, kStoreJason = 0x55FFE2D6u;
constexpr uint32_t kNoStylist = 16;
constexpr int kPollFrames = 600, kIdleFrames = 30;
constexpr uint64_t kStartTimeoutMs = 15000, kPageTimeoutMs = 30000  , kCloseTimeoutMs = 10000;

constexpr uint64_t kInAnyVehicle = 0xE2DA35F466854298ull, kRagdoll = 0xA7E3A4AAB81B1688ull, kInAir = 0xB68DFF497791C813ull,
                   kSwimming = 0xED6A4B3D621CD89Cull, kArrested = 0x9C3A7C8B37E7C516ull, kWantedLevel = 0xF6740262543ACD06ull,
                   kCutscene = 0x5729033625EDA6F2ull, kSwitching = 0xAD6886E212DF34E0ull, kGoalSuspended = 0x5BCEDE49ECAADB25ull,
                   kPlayingAnimScene = 0x44F20B4EC549384Full, kItemInfo = 0x4023EC4D016F5443ull, kSetControl = 0x045C4FA1175DA798ull;
constexpr uint64_t kGetEntityModel = 0x6DEF2C9A2589560Cull, kRequestModel = 0x9DB903CF05D701C5ull, kModelLoaded = 0x622A2E49ED7C4747ull,
                   kModelDone = 0xD742B065B5269106ull;
constexpr uint32_t kCtxStoryFlow = 0x21C9DE02u, kCtxGame = 0x621C3BD5u;
constexpr uint64_t kDeadOrDying = 0x7736AFC7CCE82124ull, kUsable = 0x2E7315027B8AAD03ull, kMeleeFight = 0xE152AEA6B1DF64D3ull,
                   kSinceShot = 0x38D4FA96D7A2C93Aull, kInCombat = 0x9959D871B7A60E03ull;
constexpr uint32_t kLookLr = 0xA987235Fu;

enum State : int { kIdle, kMaking, kArmed, kPoll, kOpenStep, kWatch, kCloseAsk, kReleaseAsk, kFinished };
std::atomic<int> g_state{kIdle};
uint64_t g_since = 0;
bool g_male = true;
float g_pos[3] = {}, g_head = 0.f;
float g_at[3] = {};
Object g_chair{};
room::Seat g_seat;
pagecall::Found g_found;
uint64_t g_thread = 0;
bool g_ours = false;
bool g_rescue = false;
constexpr uint64_t kBlackAfterMs = 1000;
uint64_t g_leaving = 0;
bool g_pageSeen = false, g_wasBusy = false, g_sceneGone = false, g_closed = false, g_freed = false;
int g_polls = 0, g_closeTries = 0, g_modelsOpen = 0, g_idleFrames = 0, g_missing = 0;
uint64_t g_upAt = 0, g_seatedAt = 0;
Ped g_clone{};
uint32_t g_item = 0, g_itemClass = 0;
viewlogic::Section g_section;
viewlogic::Kind g_itemKind = viewlogic::kNone;
salonway::Look g_lastLook{};
salonway::Trail g_trail{};
Ped g_opener{};
uint64_t g_mirrorSince = 0;
bool g_again = false;
bool g_marked = false;

using room::kChairVar;
const char* const kOpenVar = "WARDROBESTUDIO_SALON_OPEN";

bool yes(uint64_t v) { return (v & 0xFF) != 0; }
Vector3 vec(float x, float y, float z) { return Vector3{x, y, z, 0.f}; }
void to(int state) { g_since = ws::now(); g_state = state; }
void finish(const char* f, ...) {
    salonpress::end();
    char m[300];
    va_list a;
    va_start(a, f);
    vsnprintf(m, sizeof m, f, a);
    va_end(a);
    ws::log("salon: %s", m);
    to(kFinished);
}

struct Look { int32_t run; int fsm; bool menu, preload; uint64_t scene; uint32_t bits; };
Look look(uint64_t c) {
    Look l{};
    l.run = static_cast<int32_t>(f32(c + 0x40));
    const uint64_t fsm = f64(c + 0x18);
    l.fsm = fsm ? f8(fsm + 0x28) : -1;
    l.menu = f64(c + 0x78) != 0;
    l.preload = f64(c + 0x168) != 0;
    l.scene = f64(c + 0x108);
    l.bits = l.scene ? f32(l.scene + 0x80) : 0;
    return l;
}
bool isChair(const Entity& e);
Ped clonePed(uint64_t scene) {
    Ped p{};
    const uint64_t o = scene ? f64(scene + 0xF8) : 0;
    if (pagecall::typeHash(o) == kCloneHash) p.a = f64(o + 0x50), p.b = f64(o + 0x58);
    return p;
}

Entity chairOf(uint64_t scene) {
    Entity e = g_chair;
    if (!ws::exists(e)) {
        const uint32_t pin = scene ? f32(scene + 0x130) : 0;
        e = pin && ENTITY::IS_MAP_ENTITY_PINNED(pin) ? ENTITY::_GET_PINNED_MAP_ENTITY(pin) : Entity{};
    }
    return isChair(e) ? e : Entity{};
}

void trace(uint64_t c, const Look& l, uint64_t t) {
    salonway::Look n;
    n.run = l.run;
    const uint64_t fsm = f64(c + 0x18), tree = f64(c + 0xE8);
    if (fsm) n.state = f8(fsm + 0x10), n.answer = f8(fsm + 0x28);
    n.flags = f32(c + 0x20);
    n.back = f8(c + 0x90) != 0;
    n.scene = l.scene != 0;
    n.bits = l.bits;
    n.clone = clonePed(l.scene).valid();
    n.app = f64(c + 0x68) != 0;
    n.menu = l.menu;
    n.preload = l.preload;
    n.tree = tree ? int(f32(tree + 0x44) & 0xFF) : -1;
    const Ped me = ws::me();
    if (!g_pageSeen && ws::exists(me)) {
        if (yes(vh::invoke<uint64_t>(kDeadOrDying, me, TRUE))) n.cond |= salonway::kDead;
        if (!yes(vh::invoke<uint64_t>(kUsable, me, 1026))) n.cond |= salonway::kNotUsable;
        if (yes(vh::invoke<uint64_t>(kMeleeFight, me))) n.cond |= salonway::kMelee;
        const float shot = vh::invoke<float>(kSinceShot, me);
        if (shot >= 0.f && shot < 5.f) n.cond |= salonway::kShot;
        if (yes(vh::invoke<uint64_t>(kInCombat, me, Ped{}))) n.cond |= salonway::kCombat;
        if (yes(vh::invoke<uint64_t>(kRagdoll, me))) n.cond |= salonway::kRagdoll;
        if (g_opener.valid() && !(me == g_opener)) n.cond |= salonway::kOtherPed;
    }
    g_trail.see(n, t);
    if (n == g_lastLook) return;
    g_lastLook = n;
    ws::detail("salon: +%llu ms: run %d | state %d, answer %d | flags %X%s | scene %s bits %X, copy %s | stock %s | app %s | menu %s | player: %s", (unsigned long long)t, n.run, n.state,
            n.answer, n.flags, n.back ? " +90" : "", n.scene ? "made" : "-", n.bits, n.clone ? "made" : "-", n.tree < 0 ? "-" : n.tree & 2 ? "being read" : n.tree & 1 ? "read" : "given up",
            n.app ? "up" : "-", n.menu ? "up" : "-", salonway::condText(n.cond).c_str());
}

void release(uint64_t th, uint64_t c) {
    if (!g_ours) return;
    const uint64_t a[1] = {c};
    uint64_t r[4];
    pagecall::call(th, pagecall::shared(), kFnRelease, "salon release func_21E6DB", a, 1, r, 0);
    g_ours = false;
}
void step(uint64_t th) {
    uint64_t r[4] = {};
    const int state = g_state.load();
    if (state == kArmed) {
        if (!g_mirrorSince) {
            if (const char* why = pagecall::prepare(th)) return finish("refused: %s", why);
            g_thread = th;
            const char* why = pagecall::find(kBarber, &g_found);
            if (g_rescue && g_found.index >= 0) return to(g_found.running ? kCloseAsk : kReleaseAsk);
            if (why) return finish("refused: %s", why);
        }
        const uint64_t c = pagecall::object(g_found);
        const Look l = look(c);
        if (!c || l.run != -1) return finish("refused: the game's salon controller is not idle");
        const uint64_t t = ws::now(), waited = g_mirrorSince ? t - g_mirrorSince : 0;
        if (salonway::waitForMirror(l.preload, studio::moved(), waited)) {
            if (!g_mirrorSince) g_mirrorSince = t, ws::log("salon: the home mirror still holds the page: waiting for it to let go");
            return;
        }
        if (g_mirrorSince) ws::log("salon: the home mirror %s after %llu ms", l.preload ? "did NOT let go: opened all the same" : "let go", (unsigned long long)waited);
        g_ours = !l.preload;
        const uint64_t a[4] = {c, 0, 0, 0};
        if (!pagecall::call(th, pagecall::shared(), kFnPreload, "salon preload func_697C01", a, 4, r, 1)) return finish("the preload failed");
        g_polls = 0;
        return to(kPoll);
    }
    if (state != kPoll && state != kOpenStep && state != kCloseAsk && state != kReleaseAsk) return;
    const uint64_t c = pagecall::object(g_found);
    if (!c) return state == kCloseAsk ? to(kWatch) : finish("the game's salon controller is gone");
    const uint64_t one[1] = {c};
    if (state == kPoll) {
        if (!pagecall::call(th, pagecall::shared(), kFnLoaded, "salon loaded? func_21E702", one, 1, r, 1, true)) return finish("the loaded? call failed");
        if (r[0] & 0xFF) return to(kOpenStep);
        if (++g_polls < kPollFrames) return;
        release(th, c);
        return finish("not loaded after %d frames", g_polls);
    }
    if (state == kOpenStep) {

        uint64_t a[14] = {};
        a[0] = c;
        const uint32_t rq[4] = {g_male ? kStoreJason : kStoreLucia, kHeader, 0u, 0u};
        memcpy(a + 1, rq, sizeof rq);
        uint8_t sc[0x50] = {};
        const uint32_t who = g_male ? ws::kJason : ws::kLucia;
        memcpy(sc + 0x00, &g_head, 4);
        memcpy(sc + 0x10, g_at, 12);
        memcpy(sc + 0x30, &who, 4);
        memcpy(sc + 0x38, &kNoStylist, 4);
        memcpy(a + 3, sc, sizeof sc);
        if (!pagecall::call(th, pagecall::shared(), kFnOpen, "salon open func_8C1CD9", a, 14, r, 1)) return finish("the open call failed");
        const uint64_t after = pagecall::object(g_found);
        const uint32_t answer = r[0] ? f32(r[0] + 8) : 0xFFFFFFFFu;
        if (answer == 3 && look(after).run == -1) {
            release(th, after);
            return finish("the page refused to open");
        }
        ws::log("salon: opened for %s, store %08X, preload %s, at %.2f %.2f %.2f", g_male ? "Jason" : "Lucia", rq[0], g_ours ? "ours" : "the game's", double(g_at[0]), double(g_at[1]), double(g_at[2]));
        return to(kWatch);
    }
    if (state == kCloseAsk) {
        ++g_closeTries;
        const bool first = g_closeTries == 1;
        if (!pagecall::call(th, pagecall::shared(), first ? kFnClose : kFnBackExit, first ? "salon close func_1F07EC" : "salon close func_21E8D0 (as Back)", one, 1, r, 0))
            g_closeTries = 3;
        return to(kWatch);
    }
    release(th, c);
    g_closed = true;
    if (!g_rescue) ws::log("salon: way out: %s", g_trail.way().c_str());
    g_again = !g_rescue && salonway::worthAgain(g_pageSeen, g_seatedAt != 0, g_closeTries != 0, g_trail.cond());
    finish(g_pageSeen || g_rescue ? "closed" : "the page ran, but its menu never came");
}

void rememberChair() {
    SetEnvironmentVariableA(kChairVar, g_chair.valid() ? ws::fmt("%llx %llx", (unsigned long long)g_chair.a, (unsigned long long)g_chair.b).c_str() : nullptr);
}
bool isChair(const Entity& e) {
    const uint64_t m = ws::exists(e) ? vh::invoke<uint64_t>(kGetEntityModel, e) : 0;
    return m == kChairModel || m == 0x1F7526F65BF39EC9ull;
}

void removeChair() {
    if (g_seat.on) {
        room::giveBack(&g_seat);
        g_chair = Object{};
        return rememberChair();
    }
    if (!g_chair.valid()) return;
    for (int n = 0; n < 120 && ws::exists(g_chair); ++n) {
        ENTITY::SET_ENTITY_AS_MISSION_ENTITY(g_chair, TRUE, TRUE);
        Entity ref = g_chair;
        OBJECT::DELETE_OBJECT(reinterpret_cast<Any>(&ref));
        if (n > 30 && ws::exists(g_chair)) {
            ref = g_chair;
            ENTITY::DELETE_ENTITY(reinterpret_cast<Any>(&ref));
        }
        if (ws::exists(g_chair)) ui::waitFrame();
    }
    if (ws::exists(g_chair)) {
        ENTITY::SET_ENTITY_VISIBLE(g_chair, FALSE);
        ws::log("salon: the chair could not be taken away: hidden");
    }
    g_chair = Object{};
    rememberChair();
}
void putChair() {
    ENTITY::SET_ENTITY_COORDS_NO_OFFSET(g_chair, vec(g_at[0], g_at[1], g_at[2]), TRUE, TRUE, FALSE, -1.0f);
    ENTITY::SET_ENTITY_HEADING(g_chair, g_head);
}
void readPlace(const Ped& p) {
    const Vector3 c = ENTITY::GET_ENTITY_COORDS(p, FALSE);

    const bool same = std::fabs(c.x - g_pos[0]) + std::fabs(c.y - g_pos[1]) + std::fabs(c.z - g_pos[2]) < 0.05f;
    if (!same) g_at[2] = floorhere::under(p, c, room::inside()).z;
    g_pos[0] = g_at[0] = c.x;
    g_pos[1] = g_at[1] = c.y;
    g_pos[2] = c.z;
    g_head = ENTITY::GET_ENTITY_HEADING(p);
}
void takeSeat() {
    for (int i = 0; i < 3; ++i) g_pos[i] = g_at[i] = g_seat.at[i];
    g_pos[2] += floorrule::kPlaced;
    g_head = g_seat.heading;
    g_chair = g_seat.chair;
    rememberChair();
}
bool makeChair() {
    ++g_modelsOpen;
    bool loaded = false;

    for (int round = 0; round < 2 && !loaded; ++round) {
        const uint64_t since = ws::now();
        while (!loaded && ws::now() - since < 5000) {
            vh::invoke<void>(kRequestModel, kChairModel, FALSE);
            loaded = yes(vh::invoke<uint64_t>(kModelLoaded, kChairModel));
            if (!loaded) WAIT(0);
        }
        if (loaded || round) break;
        ws::log("salon: the model %08X did not load in 5 s: asked again", unsigned(kChairModel & 0xFFFFFFFFu));
        vh::invoke<void>(kModelDone, kChairModel);
        WAIT(250);
    }
    std::string why;
    const bool made = loaded && vspawn::object(kChairModel, vec(g_at[0], g_at[1], g_at[2]), &g_chair, &why) && ws::exists(g_chair);
    vh::invoke<void>(kModelDone, kChairModel);
    --g_modelsOpen;
    if (!made) {
        ws::log("salon: no chair: %s", loaded ? why.c_str() : "its model did not load");
        g_chair = Object{};
        return false;
    }
    rememberChair();
    ENTITY::SET_ENTITY_AS_MISSION_ENTITY(g_chair, TRUE, TRUE);
    ENTITY::FREEZE_ENTITY_POSITION(g_chair, TRUE);
    ENTITY::SET_ENTITY_COLLISION(g_chair, FALSE, FALSE, FALSE);
    ENTITY::SET_ENTITY_VISIBLE(g_chair, TRUE);
    return true;
}

bool start() {
    g_state = kMaking;
    g_found = {};
    g_leaving = 0;
    g_mirrorSince = 0;
    const bool second = g_again;
    g_again = false;
    g_ours = g_rescue = g_pageSeen = g_wasBusy = g_sceneGone = g_closed = g_freed = false;
    g_seatedAt = 0;
    g_closeTries = g_idleFrames = g_missing = 0;
    g_upAt = 0;
    g_clone = Ped{};
    g_item = g_itemClass = 0;
    g_itemKind = viewlogic::kNone;
    g_section = {};
    g_thread = 0;
    g_trail = {};
    g_lastLook = {};
    Ped p = ws::me();
    g_opener = p;
    if (!ws::exists(p)) return g_state = kIdle, false;
    const bool lent = !second && room::lend(room::Place::Barber, p, &g_seat);
    if (lent) takeSeat();
    else room::middle(p), readPlace(p);
    const bool ofSet = !lent && room::chairInSet(room::Place::Barber);
    const bool chair = lent || ofSet || makeChair();
    p = ws::me();
    if (!chair || studio::lost() || !ws::exists(p) || ENTITY::IS_ENTITY_DEAD(p)) {
        removeChair();
        return g_state = kIdle, false;
    }
    if (!lent) {
        readPlace(p);
        if (!ofSet) putChair();
    }
    if (!g_seat.fromSet && !ofSet && INTERIOR::IS_VALID_INTERIOR(INTERIOR::GET_INTERIOR_FROM_ENTITY(p)))
        ws::log("salon: inside a building of the game: its page waits 10 s for that building's own chair, then goes on");
    to(kArmed);
    if (pagecall::arm(&step)) return true;
    ws::log("salon: no script call can be made now");
    removeChair();
    return g_state = kIdle, false;
}
bool pageUp() { return g_pageSeen; }
bool seated() { return g_seatedAt && ws::now() - g_seatedAt > 350; }
bool pageOver() { return g_pageSeen && (g_sceneGone || (g_leaving && ws::now() - g_leaving > kBlackAfterMs)); }
bool again() { return g_again; }
constexpr studio::Page kPage{"salon", "The salon didn't open. Try again.", &start, &salon::busy, &pageUp, &pageOver, &seated, &again};

const char* unsafeNow() {
    const Ped p = ws::me();
    if (!ws::exists(p) || ENTITY::IS_ENTITY_DEAD(p)) return "Not now";
    const std::string who = ws::who(p);
    if (who == "Other") return "The salon is for Jason and Lucia only";
    g_male = who == "Jason";
    if (yes(vh::invoke<uint64_t>(kInAnyVehicle, p, FALSE, FALSE, FALSE))) return "Get out of the vehicle first";
    if (yes(vh::invoke<uint64_t>(kInAir, p)) || yes(vh::invoke<uint64_t>(kRagdoll, p)) || yes(vh::invoke<uint64_t>(kSwimming, p))) return "Stand still on the ground first";
    if (yes(vh::invoke<uint64_t>(kArrested, p, TRUE))) return "Not while you are being arrested";
    if (yes(vh::invoke<uint64_t>(kCutscene))) return "Not during a scene";
    if (yes(vh::invoke<uint64_t>(kSwitching))) return "Not while you change character";
    const int wanted = vh::invoke<int>(kWantedLevel, PLAYER::GET_PLAYER_INDEX());
    if (wanted > 0 && wanted <= 6) return "Lose the police first";
    if (yes(vh::invoke<uint64_t>(kGoalSuspended, kCtxStoryFlow)) || yes(vh::invoke<uint64_t>(kGoalSuspended, kCtxGame))) return "Not during a mission";
    return nullptr;
}
void ask() {
    if (busy()) return;
    const char* why = unsafeNow();
    const char* technical = why ? nullptr : pagecall::refused();
    if (technical) ws::log("salon: refused: %s", technical);
    if (why || technical) return ws::notify("%s", why ? why : kPage.sorry);
    g_again = false;
    studio::visit(kPage);
}

uint32_t classOf(uint32_t item) {
    alignas(16) uint8_t info[0x40] = {};
    uint32_t cls = 0;
    if (item && vh::invoke<bool>(kItemInfo, uint64_t(item), reinterpret_cast<uint64_t>(info), uint64_t(0))) memcpy(&cls, info + 4, 4);
    return cls;
}

int turnTick() {
    static int was = 0;
    static uint64_t since = 0;
    static bool after = false;
    const pagecall::Keys k = pagecall::keys();
    if (k.turn != was) since = ws::now();
    if (k.turn) {
        const float v = float(k.turn) * (ws::now() - since >= 1000 ? 1.f : 0.6f);
        for (const int pad : {0, 2}) vh::invoke<int>(kSetControl, pad, kLookLr, v);
        after = true;
    } else if (was) {
        for (const int pad : {0, 2}) vh::invoke<int>(kSetControl, pad, kLookLr, 0.f);
    }
    if (cfg::turnKeysGuard && (after || (k.standIn && (k.left || k.right))))
        for (const uint32_t a : {0x31DD5833u, 0x3F8D1351u, 0x06C089D4u, 0x5BDBE841u, 0xF431D57Au})
            for (const int pad : {0, 2}) PAD::DISABLE_CONTROL_ACTION(pad, a, FALSE);
    if (!k.turn) after = false;
    was = k.turn;
    return k.turn;
}
void askFor(int state, const char* what) {
    const int before = g_state.load();
    to(state);
    if (pagecall::arm(&step, g_thread)) return;
    ws::log("salon: %s: no script call can be made now", what);
    if (state == kReleaseAsk) return finish("closed; its preload was not given back");
    g_closeTries = 3;
    to(before);
}
void watch() {
    pagecall::disarm();
    const uint64_t c = pagecall::object(g_found), t = ws::now() - g_since;
    if (!c) {
        handview::end("the page's controller is not there");
        feet::tick(g_clone, false, viewfix::undresses());
        pagecall::keysOff();
        salonpress::end();
        if (++g_missing < 120) return;
        g_closed = true;
        g_ours = false;
        return finish("the page's controller is gone from the game's list");
    }
    g_missing = 0;
    const Look l = look(c);
    const Ped me = ws::me();
    if (l.run == -2) g_wasBusy = true;
    trace(c, l, t);
    if (!g_freed && studio::moved() && (l.bits & 9)) {
        g_freed = true;
        g_seatedAt = ws::now();
        if (ws::exists(me)) ENTITY::FREEZE_ENTITY_POSITION(me, FALSE);
        ws::detail("salon: the scene has the player after %llu ms", (unsigned long long)t);
    }
    if (!g_pageSeen && l.run == -2 && l.menu && !g_rescue) {
        g_pageSeen = true;
        g_upAt = ws::now();
        handview::begin(g_head, g_at[2]);
        ws::log("salon: page up after %llu ms", (unsigned long long)t);
    }
    g_sceneGone = g_pageSeen && !l.scene;
    if (const Ped p = clonePed(l.scene); p.valid()) g_clone = p;
    const bool standing = g_pageSeen && l.run == -2 && l.fsm == 3 && l.menu && !(l.bits & 32) && g_closeTries == 0;
    if (standing || !g_pageSeen) g_leaving = 0;
    else if (!g_leaving) g_leaving = ws::now();
    if (standing) {
        const int turn = turnTick();
        mousezoom::tick(!handview::on());
        const uint32_t item = f32(l.scene + 0xAC);
        if (item != g_item) {
            g_item = item;
            const uint32_t cls = classOf(item);
            g_itemClass = cls;
            const viewlogic::Kind kind = viewlogic::kindOf(cls);
            static const char* const name[] = {"for the face", "a nail style", "a toenail style", "chest hair", "armpit hair", "body hair", "leg hair"};
            if (kind != g_itemKind) ws::detail("salon: tile %08X, class %08X: %s", item, cls, name[kind]);
            g_itemKind = kind;
        }
        const viewlogic::Kind part = g_section.see(g_itemKind, g_itemKind == viewlogic::kNone && g_itemClass != 0, f32(l.scene + 0xA4), ws::now());
        handview::tick(ws::exists(g_clone) ? g_clone : me, part, item, turn != 0, part == viewlogic::kHand ? chairOf(l.scene) : Entity{});
    } else {

        if (!g_leaving || ui::faded() || g_sceneGone || g_closeTries || ws::now() - g_leaving > 2500) handview::end("the page is closing");
        pagecall::keysOff();
    }
    salonpress::tick(g_found, standing, me, g_clone, g_item, g_itemClass);

    const bool byPage = viewfix::undresses();
    feet::tick(g_clone, viewlogic::shoesOff(standing ? g_itemKind : viewlogic::kNone, byPage) || (!byPage && viewlogic::shoesOff(handview::shown(), false)), byPage);
    g_idleFrames = l.run == -1 ? g_idleFrames + 1 : 0;
    if (g_idleFrames >= kIdleFrames && (g_wasBusy || t > 3000)) {
        g_closed = true;
        return askFor(kReleaseAsk, "release");
    }
    const bool dead = ws::exists(me) && ENTITY::IS_ENTITY_DEAD(me);
    if (g_closeTries == 0 && l.run == -2 && (dead || (!g_pageSeen && t > kPageTimeoutMs))) {
        ws::log("salon: %s: closing the page", dead ? "the player died" : "no menu after 30 s");
        askFor(kCloseAsk, "close");
    } else if ((g_closeTries == 1 || g_closeTries == 2) && t > kCloseTimeoutMs) {
        if (g_closeTries == 1) return askFor(kCloseAsk, "close as Back does");
        g_closeTries = 3;
        ws::log("salon: the page is still running: it has to be closed with Back");
    }
}

void tidy() {
    const Ped p = ws::me();
    if (g_closed && ws::exists(p)) {
        for (int n = 0; n < 480 && !studio::lost() && ws::exists(p) && !ENTITY::IS_ENTITY_DEAD(p) && yes(vh::invoke<uint64_t>(kPlayingAnimScene, p, 31, Ped{})); ++n) ui::waitFrame();
        if (!g_rescue && !studio::moved() && !studio::lost() && ws::exists(p) && !ENTITY::IS_ENTITY_DEAD(p) && p == ws::me()) {
            const Vector3 at = ENTITY::GET_ENTITY_COORDS(p, FALSE);
            const float d = std::hypot(at.x - g_pos[0], at.y - g_pos[1], at.z - g_pos[2]);
            if (d > 0.3f && d < 20.f) {
                ENTITY::SET_ENTITY_COORDS_NO_OFFSET(p, vec(g_pos[0], g_pos[1], g_pos[2]), TRUE, TRUE, FALSE, -1.0f);
                ENTITY::SET_ENTITY_HEADING(p, g_head);
            }
        }
    }
    removeChair();
}
void leftOver(const char* when) {
    char v[8] = {};
    std::string s;
    if (handview::on()) s += " camera";
    if (GetEnvironmentVariableA(kChairVar, v, sizeof v)) s += " chair";
    if (ws::exists(g_clone) && !(g_clone == ws::me())) s += " the page's ped";
    if (g_modelsOpen) s += " model request";
    if (g_ours) s += " preload";
    ws::log("salon: left over (%s):%s", when, s.empty() ? " nothing" : s.c_str());
}
void done(const char* when) {
    SetEnvironmentVariableA(kOpenVar, nullptr);
    g_marked = false;
    leftOver(when);
    g_ours = g_rescue = false;
    g_clone = Ped{};
    g_state = kIdle;
}
}

bool busy() { return g_state.load() != kIdle; }
void open() { ask(); }

void load() {
    handview::load();
    char v[80] = {};
    unsigned long long a = 0, b = 0;
    if (GetEnvironmentVariableA(kChairVar, v, sizeof v) && sscanf_s(v, "%llx %llx", &a, &b) == 2) {
        g_chair.a = a, g_chair.b = b;
        if (!isChair(g_chair)) g_chair = Object{};
    }
    char o[8] = {};
    if (GetEnvironmentVariableA(kOpenVar, o, sizeof o)) {
        ws::log("salon: the plugin was loaded again with the page open: it is being closed");
        g_rescue = g_freed = g_marked = true;
        g_ours = o[0] == '1';
        studio::adopt(kPage);
        to(kArmed);
        if (pagecall::arm(&step)) return;
        done("no script call could be made; close the page with Back");
    }
    removeChair();
    rememberChair();
}

void tick() {
    const int st = g_state.load();
    if (st == kIdle || st == kMaking || pagecall::inStep()) return;
    if (studio::lost()) {
        handview::end("the world is going away");
        feet::drop("the world is going away");
        pagecall::keysOff();
        pagecall::disarm();
        g_ours = false;
        removeChair();
        return done("the world went away");
    }
    if (st == kWatch) {
        if (!g_marked) SetEnvironmentVariableA(kOpenVar, g_ours ? "1" : "0");
        g_marked = true;
        return watch();
    }
    if (st == kFinished) {
        handview::end("the page has ended");
        feet::drop("the page has ended");
        pagecall::keysOff();
        pagecall::disarm();
        tidy();
        return done("after the page");
    }
    int expect = st;
    const uint64_t t = ws::now() - g_since;
    if (st == kCloseAsk) {
        if (t > kStartTimeoutMs && g_state.compare_exchange_strong(expect, kWatch)) g_since = ws::now();
        return;
    }
    if (t > (st == kPoll ? 60000 : kStartTimeoutMs) && g_state.compare_exchange_strong(expect, kFinished)) ws::log("salon: no call of the story's script in time (state %d)", st);
}

Tile tile() { return g_state != kIdle && g_pageSeen && !g_leaving && !g_closed ? Tile{g_item, g_itemClass} : Tile{}; }
void onUnload(bool processExit) {
    if (processExit) return;
    g_state = kIdle;
}
}
