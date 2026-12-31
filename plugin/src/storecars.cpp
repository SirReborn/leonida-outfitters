// Wardrobe Studio: the two vehicles of our own store. All rights reserved.

#include "storecars.h"

#include <atomic>
#include <cmath>
#include <cstdio>
#include <iterator>

#include "carlooks.h"
#include "carsrule.h"
#include "common.h"
#include "config.h"
#include "staffrule.h"
#include "third_party/kerosene/spawn.h"

namespace storecars {
namespace {
constexpr uint64_t kRequestModel = 0x9DB903CF05D701C5ull, kModelLoaded = 0x622A2E49ED7C4747ull, kModelDone = 0xD742B065B5269106ull,
    kModelOf = 0x6DEF2C9A2589560Cull,
    kPreset = 0x6641A3E95C5A9BCFull, kPartOff = 0xBAF45734DD937C4Eull, kPartOn = 0xF8D9720AB9633C40ull,
    kInteriorByName = 0xABBC7BD3B2060572ull, kGoal = 0x5BCEDE49ECAADB25ull;
constexpr uint64_t kLoading[] = {0x24BA3073F323F757ull, 0x6F9A64F38E2B40A7ull};
constexpr int kStoryFlow = int(0x21C9DE02u);
const char* const kVar = "WARDROBESTUDIO_STORE_CARS";

struct Car {
    const char* say;
    uint64_t model;
    float x, y, z, heading;
    float clear;
    uint32_t room;
    const Step* look;
    int steps;
};
constexpr Car kCars[] = {
    {"Paragon", 0xD97CB42A0C5CC67Dull, -394.38864f, 2167.1882f, 2.5092f, -1.475613f, 2.5f, 0, kParagon, int(std::size(kParagon))},
    {"Sanchez", 0x10D323D555AC74DBull, -396.19178f, 2187.26503f, 3.086f, -1.58825f, 1.2f, 0x09D6566Du, kSanchez, int(std::size(kSanchez))},
};
constexpr int kCount = int(std::size(kCars));
struct Mine {
    Vehicle v{};
    Stand stand;
    bool held = false;
    bool told = false;
    bool hidden = false;
    uint64_t restAt = 0;
} g_mine[kCount];

std::atomic<bool> g_loaded{false};

Vector3 vec(float x, float y, float z) {
    Vector3 v{};
    v.x = x, v.y = y, v.z = z;
    return v;
}
bool yes(uint64_t native) { return vh::invoke<bool>(native); }
float between(const Vector3& a, const Vector3& b) { return std::hypot(a.x - b.x, a.y - b.y, a.z - b.z); }
void remember() {
    std::string s;
    for (const Mine& m : g_mine)
        if (m.v.valid()) s += ws::fmt("%llx %llx ", (unsigned long long)m.v.a, (unsigned long long)m.v.b);
    SetEnvironmentVariableA(kVar, s.empty() ? nullptr : s.c_str());
}
bool oneOfOurs(const Entity& e) {
    const uint64_t m = ws::exists(e) ? vh::invoke<uint64_t>(kModelOf, e) : 0;
    for (const Car& c : kCars)
        if (m == c.model) return true;
    return false;
}
void erase(const Vehicle& v) {
    if (!ws::exists(v)) return;
    ENTITY::SET_ENTITY_AS_MISSION_ENTITY(v, TRUE, TRUE);
    Entity ref = v;
    VEHICLE::DELETE_VEHICLE(reinterpret_cast<Any>(&ref));
}
void release(const Vehicle& v) {
    if (!ws::exists(v)) return;
    Entity ref = v;
    ENTITY::SET_VEHICLE_AS_NO_LONGER_NEEDED(reinterpret_cast<Any>(&ref));
}
bool loading() { return yes(kLoading[0]) || yes(kLoading[1]); }
float playerDistance() {
    const Ped me = ws::me();
    if (!ws::exists(me)) return 1e9f;
    const Vector3 c = ENTITY::GET_ENTITY_COORDS(me, FALSE);
    const float at[3] = {c.x, c.y, c.z};
    return staff::distance(at);
}
bool over() { return loading() || playerDistance() > kFar; }
bool pause(uint64_t ms) {
    for (const uint64_t end = ws::now() + ms; ws::now() < end;) {
        WAIT(0);
        if (over()) return false;
    }
    return true;
}
int store() {
    const int id = vh::invoke<int>(kInteriorByName, staff::kInterior);
    return id > 0 && INTERIOR::IS_VALID_INTERIOR(id) ? id : 0;
}
void place(const Car& c, const Vehicle& v) {
    ENTITY::SET_ENTITY_COORDS_NO_OFFSET(v, vec(c.x, c.y, c.z), FALSE, FALSE, FALSE, 0.f);
    ENTITY::SET_ENTITY_HEADING(v, c.heading);
}

bool make(int i) {
    const Car& c = kCars[i];
    Mine& m = g_mine[i];
    const uint64_t start = ws::now();
    vh::invoke<void>(kRequestModel, c.model, FALSE);
    while (!vh::invoke<bool>(kModelLoaded, c.model) && ws::now() - start < 8000) {
        WAIT(0);
        if (over()) return vh::invoke<void>(kModelDone, c.model), false;
    }
    const bool loaded = vh::invoke<bool>(kModelLoaded, c.model);
    Vehicle v{};
    std::string why;
    const bool ok = vspawn::vehicle(c.model, vec(c.x, c.y, c.z), c.heading, &v, &why);
    vh::invoke<void>(kModelDone, c.model);
    if (!ok || !ws::exists(v)) return ws::log("store vehicles: the %s could not be made: %s (model loaded: %s)", c.say, why.c_str(), loaded ? "yes" : "no"), false;
    ENTITY::SET_ENTITY_AS_MISSION_ENTITY(v, TRUE, TRUE);
    m.v = v, m.held = m.hidden = false, m.restAt = 0;
    remember();
    ENTITY::FREEZE_ENTITY_POSITION(v, TRUE);
    place(c, v);
    ws::log("store vehicles: the %s is made after %llu ms, %.0f m away, its look comes on", c.say, (unsigned long long)(ws::now() - start), playerDistance());
    for (int s = 0; s < c.steps; ++s) {
        if (!ws::exists(v)) return ws::log("store vehicles: the %s vanished at step %d of its look", c.say, s), false;
        const Step& t = c.look[s];
        if (t.what == 'W') { if (!pause(t.value)) return false; }
        else if (t.what == 'P') vh::invoke<void>(kPreset, v, uint64_t(t.value));
        else if (t.what == 'R') vh::invoke<void>(kPartOff, v, uint64_t(t.value));
        else vh::invoke<void>(kPartOn, v, uint64_t(t.value), uint64_t(0));
    }
    ws::log("store vehicles: the %s has its look after %llu ms", c.say, (unsigned long long)(ws::now() - start));
    m.hidden = true;
    return true;
}

void settle(const Car& c, Mine& m, uint64_t now) {
    if (m.hidden) {
        const int id = store();
        if (!id || !INTERIOR::IS_INTERIOR_READY(id) || !ENTITY::HAS_COLLISION_LOADED_AROUND_ENTITY(m.v)) return;
        place(c, m.v);
        if (c.room && !INTERIOR::GET_INTERIOR_FROM_ENTITY(m.v)) INTERIOR::FORCE_ROOM_FOR_ENTITY(m.v, id, c.room);
        ENTITY::SET_ENTITY_VISIBLE(m.v, TRUE);
        ENTITY::FREEZE_ENTITY_POSITION(m.v, FALSE);
        m.hidden = false, m.restAt = now + 2500;
        return ws::log("store vehicles: the %s stands and is shown, %.0f m away, interior %d", c.say, playerDistance(), INTERIOR::GET_INTERIOR_FROM_ENTITY(m.v));
    }
    if (!m.restAt || now < m.restAt) return;
    m.restAt = 0;
    const Vector3 at = ENTITY::GET_ENTITY_COORDS(m.v, FALSE), turn = ENTITY::GET_ENTITY_ROTATION(m.v, 2);
    const float moved = between(at, vec(c.x, c.y, c.z));
    ws::log("store vehicles: the %s rests at %.2f %.2f %.2f (%.2f m from its place), turned %.1f %.1f %.1f", c.say, at.x, at.y, at.z, moved, turn.x, turn.y, turn.z);
    if (moved <= 0.6f || PED::IS_PED_IN_VEHICLE(ws::me(), m.v, FALSE, FALSE, FALSE)) return;
    ENTITY::FREEZE_ENTITY_POSITION(m.v, TRUE);
    place(c, m.v);
    m.held = true;
    ws::log("store vehicles: the %s did not stay in its place: put back and held still until somebody gets in", c.say);
}

void look(int i, float dist, bool load, uint64_t now) {
    const Car& c = kCars[i];
    Mine& m = g_mine[i];
    Around a;
    a.dist = dist, a.loading = load, a.now = now;
    const Ped me = ws::me();
    if (m.stand.have() && ws::exists(m.v)) {
        if (!load && dist < kFar) settle(c, m, now);
        a.exists = true;
        const Vector3 at = ENTITY::GET_ENTITY_COORDS(m.v, FALSE);
        a.inside = PED::IS_PED_IN_VEHICLE(me, m.v, FALSE, FALSE, FALSE);
        a.away = between(at, ENTITY::GET_ENTITY_COORDS(me, FALSE));
        a.taken = between(at, vec(c.x, c.y, c.z)) > 3.f;
        if (m.held && a.inside) m.held = false, ENTITY::FREEZE_ENTITY_POSITION(m.v, FALSE);
    } else if (dist < kNear) {
        a.store = store() != 0;
        a.busy = STREAMING::IS_PLAYER_SWITCH_IN_PROGRESS() || vh::invoke<bool>(kGoal, kStoryFlow);
    }
    const bool had = m.stand.have(), taken = m.stand.taken();
    switch (m.stand.look(a)) {
    case Do::Make: {
        const Vehicle other = VEHICLE::GET_CLOSEST_VEHICLE(vec(c.x, c.y, c.z), c.clear, 0, 70);
        if (ws::exists(other)) {
            if (!m.told) ws::log("store vehicles: another vehicle stands in the place of the %s: it waits", c.say);
            m.told = true;
            return m.stand.later(now);
        }
        m.told = false;
        const bool ok = make(i);
        if (!ok) erase(m.v), m.v = Vehicle{}, remember();
        return m.stand.made(ok, ws::now());
    }
    case Do::Remove:
        ws::log("store vehicles: the %s is taken away (%s)", c.say, load ? "loading" : "the player is far away");
        erase(m.v), m.v = Vehicle{}, remember();
        return;
    case Do::Release:
        ws::log("store vehicles: the %s was driven away and left behind: it is the game's now", c.say);
        release(m.v), m.v = Vehicle{}, remember();
        return;
    case Do::Nothing:
        if (had && !m.stand.have()) ws::log("store vehicles: the %s is gone", c.say), m.v = Vehicle{}, remember();
        else if (!taken && m.stand.taken()) ws::log("store vehicles: the %s is the player's now", c.say);
    }
}
}

void load() {
    struct Ready { ~Ready() { g_loaded = true; } } ready;
    char v[256] = {};
    if (!GetEnvironmentVariableA(kVar, v, sizeof v)) return;
    int n = 0, used = 0;
    unsigned long long a = 0, b = 0;
    for (const char* p = v; sscanf_s(p, "%llx %llx%n", &a, &b, &used) == 2; p += used) {
        Vehicle old;
        old.a = a, old.b = b;
        if (!oneOfOurs(old)) continue;
        if (PED::IS_PED_IN_VEHICLE(ws::me(), old, FALSE, FALSE, FALSE)) release(old);
        else erase(old), ++n;
    }
    SetEnvironmentVariableA(kVar, nullptr);
    if (n) ws::log("store vehicles: %d of the earlier copy of the plugin removed", n);
}

void fiberMain() {
    while (!g_loaded) WAIT(100);
    for (;; WAIT(500)) {
        if (!cfg::storeVehicles || !ws::exists(ws::me())) continue;
        const float dist = playerDistance();
        bool any = dist < kFar;
        for (const Mine& m : g_mine) any = any || m.stand.have();
        if (!any) {
            for (int i = 0; i < kCount; ++i) g_mine[i].stand.look({});
            WAIT(1500);
            continue;
        }
        perf::Scope perfScope(perf::kStoreCars);
        const bool load = loading();
        for (int i = 0; i < kCount; ++i) look(i, playerDistance(), load, ws::now());
    }
}
}
