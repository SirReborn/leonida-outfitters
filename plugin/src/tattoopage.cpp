// Wardrobe Studio: the game's own tattoo studio page, opened at our spot. All rights reserved.

#include "tattoopage.h"
#include "ui.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <cstring>

#include "config.h"
#include "floorhere.h"
#include "pagecall.h"
#include "room.h"
#include "studio.h"
#include "mousezoom.h"
#include "tattoofree.h"
#include "tattooreplace.h"
#include "tattoohide.h"
#include "tattooclear.h"
#include "shotfix.h"
#include "third_party/kerosene/spawn.h"

namespace tattoopage {
namespace {
using pagecall::f32;
using pagecall::f64;
using pagecall::f8;

constexpr pagecall::TypeId kWardrobe{0x1BFF, 0x3EDA3A7ABD0045D0ull, "wardrobe controller 0x1BFF"};
constexpr pagecall::TypeId kTattoo{0x5680, 0xC19206478235119Cull, "tattoo controller 0x5680"};

constexpr uint32_t kFnFactory = 0x7AE724  , kFnPreload = 0x4657AE  , kFnLoaded = 0x465912  , kFnOpen = 0x4656E4  ,
                   kFnRelease = 0x4658EB  , kFnTick = 0x05B0F7  , kFnClose = 0x1F07EC  , kFnBackExit = 0x465A42  ,
                   kFnSceneEnd = 0x97AF5F  ;
constexpr uint32_t kFnListAdd = 0x022111;
constexpr uint64_t kSceneHash = 0x88EACB4B30C9799Full;
constexpr uint64_t kChairModel = 0x5DF4C3E5E248593Eull;
constexpr uint64_t kStoolModel = 0x655DF4512E92C0A5ull;

constexpr uint32_t kArea = 0x524FDB02u, kStoreJason = 0xFC297A77u, kStoreLucia = 0x1C9FAF85u;
constexpr uint32_t kNoClerk = 16;
constexpr int kPollFrames = 600, kIdleFrames = 30, kMakeTries = 5;
constexpr uint64_t kStartTimeoutMs = 15000, kPollTimeoutMs = 30000, kPageTimeoutMs = 30000  ,
                   kCloseTimeoutMs = 15000  ;
constexpr int kStallFrames = 1800;

constexpr uint64_t kInAnyVehicle = 0xE2DA35F466854298ull, kRagdoll = 0xA7E3A4AAB81B1688ull, kInAir = 0xB68DFF497791C813ull,
                   kSwimming = 0xED6A4B3D621CD89Cull, kArrested = 0x9C3A7C8B37E7C516ull, kWantedLevel = 0xF6740262543ACD06ull,
                   kCutscene = 0x5729033625EDA6F2ull, kSwitching = 0xAD6886E212DF34E0ull, kGoalSuspended = 0x5BCEDE49ECAADB25ull,
                   kPlayingAnimScene = 0x44F20B4EC549384Full, kSetControl = 0x045C4FA1175DA798ull;
constexpr uint64_t kGetEntityModel = 0x6DEF2C9A2589560Cull, kRequestModel = 0x9DB903CF05D701C5ull, kModelLoaded = 0x622A2E49ED7C4747ull,
                   kModelDone = 0xD742B065B5269106ull;
constexpr uint32_t kCtxStoryFlow = 0x21C9DE02u, kCtxGame = 0x621C3BD5u;
constexpr uint32_t kLookLr = 0xA987235Fu;

enum State : int { kIdle, kMaking, kArmed, kPoll, kOpenStep, kRun, kFinished };
const char* const kStateName[] = {"idle", "props", "find and make", "preload", "open", "page", "finished"};
std::atomic<int> g_state{kIdle};
std::atomic<uint64_t> g_since{0};
std::atomic<int> g_closeAsk{0};
std::atomic<uint32_t> g_steps{0};
bool g_male = true;
float g_pos[3] = {}, g_head = 0.f;
float g_at[3] = {};
struct Prop { const char* name; const char* var; uint64_t model; Object e; int pin; bool lent = false;   };
room::Seat g_seat;
Prop g_props[2] = {{"chair", room::kTattooChairVar, kChairModel, {}, 0}, {"stool", room::kTattooStoolVar, kStoolModel, {}, 0}};
const char* const kOpenVar = "WARDROBESTUDIO_TATTOO_OPEN";
pagecall::Found g_found;
uint32_t g_foundFor = 0;
bool g_rescue = false;
constexpr uint64_t kBlackAfterMs = 1000;
uint64_t g_seatedAt = 0;
uint64_t g_leaving = 0;
bool g_preloaded = false, g_pinsIn = false, g_wasBusy = false, g_pageSeen = false, g_sceneGone = false, g_closed = false, g_freed = false, g_hang = false;
int g_polls = 0, g_makeTries = 0, g_idleFrames = 0, g_closeDone = 0, g_closeTries = 0, g_stalled = 0, g_missing = 0, g_modelsOpen = 0;
uint32_t g_stepsSeen = 0;
uint64_t g_closeAt = 0;
Ped g_clone{};

bool yes(uint64_t v) { return (v & 0xFF) != 0; }
Vector3 vec(float x, float y, float z) { return Vector3{x, y, z, 0.f}; }
void to(int state) { g_since = ws::now(); g_state = state; }
void finish(const char* f, ...) {
    char m[300];
    va_list a;
    va_start(a, f);
    vsnprintf(m, sizeof m, f, a);
    va_end(a);
    ws::log("tattoo: %s", m);
    to(kFinished);
}

struct Look {
    int32_t run; int fsm; uint32_t flags; bool app, menu, preload, stock; uint64_t scene; uint32_t bits, chair, stool;
    bool same(const Look& o) const {
        return run == o.run && fsm == o.fsm && flags == o.flags && app == o.app && menu == o.menu && preload == o.preload && stock == o.stock &&
               !scene == !o.scene && bits == o.bits && chair == o.chair && stool == o.stool;
    }
};
uint32_t inFocus(uint64_t scene) { return scene ? f32(scene + 0x8C) : 0; }
Look g_last{};
Look look(uint64_t c) {
    Look l{};
    l.run = static_cast<int32_t>(f32(c + 0x40));
    const uint64_t fsm = f64(c + 0x18);
    l.fsm = fsm ? f8(fsm + 0x28) : -1;
    l.flags = f32(c + 0x20);
    l.app = f64(c + 0x68) != 0;
    l.menu = f64(c + 0x78) != 0;
    l.preload = f64(c + 0x118) != 0;
    l.stock = f64(c + 0x150) != 0;
    const uint64_t s = f64(c + 0x128);
    if (s && pagecall::typeHash(s) == kSceneHash) {
        l.scene = s;
        l.bits = f32(s + 0x60);
        l.chair = f32(s + 0x140);
        l.stool = f32(s + 0x144);
    }
    return l;
}
void logLook(const Look& l) {
    if (l.same(g_last)) return;
    g_last = l;
    ws::detail("tattoo: tick %u: run %d | state %d | flags %X | scene %s bits %X, pins %u %u | stock %s | app %s | menu %s", g_steps.load(), l.run, l.fsm,
            l.flags, l.scene ? "made" : "-", l.bits, l.chair, l.stool, l.stock ? "yes" : "-", l.app ? "up" : "-", l.menu ? "up" : "-");
}

bool call1(uint64_t th, uint64_t c, uint32_t fn, const char* what, uint32_t retc = 0, uint64_t* out = nullptr, bool quiet = false) {
    const uint64_t a[1] = {c};
    uint64_t r[4] = {};
    const bool ok = pagecall::call(th, pagecall::shared(), fn, what, a, 1, r, retc, quiet);
    if (out) *out = r[0];
    return ok;
}
bool g_kept = false;
void release(uint64_t th, uint64_t c) {
    g_kept = false;
    if (g_preloaded) call1(th, c, kFnRelease, "tattoo release func_4658EB");
    g_preloaded = false;
}

bool findOpen() {
    pagecall::Found f;
    pagecall::find(kTattoo, &f);
    if (f.index < 0 || !f.record) return false;
    const uint32_t n = std::min(f32(f64(f.holder + 8) + 0x10), 4096u);
    for (const bool running : {true, false})
        for (f.index = 0; uint32_t(f.index) < n; ++f.index)
            if (const uint64_t c = pagecall::object(f)) {
                const Look l = look(c);
                if (running ? l.run != -2 : !l.preload) continue;
                g_found = f;
                g_preloaded = l.preload;
                return true;
            }
    return false;
}

const char* make(uint64_t th, bool* again) {
    *again = false;
    const uint32_t who = g_male ? ws::kJason : ws::kLucia;
    pagecall::Found w;
    const uint64_t gc0 = pagecall::gcCount();
    if (const char* why = pagecall::find(kWardrobe, &w)) return why;
    if (const uint64_t c = pagecall::object(g_found); c && g_foundFor == who && g_found.holder == w.holder) {
        const Look l = look(c);
        if (l.run == -1 && (!l.preload || g_kept) && !f64(c + 0x128)) return ws::detail("tattoo: the controller of the last visit is used again"), nullptr;
    }
    g_found = {};
    g_kept = false;
    const uint64_t W = pagecall::object(w), list = f64(w.holder + 8);
    if (!W || !list) return "the wardrobe controller is not in its list";
    if (!f8(list + 0x10)) return "the list's count cannot stand in for a sealed host now";

    for (const uint32_t off : {0xA0u, 0xB0u, 0xB8u, 0x98u, 0xC8u, 0xD0u, 0x150u}) {
        const uint64_t h = pagecall::typeHash(f64(W + off));
        ws::detail("tattoo: service +0x%X of the wardrobe controller has type %llX", off, (unsigned long long)h);
        if (!h) return "a service is missing";
    }
    const uint64_t a[13] = {w.holder, f64(W + 0xA0), f64(W + 0xA8), f64(W + 0xB0), f64(W + 0xB8), 0, f64(W + 0xD0), 0,
                            f64(W + 0xC8), f64(W + 0x150), 0, 0, f64(W + 0x98)};
    uint64_t r[4] = {};
    if (!pagecall::call(th, pagecall::shared(), kFnFactory, "tattoo factory func_7AE724", a, 13, r, 1)) return "the factory call failed";
    const uint64_t c = r[0];

    if (gc0 == ~0ull || pagecall::gcCount() != gc0) return *again = gc0 != ~0ull, "the collector ran while it was made";
    if (pagecall::typeHash(c) != kTattoo.hash) return "the factory gave something else";
    const struct { uint32_t off; uint64_t v; } want[] = {{0x98, a[12]}, {0xA0, a[1]}, {0xA8, a[2]}, {0xB0, a[3]}, {0xB8, a[4]}, {0xC0, 0},
                                                         {0xC8, a[9]}, {0xD0, 0}, {0x140, a[6]}, {0x148, a[8]}, {0x60, 0}, {0x118, 0}, {0x128, 0}};
    for (const auto& x : want)
        if (f64(c + x.off) != x.v) return ws::log("tattoo: field +0x%X is not as planned", x.off), "the new controller is not as planned";
    if (f32(c + 0x20) || static_cast<int32_t>(f32(c + 0x40)) != -1 || !f64(c + 0x18)) return "the new controller is not idle";
    const uint32_t before = f32(list + 0x10);
    const uint64_t add[2] = {list, c}, record = f64(c) & 0x00FFFFFFFFFFFFFFull;
    if (!pagecall::call(th, pagecall::scriptbase(), kFnListAdd, "tattoo List.Add func_022111", add, 2, r, 1)) return "the List.Add call failed";
    g_found.holder = w.holder;
    g_found.index = static_cast<int32_t>(r[0]);
    g_found.record = record;
    g_foundFor = who;
    if (!pagecall::object(g_found)) return g_found = {}, "it is not in the list after List.Add";
    ws::detail("tattoo: controller made, place %d in the list (%u before)", g_found.index, before);
    return nullptr;
}
bool openPage(uint64_t th, uint64_t c) {

    uint64_t a[10] = {}, r[4] = {};
    a[0] = c;
    const uint32_t stores[4] = {kArea, kStoreJason, kStoreLucia, kArea};
    memcpy(a + 1, stores, sizeof stores);
    uint8_t place[0x30] = {};
    const uint32_t who = g_male ? ws::kJason : ws::kLucia;
    memcpy(place + 0x00, g_at, 12);
    memcpy(place + 0x10, &g_head, 4);
    memcpy(place + 0x24, &kNoClerk, 4);
    memcpy(place + 0x28, &who, 4);
    memcpy(a + 3, place, sizeof place);
    return pagecall::call(th, pagecall::shared(), kFnOpen, "tattoo open func_4656E4", a, 10, r, 1);
}

void givePins(const Look& l) {
    if (g_pinsIn || !l.scene || g_seat.fromSet) return;
    g_pinsIn = true;
    if (l.chair || l.stool) return ws::log("tattoo: the scene has a chair or a stool of its own (%u %u): ours are not given", l.chair, l.stool);
    if (l.bits & 8) return ws::log("tattoo: the scene has started already: too late for our chair");
    const uint32_t ids[2] = {uint32_t(g_props[0].pin), uint32_t(g_props[1].pin)};
    memcpy(reinterpret_cast<void*>(l.scene + 0x140), ids, sizeof ids);
    ws::detail("tattoo: scene made at tick %u, our chair and stool given (pins %u %u)", g_steps.load(), ids[0], ids[1]);
}
bool stands(const Look& l) { return g_pageSeen && !g_rescue && l.run == -2 && l.fsm == 3 && l.menu && !(l.bits & 32) && !g_closeTries; }
void run(uint64_t th, uint64_t c) {
    if (const int ask = g_closeAsk.exchange(0)) {
        g_closeDone = ask;
        const Look l = look(c);
        bool ok = true;
        if (ask == 1) ok = call1(th, c, kFnClose, "tattoo close func_1F07EC");
        else if (ask == 2) ok = call1(th, c, kFnBackExit, "tattoo close func_465A42 (as Back)");
        else if (ask == 3 && l.scene) ok = call1(th, l.scene, kFnSceneEnd, "tattoo scene end func_97AF5F");
        else if (ask >= 4) {
            g_hang = true;
            release(th, c);
            return finish("the page did not end: it gets no more ticks");
        }
        if (!ok) return g_hang = true, finish("the close call failed");
        c = pagecall::object(g_found);
        if (!c) return;
    }
    tattooreplace::step(th, g_found);
    c = pagecall::object(g_found);
    if (!c) return;
    tattooclear::step(th, g_found, stands(look(c)));
    c = pagecall::object(g_found);
    if (!c) return;
    uint64_t r = 0;
    ++g_steps;
    if (!call1(th, c, kFnTick, "tattoo tick func_05B0F7", 1, &r, true)) return g_hang = true, finish("the tick failed at tick %u", g_steps.load());
    c = pagecall::object(g_found);
    if (!c) return;
    Look l = look(c);
    if (!g_rescue) givePins(l);
    logLook(l);
    if (shotfix::tick(th, l.scene, stands(l), g_male)) {
        c = pagecall::object(g_found);
        if (!c) return;
        l = look(c);
    }
    mousezoom::widen(l.scene, stands(l));
    if (l.run == -2) g_wasBusy = true;
    g_idleFrames = l.run == -1 ? g_idleFrames + 1 : 0;
    if (g_idleFrames < (l.scene ? 10 * kIdleFrames : kIdleFrames) || (!g_wasBusy && g_steps < 180)) return;

    g_kept = g_pageSeen && !g_rescue;
    if (!g_kept) release(th, c);
    g_closed = true;
    finish(g_pageSeen || g_rescue ? "closed after %u ticks" : "the page ended after %u ticks, its menu never came", g_steps.load());
}
void step(uint64_t th) {
    const int state = g_state.load();
    if (state == kArmed) {
        if (const char* why = pagecall::prepare(th)) return finish("refused: %s", why);
        if (g_rescue) {
            if (!findOpen()) return finish("nothing of the page is left in the game");
            return to(kRun);
        }
        bool again = false;
        if (const char* why = make(th, &again)) {
            if (again && ++g_makeTries < kMakeTries) return ws::log("tattoo: %s: once more", why);
            return finish("refused: %s", why);
        }
        if (!call1(th, pagecall::object(g_found), kFnPreload, "tattoo preload func_4657AE", 1)) return finish("the preload failed");
        g_preloaded = true;
        g_polls = 0;
        return to(kPoll);
    }
    if (state != kPoll && state != kOpenStep && state != kRun) return;
    const uint64_t c = pagecall::object(g_found);
    if (!c) {
        if (++g_missing < 60) return;
        g_preloaded = false;
        g_hang = state == kRun;
        return finish("our controller is gone from the story's list");
    }
    g_missing = 0;
    if (state == kPoll) {
        uint64_t r = 0;
        if (!call1(th, c, kFnLoaded, "tattoo loaded? func_465912", 1, &r, true)) return finish("the loaded? call failed");
        if (r & 0xFF) return ws::detail("tattoo: preload ready after %d frames", g_polls), to(kOpenStep);
        if (++g_polls < kPollFrames) return;
        release(th, c);
        return finish("not loaded after %d frames", g_polls);
    }
    if (state == kOpenStep) {
        tattoofree::on();
        if (!openPage(th, c)) return finish("the open call failed");
        ws::log("tattoo: opened for %s at %.2f %.2f %.2f, heading %.0f", g_male ? "Jason" : "Lucia", double(g_at[0]), double(g_at[1]), double(g_at[2]), double(g_head));
        return to(kRun);
    }
    run(th, c);
}

void remember(const Prop& o) {
    SetEnvironmentVariableA(o.var, o.e.valid() ? ws::fmt("%llx %llx %d", (unsigned long long)o.e.a, (unsigned long long)o.e.b, o.pin).c_str() : nullptr);
}
bool isOurs(const Prop& o) {
    const uint64_t m = ws::exists(o.e) ? vh::invoke<uint64_t>(kGetEntityModel, o.e) : 0;
    return m && (m == o.model || (o.model == kChairModel && m == 0x0D1924E4F4E2B221ull));
}
void removeProp(Prop& o) {
    if (o.pin && ENTITY::IS_MAP_ENTITY_PINNED(o.pin)) {
        const Entity e = ENTITY::_GET_PINNED_MAP_ENTITY(o.pin);
        if (e == o.e) ENTITY::_UNPIN_MAP_ENTITY(o.pin);
    }
    o.pin = 0;
    if (o.lent) o.lent = false, o.e = Object{}, remember(o);
    if (!o.e.valid()) return;
    for (int n = 0; n < 120 && ws::exists(o.e); ++n) {
        ENTITY::SET_ENTITY_AS_MISSION_ENTITY(o.e, TRUE, TRUE);
        Entity ref = o.e;
        OBJECT::DELETE_OBJECT(reinterpret_cast<Any>(&ref));
        if (n > 30 && ws::exists(o.e)) {
            ref = o.e;
            ENTITY::DELETE_ENTITY(reinterpret_cast<Any>(&ref));
        }
        if (ws::exists(o.e)) ui::waitFrame();
    }
    if (ws::exists(o.e)) {
        ENTITY::SET_ENTITY_VISIBLE(o.e, FALSE);
        ws::log("tattoo: the %s could not be taken away: hidden", o.name);
    }
    o.e = Object{};
    remember(o);
}
void removeProps() {
    for (Prop& o : g_props) removeProp(o);
    if (g_seat.on) room::giveBack(&g_seat);
    mousezoom::walls({});
}
void putProps() {
    for (int i = 0; i < 2; ++i) {
        if (g_props[i].lent) continue;
        const float side = !i ? 0.f : g_seat.on ? -0.97f   : 0.8f, h = g_head;
        ENTITY::SET_ENTITY_COORDS_NO_OFFSET(g_props[i].e, vec(g_at[0] + side * std::cos(h), g_at[1] + side * std::sin(h), g_at[2]), TRUE, TRUE, FALSE, -1.0f);
        ENTITY::SET_ENTITY_HEADING(g_props[i].e, g_head);
    }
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
bool makeProp(Prop& o) {
    ++g_modelsOpen;
    bool loaded = false;

    for (int round = 0; round < 2 && !loaded; ++round) {
        const uint64_t since = ws::now();
        while (!loaded && ws::now() - since < 5000) {
            vh::invoke<void>(kRequestModel, o.model, FALSE);
            loaded = yes(vh::invoke<uint64_t>(kModelLoaded, o.model));
            if (!loaded) WAIT(0);
        }
        if (loaded || round) break;
        ws::log("tattoo: the model %08X did not load in 5 s: asked again", unsigned(o.model));
        vh::invoke<void>(kModelDone, o.model);
        WAIT(250);
    }
    std::string why;
    const bool made = loaded && vspawn::object(o.model, vec(g_at[0], g_at[1], g_at[2]), &o.e, &why) && ws::exists(o.e);
    vh::invoke<void>(kModelDone, o.model);
    --g_modelsOpen;
    if (!made) {
        ws::log("tattoo: no %s: %s", o.name, loaded ? why.c_str() : "its model did not load");
        o.e = Object{};
        return false;
    }
    remember(o);
    ENTITY::SET_ENTITY_AS_MISSION_ENTITY(o.e, TRUE, TRUE);
    ENTITY::FREEZE_ENTITY_POSITION(o.e, TRUE);
    ENTITY::SET_ENTITY_COLLISION(o.e, FALSE, FALSE, FALSE);
    ENTITY::SET_ENTITY_VISIBLE(o.e, TRUE);
    return true;
}
bool pinProps() {
    for (Prop& o : g_props) {
        o.pin = ENTITY::_PIN_MAP_ENTITY(o.e);
        remember(o);
    }
    const auto pinned = [](const Prop& o) { return o.pin && ENTITY::IS_MAP_ENTITY_PINNED(o.pin); };
    int n = 0;
    while (n < 120 && !(pinned(g_props[0]) && pinned(g_props[1]))) WAIT(0), ++n;
    const bool ok = pinned(g_props[0]) && pinned(g_props[1]);
    (ok ? ws::detail : ws::log)("tattoo: chair pin %d, stool pin %d: %s after %d frames", g_props[0].pin, g_props[1].pin, ok ? "both held" : "NOT held", n);
    return ok;
}

bool takeSeat(const Ped& p) {
    if (!room::lend(room::Place::Tattoo, p, &g_seat)) return false;
    for (int i = 0; i < 3; ++i) g_pos[i] = g_at[i] = g_seat.at[i];
    g_pos[2] += floorrule::kPlaced;
    g_head = g_seat.heading;
    mousezoom::walls({true, g_seat.x, g_seat.y, g_head});
    if (g_seat.fromSet) return true;
    const Object e[2] = {g_seat.chair, g_seat.stool};
    for (int i = 0; i < 2; ++i)
        if ((g_props[i].lent = e[i].valid())) g_props[i].e = e[i], remember(g_props[i]);
    if (!g_props[1].lent && makeProp(g_props[1])) putProps();
    if (g_props[1].e.valid() && pinProps()) return true;
    ws::log("tattoo: the studio room's chair can't be used: the page brings its own");
    removeProps();
    room::middle(p);
    return false;
}
bool usable(const Ped& p) { return !studio::lost() && ws::exists(p) && !ENTITY::IS_ENTITY_DEAD(p); }

void reset() {
    g_leaving = 0;
    g_seatedAt = 0;
    g_rescue = g_preloaded = g_pinsIn = g_wasBusy = g_pageSeen = g_sceneGone = g_closed = g_freed = g_hang = false;
    g_polls = g_makeTries = g_idleFrames = g_closeDone = g_closeTries = g_stalled = g_missing = 0;
    g_steps = g_stepsSeen = 0;
    g_closeAsk = 0;
    g_clone = Ped{};
    g_last = Look{};
}
bool start() {
    g_state = kMaking;
    reset();
    Ped p = ws::me();
    if (!usable(p)) return g_state = kIdle, false;
    const bool lent = takeSeat(p);
    if (!lent) readPlace(p);
    bool ok = lent || (usable(p) && makeProp(g_props[0]) && makeProp(g_props[1]));
    p = ws::me();
    if (lent) {
        ok = usable(p);
    } else if (ok && usable(p)) {
        readPlace(p);
        putProps();
        ok = pinProps() && usable(ws::me());
    } else {
        ok = false;
    }
    if (ok) {
        tattoohide::on();
        to(kArmed);
        if (pagecall::arm(&step)) return true;
        tattoohide::off();
        ws::log("tattoo: no script call can be made now");
    }
    removeProps();
    return g_state = kIdle, false;
}
bool pageUp() { return g_pageSeen; }
bool seated() { return g_seatedAt && ws::now() - g_seatedAt > 350; }
bool pageOver() { return g_pageSeen && (g_sceneGone || (g_leaving && ws::now() - g_leaving > kBlackAfterMs)); }
constexpr studio::Page kPage{"tattoo", "The tattoo parlor didn't open. Try again.", &start, &tattoopage::busy, &pageUp, &pageOver, &seated};

const char* unsafeNow() {
    const Ped p = ws::me();
    if (!ws::exists(p) || ENTITY::IS_ENTITY_DEAD(p)) return "Not now";
    const std::string who = ws::who(p);
    if (who == "Other") return "The tattoo parlor is for Jason and Lucia only";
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

int turnTick() {
    static int was = 0;
    static uint64_t since = 0;
    static bool after = false;
    const pagecall::Keys k = pagecall::keys();
    const int fed = k.turn;
    if (fed != was) since = ws::now();
    if (k.turn) after = true;
    if (fed) {
        const float v = float(fed) * (ws::now() - since >= 1000 ? 1.f : 0.6f);
        for (const int pad : {0, 2}) vh::invoke<int>(kSetControl, pad, kLookLr, v);
    } else if (was) {
        for (const int pad : {0, 2}) vh::invoke<int>(kSetControl, pad, kLookLr, 0.f);
    }
    if (cfg::turnKeysGuard && (after || (k.standIn && (k.left || k.right))))
        for (const uint32_t a : {0x31DD5833u, 0x3F8D1351u, 0x06C089D4u, 0x5BDBE841u, 0xF431D57Au})
            for (const int pad : {0, 2}) PAD::DISABLE_CONTROL_ACTION(pad, a, FALSE);
    if (!k.turn) after = false;
    was = fed;
    return k.turn;
}
void askClose(const char* why) {
    static const char* const how[] = {"", "close", "close as Back does", "end its scene", "let go"};
    ++g_closeTries;
    g_closeAt = ws::now();
    ws::log("tattoo: %s: %s", why, how[std::min(g_closeTries, 4)]);
    g_closeAsk = std::min(g_closeTries, 4);
}
void watch() {

    const uint32_t n = g_steps;
    g_stalled = n == g_stepsSeen ? g_stalled + 1 : 0;
    g_stepsSeen = n;
    if (g_stalled > kStallFrames) {
        int expect = kRun;
        if (g_state.compare_exchange_strong(expect, kFinished)) {
            g_hang = true;
            ws::log("tattoo: no step for %d frames at tick %u: given up", kStallFrames, n);
        }
        return;
    }
    const uint64_t c = pagecall::object(g_found);
    if (!c) {
        return pagecall::keysOff();
    }
    const Look l = look(c);
    const Ped me = ws::me();
    const uint64_t t = ws::now() - g_since;
    if (!g_freed && studio::moved() && (l.bits & 9)) {
        g_freed = true;
        g_seatedAt = ws::now();
        if (ws::exists(me)) ENTITY::FREEZE_ENTITY_POSITION(me, FALSE);
        ws::detail("tattoo: the scene has the player after %llu ms", (unsigned long long)t);
    }
    if (!g_pageSeen && !g_rescue && l.run == -2 && l.menu) {
        g_pageSeen = true;
        tattooreplace::begin();
        tattooclear::begin();
        ws::log("tattoo: page up after %llu ms, camera %s", (unsigned long long)t, (l.bits & 64) ? "set" : "not set yet");
    }
    g_sceneGone = g_pageSeen && !l.scene;
    if (g_pageSeen && (l.fsm == 4 || l.fsm == 5 || (l.bits & 32))) { if (!g_leaving) g_leaving = ws::now(); }
    else g_leaving = 0;
    if (l.scene)
        if (const uint64_t h = f64(l.scene + 0xD8)) {
            Ped p{};
            p.a = f64(h + 0x50), p.b = f64(h + 0x58);
            if (p.valid()) g_clone = p;
        }
    if (!g_rescue && g_pageSeen) {
        const uint32_t focus = inFocus(l.scene);
        tattooreplace::tick(focus, stands(l));
        tattooclear::tick(stands(l));
        tattoohide::tick(focus, stands(l), g_clone);
    }
    if (stands(l)) {
        turnTick();
        mousezoom::tick(true);
    } else {
        mousezoom::tick(false);
        pagecall::keysOff();
    }

    if (g_closeTries) {
        if (ws::now() - g_closeAt > kCloseTimeoutMs) askClose("the page is still running");
        return;
    }
    const bool dead = ws::exists(me) && ENTITY::IS_ENTITY_DEAD(me);
    if (g_rescue) askClose("left open by the plugin reload");
    else if (dead) askClose("the player died");
    else if (!g_pageSeen && t > kPageTimeoutMs) askClose("no menu after 30 s");
    else if (l.fsm == 4 || l.fsm == 5) {
        static uint64_t leaving = 0;
        static uint32_t seen = 0;
        if (!leaving || n - seen > 5) leaving = ws::now();
        seen = n;
        if (ws::now() - leaving > 2 * kCloseTimeoutMs) leaving = 0, g_closeTries = 2, askClose("it has been leaving for 30 s");
    }
}

void tidy() {
    const Ped p = ws::me();
    if (g_closed && usable(p)) {
        for (int n = 0; n < 480 && usable(p) && yes(vh::invoke<uint64_t>(kPlayingAnimScene, p, 31, Ped{})); ++n) ui::waitFrame();
        if (!g_rescue && !studio::moved() && usable(p) && p == ws::me()) {
            const Vector3 at = ENTITY::GET_ENTITY_COORDS(p, FALSE);
            const float d = std::hypot(at.x - g_pos[0], at.y - g_pos[1], at.z - g_pos[2]);
            if (d > 0.3f && d < 20.f) {
                ENTITY::SET_ENTITY_COORDS_NO_OFFSET(p, vec(g_pos[0], g_pos[1], g_pos[2]), TRUE, TRUE, FALSE, -1.0f);
                ENTITY::SET_ENTITY_HEADING(p, g_head);
            }
        }
    }
    removeProps();
    if (g_hang) {
        if (ws::exists(p)) ENTITY::FREEZE_ENTITY_POSITION(p, FALSE);
        ws::notify("The tattoo parlor didn't close cleanly. Load your last save");
    }
}
void done(const char* when) {
    tattoofree::off();
    tattoohide::off();
    tattooclear::end();
    tattooreplace::end(when);
    SetEnvironmentVariableA(kOpenVar, nullptr);
    std::string s;
    char v[8] = {};
    for (const Prop& o : g_props)
        if (GetEnvironmentVariableA(o.var, v, sizeof v)) s += std::string(" ") + o.name;
    const uint64_t c = g_found.index >= 0 ? pagecall::object(g_found) : 0;
    const Look l = c ? look(c) : Look{-1, 0, 0, false, false, false, false, 0, 0, 0, 0};
    if (l.run != -1) s += " running page";
    if (l.scene) s += " scene";
    if (l.menu) s += " menu";
    if (l.preload) s += g_kept ? " preload (kept for the next visit)" : " preload";
    if (g_modelsOpen) s += " model request";
    if (ws::exists(g_clone) && !(g_clone == ws::me())) s += " the page's ped";
    ws::log("tattoo: left over (%s):%s", when, s.empty() ? " nothing" : s.c_str());
    if (l.run != -1 || (l.preload && !g_kept)) g_found = {};
    g_clone = Ped{};
    g_rescue = false;
    g_state = kIdle;
}
}

bool busy() { return g_state.load() != kIdle; }

void open() {
    if (busy()) return;
    const char* why = unsafeNow();
    const char* technical = why ? nullptr : pagecall::refused();
    if (technical) ws::log("tattoo: refused: %s", technical);
    if (why || technical) return ws::notify("%s", why ? why : kPage.sorry);
    studio::visit(kPage);
}

void load() {
    for (Prop& o : g_props) {
        char v[80] = {};
        unsigned long long a = 0, b = 0;
        int pin = 0;
        if (!GetEnvironmentVariableA(o.var, v, sizeof v) || sscanf_s(v, "%llx %llx %d", &a, &b, &pin) != 3) continue;
        o.e.a = a, o.e.b = b, o.pin = pin;
        if (!isOurs(o)) o.e = Object{}, o.pin = 0;
    }
    char v[8] = {};
    if (GetEnvironmentVariableA(kOpenVar, v, sizeof v)) {
        ws::log("tattoo: the plugin was loaded again with the page open: it is being closed");
        reset();
        g_rescue = true;
        studio::adopt(kPage);
        to(kArmed);
        if (pagecall::arm(&step)) return;
        g_hang = true;
        finish("no script call could be made");
        return;
    }
    removeProps();
    for (const Prop& o : g_props) remember(o);
}

void tick() {
    const int st = g_state.load();
    if (st == kIdle || st == kMaking || pagecall::inStep()) return;
    if (studio::lost()) {
        pagecall::keysOff();
        pagecall::disarm();
        g_found = {};
        removeProps();
        return done("the world went away");
    }
    if (st == kFinished) {
        pagecall::keysOff();
        pagecall::disarm();
        tidy();
        return done("after the page");
    }
    SetEnvironmentVariableA(kOpenVar, "1");
    if (st == kRun) return watch();
    int expect = st;
    if (ws::now() - g_since > (st == kPoll ? kPollTimeoutMs : kStartTimeoutMs) && g_state.compare_exchange_strong(expect, kFinished))
        ws::log("tattoo: stopped at \"%s\": no answer from the story's script in time", kStateName[st]);
}

void onUnload(bool processExit) {
    if (processExit) return;
    tattoofree::off();
    tattoohide::unload();
    tattooclear::unload();
    g_state = kIdle;
}
}
