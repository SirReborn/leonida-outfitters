// Wardrobe Studio: the wardrobe's own room. All rights reserved.

// 48 of the game's props (172 with room_plan=1) make a closed white room under open country, 60 m down. It is made quietly in the world once a
// save has loaded, or at the first visit, and stays until the game closes; every visit makes only what is missing.
// Object creation: third_party/kerosene, from Kerosene (MIT).
#include "boneguard.h"
#include "buildpace.h"
#include "room.h"

#include <algorithm>
#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <map>
#include <set>
#include <vector>

#include "config.h"
#include "camkit.h"
#include "inifile.h"
#include "instance.h"
#include "room_file.h"
#include "room_plan.h"
#include "realplace.h"
#include "ui.h"
#include "third_party/kerosene/spawn.h"

namespace util {
std::string fmt(const char* f, ...) {
    char b[700];
    va_list a;
    va_start(a, f);
    vsnprintf(b, sizeof b, f, a);
    va_end(a);
    return b;
}
void log(const char* f, ...) {
    char b[700];
    va_list a;
    va_start(a, f);
    vsnprintf(b, sizeof b, f, a);
    va_end(a);
    ws::log("%s", b);
}
}

namespace room {
namespace {
using room_plan::Piece;
using room_plan::V;

constexpr V kFloor{-220.f, -228.f, -57.f};
constexpr float kBody = 1.0325f;
using room_plan::kDiscTop;
constexpr float kDrop = 0.10f;
constexpr float kOurLight = 4.f, kOurRange = 9.f;
constexpr uint64_t kBuildMs = 8000;

constexpr const char* kBrighter = "MISSION_Coastguard_Cargoship_C1";
constexpr uint64_t kRequestModel = 0x9DB903CF05D701C5ull, kModelLoaded = 0x622A2E49ED7C4747ull, kModelRelease = 0xD742B065B5269106ull,
                   kModelValid = 0xF848F103C6D37271ull, kModelBox = 0x2FAB58182347222Aull, kSetModifier = 0xDF6B189FEBC2F881ull;
constexpr float kRadians = 0.01745329252f;

struct Made { Object e; Piece p; V middle; };
std::vector<Made> g_made;
std::vector<Piece> g_todo;
std::map<uint64_t, V> g_middle;
int g_atWork = 0, g_failed = 0;
BuildPace g_pace;
int g_gentle = 0;
int g_plan = 2;
bool g_planBad = false;
bool g_building = false;

bool g_studio = false;
room_file::Room g_file;
std::vector<Piece> g_rest;
std::set<uint64_t> g_missing;
bool g_restBusy = false, g_restGo = false, g_pageUp = false;
uint64_t g_restLast = 0, g_lookAt = 0, g_litAt = 0;
int g_tinted = 0, g_tintOff = 0, g_stated = 0;
constexpr uint64_t kRestInside = 150, kRestOutside = 300, kRestPageFirst = 2000, kRestCalm = 4000, kRestModelMs = 6000;
struct Meter {
    int frames = 0;
    double sum = 0, worst = 0;
    void add(double ms) { sum += ms, ++frames, worst = std::max(worst, ms); }
    double mean() const { return frames ? sum / frames : 0; }
} g_mustFrames, g_restFrames;
struct RestTimes { int made = 0, failed = 0; uint64_t at = 0; } g_restTimes;
const char* nameOf(uint64_t key) {
    const auto it = g_file.names.find(key);
    return it == g_file.names.end() ? "one of the plain room" : it->second.c_str();
}
std::vector<Piece> planNow() { return g_studio ? room_file::whole(g_file) : room_plan::room(g_plan); }

bool g_ahead = true;
AheadWatch g_watch;
struct AheadTimes {
    bool told = false, ended = false;
    int made = 0, frames = 0;
    double sum = 0, worst = 0, last = 0;
    uint64_t at = 0;
} g_times;
double clockMs() {
    static const double per = [] { LARGE_INTEGER f; QueryPerformanceFrequency(&f); return 1000.0 / double(f.QuadPart); }();
    LARGE_INTEGER t;
    QueryPerformanceCounter(&t);
    return double(t.QuadPart) * per;
}
int setting(const wchar_t* key, int preset, const char* about) {
    return inifile::number(ws::moduleDir() + L"WardrobeStudio.ini", L"Shop", key, preset, about);
}
bool g_inside = false, g_hold = false, g_lit = false;
int g_modifier = -1;
uint64_t g_modifierAt = 0;

Vector3 vec(float x, float y, float z) { return Vector3{x, y, z, 0.f}; }
#include "realroom.h"
V floorNow() { return g_real.in ? g_real.floor : kFloor; }
Vector3 world(V p) { const V f = floorNow(); return vec(f.x + p.x, f.y + p.y, f.z + p.z); }
Vector3 standing() { const V f = floorNow(); return vec(f.x, f.y, f.z + kBody + kDrop); }

std::wstring stateFile() { return ws::moduleDir() + L"WardrobeStudio_room.state"; }
void keep() {
    if (FILE* f = _wfopen(stateFile().c_str(), L"w")) {
        fprintf(f, "%lu %d\n", GetCurrentProcessId(), int(g_lit));
        for (const Made& m : g_made) fprintf(f, "%llX %llX\n", (unsigned long long)m.e.a, (unsigned long long)m.e.b);
        fclose(f);
    }
}
void keepOne(const Object& e) {
    if (FILE* f = _wfopen(stateFile().c_str(), L"a")) {
        fprintf(f, "%llX %llX\n", (unsigned long long)e.a, (unsigned long long)e.b);
        fclose(f);
    }
}
bool removeOne(const Object& e) {
    for (int frame = 0; frame < 60 && ws::exists(e); ++frame) {
        ENTITY::SET_ENTITY_AS_MISSION_ENTITY(e, TRUE, TRUE);
        Entity ref = e;
        OBJECT::DELETE_OBJECT(reinterpret_cast<Any>(&ref));
        if (ws::exists(e)) {
            ref = e;
            ENTITY::DELETE_ENTITY(reinterpret_cast<Any>(&ref));
        }
        if (ws::exists(e)) WAIT(0);
    }
    return !ws::exists(e);
}

bool g_fullSheets = false;
uint64_t modelOf(uint64_t key) { return key == room_plan::kSheet && g_fullSheets ? room_plan::kSheetFull : key; }

bool loadModel(uint64_t key, uint64_t until) {
    for (;; WAIT(0)) {
        vh::invoke<void>(kRequestModel, key);
        if (vh::invoke<bool>(kModelLoaded, key)) break;
        if (g_pace.mode == BuildPace::Stopped) return false;
        if (ws::now() > until) return ws::log("room: model %016llX did not load", (unsigned long long)key), false;
    }
    alignas(16) float mn[8] = {}, mx[8] = {};
    vh::invoke<void>(kModelBox, key, reinterpret_cast<Any>(mn), reinterpret_cast<Any>(mx));
    g_middle[key] = {(mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, (mn[2] + mx[2]) / 2};
    return true;
}

bool loadTogether(std::vector<uint64_t> keys, uint64_t until) {
    int unknown = 0;
    for (auto it = keys.begin(); it != keys.end();) {
        if (vh::invoke<bool>(kModelValid, *it)) { ++it; continue; }
        ws::log("studio room: model %016llX (%s) is not known to the game", (unsigned long long)*it, nameOf(*it));
        ++unknown;
        it = keys.erase(it);
    }
    for (uint64_t moved = ws::now(); !keys.empty(); WAIT(0)) {
        for (auto it = keys.begin(); it != keys.end();) {
            vh::invoke<void>(kRequestModel, *it);
            if (!vh::invoke<bool>(kModelLoaded, *it)) { ++it; continue; }
            alignas(16) float mn[8] = {}, mx[8] = {};
            vh::invoke<void>(kModelBox, *it, reinterpret_cast<Any>(mn), reinterpret_cast<Any>(mx));
            g_middle[*it] = {(mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, (mn[2] + mx[2]) / 2};
            moved = ws::now();
            it = keys.erase(it);
        }
        if (g_pace.mode == BuildPace::Stopped) return false;
        if (keys.empty() || ws::now() > until || ws::now() - moved > uint64_t(g_pace.mode == BuildPace::Ahead ? 8000 : 3500)) break;
    }
    for (const uint64_t k : keys) ws::log("studio room: model %016llX (%s) did not load", (unsigned long long)k, nameOf(k));
    if (unknown || (!keys.empty() && g_pace.mode != BuildPace::Ahead)) g_planBad = true;
    return !unknown && keys.empty();
}
Vector3 originOf(const Made& m) {
    if (m.p.origin) return world(m.p.at);
    const V d = room_plan::turn(m.middle, m.p.pitch, m.p.yaw);
    return world({m.p.at.x - d.x, m.p.at.y - d.y, m.p.at.z - d.z});
}

bool stands(const Made& m) {
    if (!ws::exists(m.e)) return false;
    const Vector3 c = ENTITY::GET_ENTITY_COORDS(m.e, FALSE), want = originOf(m);
    if (std::fabs(c.x - want.x) + std::fabs(c.y - want.y) + std::fabs(c.z - want.z) > 0.05f) return false;
    for (const V a : {V{1, 0, 0}, V{0, 0, 1}}) {
        const Vector3 q = ENTITY::GET_OFFSET_FROM_ENTITY_IN_WORLD_COORDS(m.e, vec(a.x, a.y, a.z));
        const V w = room_plan::turn(a, m.p.pitch, m.p.yaw, m.p.roll);
        if (std::fabs(q.x - c.x - w.x) + std::fabs(q.y - c.y - w.y) + std::fabs(q.z - c.z - w.z) > 0.05f) return false;
    }
    return true;
}
void put(const Made& m) {
    ENTITY::SET_ENTITY_COORDS_NO_OFFSET(m.e, originOf(m), FALSE, FALSE, FALSE, -1.0f);
    ENTITY::SET_ENTITY_ROTATION(m.e, vec(m.p.pitch * kRadians, m.p.roll * kRadians, m.p.yaw * kRadians), 2, TRUE);
    ENTITY::FREEZE_ENTITY_POSITION(m.e, TRUE);
}
bool ofLargePlan(uint64_t key) { return key == room_plan::kRug || key == room_plan::kBlind || key == room_plan::kGate; }
bool make(const Piece& p) {
    perf::Scope perfScope(perf::kRoomProp);
    Made m;
    const uint64_t key = modelOf(p.key);
    m.p = p, m.middle = g_middle[key];
    std::string why;
    if (!vspawn::object(key, originOf(m), &m.e, &why) || !ws::exists(m.e)) {
        if (g_studio) {
            ws::log("studio room: %016llX (%s) was not made: %s", (unsigned long long)key, nameOf(key), why.c_str());
            if (p.must) g_planBad = true;
            return false;
        }
        ws::log("room: a prop (%016llX) was not made: %s", (unsigned long long)key, why.c_str());
        if (ofLargePlan(key)) g_planBad = true;
        if (key != room_plan::kSheet) return false;
        g_fullSheets = true;
        return loadModel(room_plan::kSheetFull, ws::now() + 2500) && make(p);
    }
    ENTITY::SET_ENTITY_AS_MISSION_ENTITY(m.e, TRUE, TRUE);
    put(m);

    ENTITY::SET_ENTITY_VISIBLE(m.e, p.group != room_plan::SOLID && !(p.group == room_plan::DISC && !p.origin && g_studio && !g_file.shell));
    if (p.group == room_plan::SOLID) ENTITY::SET_ENTITY_COLLISION(m.e, TRUE, TRUE, FALSE);
    if (p.state && g_file.states) {
        vh::invoke<void>(0x03281C279D719709ull, m.e, p.state);
        ++g_stated;
    }
    if (p.group == room_plan::PANEL || p.group == room_plan::LAMP) ENTITY::_SET_ENTITY_LIGHTS_ENABLED(m.e, TRUE);
    if (p.origin) {
        ENTITY::SET_ENTITY_COLLISION(m.e, FALSE, FALSE, FALSE);
        if (p.loose) PHYSICS::SET_DISABLE_BREAKING(m.e, TRUE), PHYSICS::SET_DISABLE_FRAG_DAMAGE(m.e, TRUE);
        ENTITY::FREEZE_ENTITY_POSITION(m.e, TRUE);
        if (p.tint >= 0) {
            ++g_tinted;
            OBJECT::SET_OBJECT_TINT_INDEX(m.e, p.tint);
            if (OBJECT::GET_OBJECT_TINT_INDEX(m.e) != p.tint) ++g_tintOff;
        }
    }
    g_made.push_back(m);
    return true;
}
bool same(const Piece& a, const Piece& b) { return a.key == b.key && a.at.x == b.at.x && a.at.y == b.at.y && a.at.z == b.at.z; }

bool g_chairs = true;
std::vector<Object> g_lent;
bool lent(const Object& e) { return std::any_of(g_lent.begin(), g_lent.end(), [&](const Object& o) { return o == e; }); }

int lookOver(const char* when) {
    int off = 0;
    for (const Made& m : g_made) {
        if (!m.p.origin || lent(m.e) || stands(m)) continue;
        if (++off <= 12) {
            if (!ws::exists(m.e)) ws::log("studio room: %s: %s is gone", when, nameOf(m.p.key));
            else {
                const Vector3 c = ENTITY::GET_ENTITY_COORDS(m.e, FALSE), want = originOf(m);
                ws::log("studio room: %s: %s%s stands %.3f %.3f %.3f m off or is turned", when, nameOf(m.p.key), m.p.loose ? " (.zft)" : "", c.x - want.x, c.y - want.y, c.z - want.z);
            }
        }
        if (ws::exists(m.e)) put(m);
    }
    return off;
}

void fillRest() {
    g_rest.clear();
    if (!g_studio) return;
    for (const Piece& q : room_file::whole(g_file))
        if (!q.must && !g_missing.count(q.key) && std::none_of(g_made.begin(), g_made.end(), [&](const Made& m) { return same(q, m.p); })) g_rest.push_back(q);
    std::reverse(g_rest.begin(), g_rest.end());
    g_restTimes = {};
    g_restFrames = {};
}
void restEnded() {
    g_lookAt = ws::now() + 10000;
    ws::log("studio room: the rest is there: %d pieces made in %.1f s, %d not made, %d props in all; frames meanwhile %.1f ms on average, %.0f ms at worst; %d tint numbers set, %d read back wrong; %d lamps told their light state",
            g_restTimes.made, double(ws::now() - g_restTimes.at) / 1000, g_restTimes.failed, int(g_made.size()), g_restFrames.mean(), g_restFrames.worst, g_tinted, g_tintOff, g_stated);
}

void makeRest() {
    g_restBusy = true;
    if (!g_restTimes.at) {
        g_restTimes.at = ws::now();
        ws::log("studio room: %d more pieces follow, one by one", int(g_rest.size()));
    }
    const Piece p = g_rest.back();
    bool there = vh::invoke<bool>(kModelValid, p.key);
    if (!there) ws::log("studio room: model %016llX (%s) is not known to the game: left out", (unsigned long long)p.key, nameOf(p.key));
    else {
        for (size_t i = 1; i < 5 && i < g_rest.size(); ++i) vh::invoke<void>(kRequestModel, g_rest[g_rest.size() - 1 - i].key);
        for (const uint64_t from = ws::now();; WAIT(0)) {
            if (g_building || !g_restGo) return void(g_restBusy = false);
            vh::invoke<void>(kRequestModel, p.key);
            if ((there = vh::invoke<bool>(kModelLoaded, p.key))) break;
            if (ws::now() - from < kRestModelMs) continue;
            ws::log("studio room: model %016llX (%s) did not load: left out", (unsigned long long)p.key, nameOf(p.key));
            break;
        }
    }
    g_rest.pop_back();
    if (there && make(p)) {
        ++g_restTimes.made;
        keepOne(g_made.back().e);
    } else {
        g_missing.insert(p.key);
        ++g_restTimes.failed;
        for (size_t i = g_rest.size(); i-- > 0;)
            if (g_rest[i].key == p.key) g_rest.erase(g_rest.begin() + i), ++g_restTimes.failed;
    }
    if (std::none_of(g_rest.begin(), g_rest.end(), [&](const Piece& q) { return q.key == p.key; })) vh::invoke<void>(kModelRelease, p.key);
    g_restLast = ws::now();
    if (g_rest.empty()) restEnded();
    g_restBusy = false;
}

void watchRest() {
    static double last = 0;
    const double t = clockMs(), gap = last ? t - last : 0;
    last = t;
    if (gap > 0 && gap < 1000) {
        if (g_building) g_mustFrames.add(gap);
        else if (g_restBusy || (g_restGo && !g_rest.empty())) g_restFrames.add(gap);
    }
    if (g_lookAt && ws::now() > g_lookAt && !g_building) {
        g_lookAt = 0;
        if (const int off = lookOver("10 s later")) ws::log("studio room: %d pieces had moved, put back", off);
        else ws::log("studio room: 10 s later every piece stands where it should");
    }
    if (g_rest.empty()) return void(g_restGo = false);
    static uint64_t looked = 0, since = 0;
    if (g_pageUp && !g_inside) return void(g_restGo = false), void(since = 0);
    if (ws::now() - looked < 100) return;
    looked = ws::now();
    constexpr uint64_t kLoading = 0x6F9A64F38E2B40A7ull, kSwitching = 0xAD6886E212DF34E0ull, kFadedOut = 0x20D007B80AB8D37Full, kCutscene = 0x5729033625EDA6F2ull;
    const Ped p = ws::me();
    const bool calm = ws::exists(p) && !ENTITY::IS_ENTITY_DEAD(p) && !vh::invoke<bool>(kLoading) && !vh::invoke<bool>(kSwitching) &&
                      (g_inside || (g_ahead && !vh::invoke<bool>(kCutscene) && !vh::invoke<bool>(kFadedOut)));
    if (!calm) since = 0;
    else if (!since) since = ws::now();
    g_restGo = calm && (g_inside ? g_lit && ws::now() - g_litAt > kRestPageFirst : ws::now() - since > kRestCalm);
}

bool g_fresh = true;
Vector3 g_stand{};
bool buildPlan(const Ped& p) {
    perf::Scope perfScope(perf::kRoomPlan);
    const uint64_t t = ws::now();
    uint64_t until = t + kBuildMs;
    g_gentle = 0;
    std::vector<Piece> plan = planNow();
    plan.erase(std::remove_if(plan.begin(), plan.end(), [](const Piece& q) { return !q.must; }), plan.end());
    const size_t before = g_made.size();
    g_made.erase(std::remove_if(g_made.begin(), g_made.end(), [](const Made& m) { return !ws::exists(m.e); }), g_made.end());
    const size_t kept = g_made.size();
    std::vector<Piece> todo;
    for (const Piece& q : plan)
        if (std::none_of(g_made.begin(), g_made.end(), [&](const Made& m) { return same(q, m.p); })) todo.push_back(q);
    std::vector<uint64_t> keys;
    for (const Piece& q : todo)
        if (std::find(keys.begin(), keys.end(), q.key) == keys.end()) keys.push_back(q.key);
    for (const uint64_t k : keys) vh::invoke<void>(kRequestModel, k);
    bool models = true;
    if (!g_studio && !g_fullSheets && std::find(keys.begin(), keys.end(), room_plan::kSheet) != keys.end() && !loadModel(room_plan::kSheet, std::min(until, t + 2500))) {
        g_fullSheets = true;
        until = ws::now() + kBuildMs;
        ws::log("room: the plain sheet is not there: the full one is taken (its wall can change its look for a moment)");
    }
    if (g_studio) models = loadTogether(keys, until);
    else for (const uint64_t k : keys) {
        const bool large = ofLargePlan(k);
        const bool there = models && loadModel(modelOf(k), large ? std::min(until, ws::now() + (g_pace.mode == BuildPace::Ahead ? 8000 : 3500)) : until);
        if (models && !there && large && g_pace.mode != BuildPace::Stopped && g_pace.mode != BuildPace::Ahead) g_planBad = true;
        models = models && there;
    }
    if (g_planBad) models = false;
    if (models && !todo.empty()) {
        std::reverse(todo.begin(), todo.end());
        g_failed = 0;
        if (g_pace.mode == BuildPace::Ahead && !g_times.told) {
            g_times.told = true;
            g_times.at = ws::now();
            ws::log("room: making it ahead, quietly: %d props to make, plan %d%s", int(todo.size()), g_plan, g_studio ? ", the furnished studio room" : "");
        }
        g_todo = todo;
        while (!g_todo.empty() || g_atWork) {
            until = g_pace.limit(until, ws::now(), kBuildMs);
            if (g_pace.mode == BuildPace::Stopped || g_planBad || ws::now() > until || g_failed > 5 || !ws::exists(p) || ENTITY::IS_ENTITY_DEAD(p)) g_todo.clear();
            WAIT(0);
        }
    }
    for (const uint64_t k : keys) vh::invoke<void>(kModelRelease, k);
    if (g_fullSheets) vh::invoke<void>(kModelRelease, room_plan::kSheetFull);
    int wrong = 0;
    for (const uint64_t from = ws::now();; WAIT(0)) {
        wrong = 0;
        for (const Made& m : g_made)
            if (!m.p.origin && !stands(m)) {
                ++wrong;
                if (ws::exists(m.e)) put(m);
            }
        if (!wrong || ws::now() - from > 1500) break;
    }
    if (g_studio) lookOver("on the check");
    if (kept != before || !todo.empty()) keep();
    g_fresh |= !todo.empty();
    const int stood = int(std::count_if(g_made.begin(), g_made.end(), [](const Made& m) { return m.p.must; }));
    const bool whole = !wrong && stood == int(plan.size());
    if (g_pace.mode != BuildPace::Ahead || (!whole && !g_planBad)) ws::log("room: %s in %llu ms: %d of %d props (%d stood already, %d had gone, %d made slowly behind the box), %d not in place, plan %d%s", whole ? "ready" : g_pace.mode == BuildPace::Stopped ? "put off" : "NOT whole",
            (unsigned long long)(ws::now() - t), stood, int(plan.size()), int(kept), int(before - kept), g_gentle, wrong, g_plan, g_studio ? ", the furnished studio room" : g_plan != 1 ? "" : g_fullSheets ? ", full sheets" : ", plain sheets");
    if (g_studio && !todo.empty())
        ws::log("studio room: %d must pieces and shell in %llu ms; frames meanwhile %.1f ms on average, %.0f ms at worst", stood, (unsigned long long)(ws::now() - t), g_mustFrames.mean(), g_mustFrames.worst);
    if (g_studio && !whole && (g_pace.mode == BuildPace::Fast || g_pace.mode == BuildPace::Gentle) && ws::exists(p) && !ENTITY::IS_ENTITY_DEAD(p)) g_planBad = true;
    if (whole) fillRest();
    return whole;
}

void dropOthers() {
    const std::vector<Piece> now = planNow();
    std::vector<Made> stay;
    for (const Made& m : g_made)
        if (std::any_of(now.begin(), now.end(), [&](const Piece& q) { return q.origin == m.p.origin && same(q, m.p); })) stay.push_back(m);
        else removeOne(m.e);
    g_made = stay;
}
bool build(const Ped& p) {
    g_building = true;
    while (g_restBusy) WAIT(0);
    g_mustFrames = {};
    g_planBad = false;
    bool whole = buildPlan(p);
    if (g_planBad && g_studio && g_pace.mode != BuildPace::Stopped) {
        ws::log("studio room: it can't be made in this game: the plain white room (room_plan=%d) is taken until the game is started again", g_plan);
        for (const Piece& q : g_rest) vh::invoke<void>(kModelRelease, q.key);
        g_studio = false;
        g_rest.clear();
        g_lookAt = 0;
        dropOthers();
        g_planBad = false;
        whole = buildPlan(p);
    }
    if (g_planBad && g_plan != 1 && g_pace.mode != BuildPace::Stopped) {
        ws::log("room: plan %d can't be made in this game: the old room of many sheets (room_plan=1) is made instead", g_plan);
        g_plan = 1;
        dropOthers();
        g_planBad = false;
        whole = buildPlan(p);
    }
    g_building = false;
    g_watch.ended(whole);
    if (whole && g_times.told && !g_times.ended) {
        g_times.ended = true;
        ws::log("room: made ahead: whole after %.0f s, %d props in the world (%d pauses, the rest when it was asked for); frames meanwhile %.1f ms on average, %.0f ms at worst",
                double(ws::now() - g_times.at) / 1000, g_times.made, g_watch.pauses, g_times.frames ? g_times.sum / g_times.frames : 0, g_times.worst);
    }
    return whole;
}

void brighter() {
    vh::invoke<void>(kSetModifier, ws::joaat(kBrighter));
    GRAPHICS::SET_TIMECYCLE_MODIFIER_STRENGTH(float(g_real.in ? g_real.bright : g_studio && g_file.brightness >= 0 ? g_file.brightness : cfg::roomBrightness) / 20.f);
    g_modifier = GRAPHICS::GET_TIMECYCLE_MODIFIER_INDEX();
}

int stillWind(uint64_t base, bool still, float* was) {
    __try {
        const auto* c = reinterpret_cast<const uint8_t*>(base + 0x546E499);
        if (c[0] != 0x80 || c[1] != 0x3D || c[6] != 0 || c[7] != 0x75 || *reinterpret_cast<const int32_t*>(c + 2) != 0x9FEFFB3 - 0x546E4A0) return 0;
        was[0] = *reinterpret_cast<const float*>(base + 0x9FEFFD4);
        was[1] = *reinterpret_cast<const float*>(base + 0x9FEFFD8);
        *reinterpret_cast<volatile uint8_t*>(base + 0x9FEFFB3) = still ? 1 : 0;
        return 1;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return -1; }
}
void wind(bool still) {
    const uint64_t base = getGameVersion() == ws::kGameBuild ? reinterpret_cast<uint64_t>(getGameBase()) : 0;
    float was[2] = {};
    const int r = base ? stillWind(base, still, was) : 0;
    if (r == 1) ws::detail("room: wind %s (it was %.2f to %.2f)", still ? "off" : "the weather's again", was[0], was[1]);
    else ws::log("room: the wind stays as it is (%s)", r ? "not readable" : "other game code");
}
// No rain in the room. Falling rain is a set of timecycle values (from the weather notes of Kerosene, MIT), so no roof keeps it off a place
// that is not one of the game's interiors. The loader holds single values for us (VISE 0.9.1, "VISETCV1" / "VISETCV0"); the weather is not
// touched. Values as in the game's own precipitation modifier that holds nothing but zeros. Another loader: the rain stays.
void rain(bool off) {
    constexpr uint64_t kHold = 0x5649534554435631ull, kFree = 0x5649534554435630ull;
    if (!nativeExists(kHold) || !nativeExists(kFree)) return ws::log("room: the rain stays as it is (this loader can't hold it)");
    static const struct { const char* name; float v; } k[] = {{"local_atmosphere_rain_probabiliy", 0.f}, {"gpu_fx_heaviness", 0.f}, {"gpu_fx_density", 0.f},
                                                              {"gpu_fx_density_multiplier", 0.f}, {"peds_max_rain_wetness", 0.f}};
    int held = 0;
    for (const auto& x : k) held += off ? vh::invoke<bool>(kHold, ws::joaat(x.name), x.v) : vh::invoke<bool>(kFree, ws::joaat(x.name));
    ws::detail("room: rain %s (%d of 5 values)", off ? "off" : "the weather's again", held);
}

bool g_sunHeld = false;
void sun(bool off) {
    constexpr uint64_t kHold = 0x5649534554435631ull, kFree = 0x5649534554435630ull;
    if (!off && !g_sunHeld) return;
    if (!nativeExists(kHold) || !nativeExists(kFree)) return ws::log("studio room: sun and moon stay as they are (this loader can't hold them)");
    int held = 0;
    for (const char* name : {"light_dir_mult", "light_dir_moon_mult"}) held += off ? vh::invoke<bool>(kHold, ws::joaat(name), 0.f) : vh::invoke<bool>(kFree, ws::joaat(name));
    g_sunHeld = off;
    ws::log("studio room: sun and moon %s (%d of 2 values)", off ? "held off" : "the game's again", held);
}
void lights(bool on) {
    if (on == g_lit) return;
    g_lit = on;
    wind(on);
    if (g_real.in) {
        if (on) {
            g_modifier = -1;
            if (g_real.bright > 0) brighter();
            g_modifierAt = g_litAt = ws::now();
            ws::log("real room: brightness %s", g_real.bright > 0 ? ws::fmt("+%.1f (studio_real_brightness=%d)", g_real.bright / 10.f, g_real.bright).c_str() : "as the room has it");
        } else if (g_modifier != -1) {
            GRAPHICS::CLEAR_TIMECYCLE_MODIFIER();
        }
        return keep();
    }
    rain(on);
    sun(on && g_studio && !g_file.sun);
    if (on) {
        const int other = GRAPHICS::GET_TIMECYCLE_MODIFIER_INDEX();
        if (other != -1) ws::log("room: another timecycle modifier (index %d) was on; it is replaced", other);
        brighter();
        g_modifierAt = g_litAt = ws::now();
    } else {
        GRAPHICS::CLEAR_TIMECYCLE_MODIFIER();
    }
    keep();
}
void hold(const Ped& p) {
    ENTITY::SET_ENTITY_COORDS_NO_OFFSET(p, standing(), FALSE, FALSE, FALSE, -1.0f);
    ENTITY::SET_ENTITY_HEADING(p, 0.f);
}

bool settle(const Ped& p) {
    g_hold = false;
    if (!g_fresh) {
        ENTITY::SET_ENTITY_COORDS_NO_OFFSET(p, g_stand, FALSE, FALSE, FALSE, -1.0f);
        ENTITY::FREEZE_ENTITY_POSITION(p, TRUE);
        WAIT(0);
        ws::detail("room: the player stands where they stood last time");
        return ws::exists(p);
    }
    ENTITY::FREEZE_ENTITY_POSITION(p, FALSE);
    float last = 1e9f;
    int still = 0;
    const uint64_t t = ws::now();
    const V f = floorNow();
    while (still < 6 && ws::now() - t < 1500 && ws::exists(p)) {
        WAIT(0);
        const float z = ENTITY::GET_ENTITY_COORDS(p, FALSE).z;
        if (z < f.z + kBody - 0.5f) break;
        still = std::fabs(z - last) < 0.002f && ws::now() - t > 200 ? still + 1 : 0;
        last = z;
    }
    if (!ws::exists(p)) return false;
    ENTITY::FREEZE_ENTITY_POSITION(p, TRUE);
    Vector3 c = ENTITY::GET_ENTITY_COORDS(p, FALSE);
    const float over = c.z - kBody - f.z;
    const bool ok = over > -0.3f && over < 0.4f && std::fabs(c.x - f.x) < 1.f && std::fabs(c.y - f.y) < 1.f;
    ws::log("room: the player stands %.3f m over the floor after %llu ms%s", over, (unsigned long long)(ws::now() - t), ok ? "" : ": NOT held by the room");
    if (!ok) return false;
    if (g_real.in) {

        if (over < room_plan::kDiscSurface - 0.02f) ws::log("real room: its floor carries %.3f m under the disc's top: feet can stand in the disc", room_plan::kDiscSurface - over);
        c.x = f.x, c.y = f.y, c.z = f.z + room_plan::kDiscSurface + kBody;
        ENTITY::SET_ENTITY_COORDS_NO_OFFSET(p, c, FALSE, FALSE, FALSE, -1.0f);
        WAIT(0);
        g_stand = c;
        g_fresh = false;
        return true;
    }

    for (const Made& m : g_made)
        if (m.p.group == room_plan::DISC) {
            c.z = ENTITY::GET_ENTITY_COORDS(m.e, FALSE).z + kDiscTop + kBody;
            ENTITY::SET_ENTITY_COORDS_NO_OFFSET(p, c, FALSE, FALSE, FALSE, -1.0f);
            WAIT(0);
            g_stand = c;
            g_fresh = false;
            ws::log("room: raised onto the disc: wanted z %.3f, is %.3f; brightness +%.1f", c.z, ENTITY::GET_ENTITY_COORDS(p, FALSE).z, float(cfg::roomBrightness) / 10.f);
        }
    return true;
}

constexpr uint64_t kBarberChair = 0x1F7526F65BF39EC9ull  , kTattooChair = 0x0D1924E4F4E2B221ull  ,
                   kTattooStool = 0x655DF4512E92C0A5ull  ;
constexpr float kSolid = 4.1f;
void placeOf(const Piece& q, Seat* s) {
    const Vector3 w = world(q.at);
    s->at[0] = w.x, s->at[1] = w.y, s->at[2] = w.z;
    s->heading = std::remainder(q.yaw * kRadians, 6.283185307f);
    s->x = q.at.x, s->y = q.at.y;
}
bool upright(const Piece& q) { return std::fabs(q.pitch) < 0.5f && std::fabs(q.roll) < 0.5f; }

const char* chairOfProps(Place what, Seat* s) {
    if (!g_studio) return "the furnished room is not in use";
    const Made *chair = nullptr, *stool = nullptr;
    for (const Made& m : g_made) {
        if (!m.p.origin || !stands(m)) continue;
        if (!chair && m.p.key == (what == Place::Barber ? kBarberChair : kTattooChair) && upright(m.p)) chair = &m;
        if (!stool && what == Place::Tattoo && m.p.key == kTattooStool) stool = &m;
    }
    if (!chair) return "no chair stands in its corner";
    if (std::fabs(chair->p.at.x) > kSolid || std::fabs(chair->p.at.y) > kSolid) return "its chair stands where the floor is not solid";
    placeOf(chair->p, s);
    s->chair = chair->e;
    if (stool) s->stool = stool->e;
    return nullptr;
}

const char* chairOfReal(Place what, Seat* s) {
    if (!(what == Place::Barber ? g_real.barber : g_real.tattoo)) return "the room's chair set is not there";
    const realplace::Chair& c = what == Place::Barber ? g_real.row->barber : g_real.row->tattoo;
    Piece q{};
    q.at = {c.x, c.y, c.z}, q.yaw = c.yaw;
    placeOf(q, s);
    s->fromSet = true;
    return nullptr;
}

void loadStudio() {
    g_studio = false;
    if (!setting(L"studio_room", 1, "1 = the furnished studio room (needs WardrobeStudio_studio.txt beside the plugin), 0 = the plain white room")) return ws::log("studio room: switched off (studio_room=0)");
    std::string text, why;
    FILE* f = _wfopen((ws::moduleDir() + L"WardrobeStudio_studio.txt").c_str(), L"rb");
    if (!f) return ws::log("studio room: no WardrobeStudio_studio.txt beside the plugin: the plain white room");
    char part[4096];
    for (size_t n; (n = fread(part, 1, sizeof part, f)) != 0 && text.size() < 1000000;) text.append(part, n);
    fclose(f);
    if (!room_file::parse(text, g_file, why)) return ws::log("studio room: WardrobeStudio_studio.txt can't be used (%s): the plain white room", why.c_str());
    if (!boneguard::on()) return ws::log("studio room: the bone guard is not on, its pieces could crash the game: the plain white room");
    g_studio = true;
    const int must = int(std::count_if(g_file.pieces.begin(), g_file.pieces.end(), [](const Piece& q) { return q.must; }));
    ws::log("studio room: %d pieces of %d models read, %d of them first, base %s, %d lights of its own, lamp states %s, sun %s", int(g_file.pieces.size()), int(g_file.names.size()), must, g_file.shell ? "shell" : "floor", int(g_file.lights.size()), g_file.states ? "on" : "off", g_file.sun ? "as it is" : "held off");
}

void realLeave() {
    const Ped p = ws::me();
    if (ws::exists(p) && INTERIOR::GET_INTERIOR_FROM_ENTITY(p) == g_real.id) INTERIOR::CLEAR_ROOM_FOR_ENTITY(p);
    realUnpin();
    g_real.in = false;
    g_fresh = true;
}
bool enterReal(const Ped& p) {
    g_real.in = g_inside = g_hold = true;
    g_real.lostSince = 0;
    ENTITY::FREEZE_ENTITY_POSITION(p, TRUE);
    realPin();
    if (INTERIOR::GET_INTERIOR_FROM_ENTITY(p) != g_real.id) INTERIOR::CLEAR_ROOM_FOR_ENTITY(p);
    hold(p);
    const char* why = realWait(p);
    if (!why) {
        g_real.barber = setStands(realplace::kBarberSet, "barber chair");
        g_real.tattoo = setStands(realplace::kTattooSet, "tattoo chair");
        g_fresh = true;
        if (!settle(p)) why = "its floor does not hold";
        else if (!realInside(p)) why = "the game does not count the player as inside";
    }
    if (!why) return lights(true), true;
    if (ws::exists(p) && !ENTITY::IS_ENTITY_DEAD(p)) ++g_real.fails;
    ws::log("real room: can't be used: %s; %s", why, g_real.fails >= kRealMostFails ? "no more tries until the game is started again, the room is made of props" : "this time the room is made of props");
    realLeave();
    return false;
}

void watchReal() {
    if (g_hold || !g_lit || ws::now() - g_real.lookedAt < 100) return;
    g_real.lookedAt = ws::now();
    const Ped p = ws::me();
    if (!ws::exists(p) || ENTITY::IS_ENTITY_DEAD(p)) return;
    if (INTERIOR::IS_INTERIOR_READY(g_real.id)) {
        if (g_real.lostSince) ws::log("real room: it is back after %llu ms", (unsigned long long)(ws::now() - g_real.lostSince));
        g_real.lostSince = 0;
    } else if (!g_real.lostSince || ws::now() - g_real.lostSince > 2000) {
        if (!g_real.lostSince) ws::log("real room: the game let go of it while the page is open: asked for again");
        g_real.lostSince = ws::now();
        INTERIOR::PIN_INTERIOR_IN_MEMORY(g_real.id);
    }
    const Vector3 c = ENTITY::GET_ENTITY_COORDS(p, FALSE);
    if (std::fabs(c.x - g_real.floor.x) < 30.f && std::fabs(c.y - g_real.floor.y) < 30.f && c.z < g_real.floor.z - 1.f && !g_fresh) {
        ws::log("real room: the player fell through its floor: put back");
        ENTITY::SET_ENTITY_COORDS_NO_OFFSET(p, g_stand, FALSE, FALSE, FALSE, -1.0f);
        ENTITY::FREEZE_ENTITY_POSITION(p, TRUE);
    }
}
#include "sweep.h"
}

void load() {
    g_plan = std::clamp(setting(L"room_plan", 2, "how the white room is built: 2 = the finished one, 1 = the older one of many small pieces, 3 = blinds for walls"), 1, 3);
    g_ahead = setting(L"room_ahead", 1, "1 = the white room is made quietly beforehand so the pages open faster, 0 = only when you open one") != 0;
    loadStudio();
    g_chairs = setting(L"studio_chairs", 1, "1 = salon and tattoo page run at the chairs that stand in the studio room, 0 = in the middle of the room") != 0;
    g_real.on = setting(L"studio_real", 1, "1 = the studio room that is installed as a real place of the game is used when it is there, 0 = always the room made of props") != 0;
    // The game asks the things in that room for bones too, and crashes on one without a skeleton (2.3.0, GitHub issue 44): never without the guard.
    if (g_real.on && !boneguard::on()) g_real.on = false, ws::log("real room: the bone guard is not on, the room could crash the game: not used");
    g_real.bright = std::clamp(setting(L"studio_real_brightness", 0, "how much brighter that real room is shown, 0 (as it is) to 40"), 0, 40);
    g_sweep.wanted = setting(L"studio_opening", 0, "1 = the camera shows the whole real studio room for 3.5 seconds when the wardrobe opens (any key ends it), 0 = off") != 0;
    g_sweep.cam.load();
    char pin[32] = {};
    if (GetEnvironmentVariableA(kRealVar, pin, sizeof pin)) g_real.pinned = atoi(pin), realUnpin();
    std::vector<unsigned long long> taken;
    for (const char* name : {kChairVar, kTattooChairVar, kTattooStoolVar}) {
        char v[80] = {};
        unsigned long long id = 0;
        if (GetEnvironmentVariableA(name, v, sizeof v) && sscanf_s(v, "%llx", &id) == 1) taken.push_back(id);
    }
    FILE* f = _wfopen(stateFile().c_str(), L"r");
    if (!f) return;
    unsigned long pid = 0;
    int lit = 0;
    std::vector<Object> old;
    if (fscanf(f, "%lu %d", &pid, &lit) == 2 && pid == GetCurrentProcessId()) {
        unsigned long long a = 0, b = 0;
        while (fscanf(f, "%llX %llX", &a, &b) == 2) {
            Object e;
            e.a = a, e.b = b;
            if (std::find(taken.begin(), taken.end(), a) == taken.end()) old.push_back(e);
        }
        if (lit) GRAPHICS::CLEAR_TIMECYCLE_MODIFIER(), wind(false), rain(false), g_sunHeld = true, sun(false);
    }
    fclose(f);
    _wremove(stateFile().c_str());
    if (old.empty()) return;
    ws::log("room: %d props of before the reload are taken away", int(old.size()));
    ws::jobs::post([old] {
        for (const Object& e : old) removeOne(e);
    });
}

bool open(const Ped& p) {
    g_pace.mode = BuildPace::Fast;
    if (!cfg::ownRoom) return false;
    if (realKnown()) {
        if (enterReal(p)) return true;
        if (!ws::exists(p) || ENTITY::IS_ENTITY_DEAD(p)) return close(), false;
    }
    ENTITY::FREEZE_ENTITY_POSITION(p, TRUE);
    g_inside = g_hold = true;
    hold(p);
    if (build(p) && ws::exists(p) && !ENTITY::IS_ENTITY_DEAD(p) && settle(p)) {
        lights(true);
        return true;
    }
    close();
    return false;
}
void prepare() {
    if (!cfg::ownRoom || g_inside) return;
    if (realKnown()) return realPin();
    g_pace.mode = BuildPace::Gentle;
    ws::jobs::post([] {
        const Ped p = ws::me();
        if (!g_inside && ws::exists(p) && !ENTITY::IS_ENTITY_DEAD(p)) build(p);
    });
}
void ahead(bool page) {
    g_pageUp = page;
    if (!cfg::ownRoom || !g_ahead) return;
    const double t = clockMs();
    const double gap = g_times.last ? t - g_times.last : 0;
    if (g_watch.running && gap > 0 && gap < 1000) {
        g_times.sum += gap, ++g_times.frames;
        g_times.worst = std::max(g_times.worst, gap);
    }
    g_times.last = t;
    static uint64_t looked = 0;
    if (!page && ws::now() - looked < 100) return;
    looked = ws::now();
    constexpr uint64_t kLoading = 0x6F9A64F38E2B40A7ull, kSwitching = 0xAD6886E212DF34E0ull, kFadedOut = 0x20D007B80AB8D37Full,
                       kCutscene = 0x5729033625EDA6F2ull;
    AheadWatch::Seen w{};
    const Ped p = ws::me();
    w.player = ws::exists(p);
    w.dead = w.player && ENTITY::IS_ENTITY_DEAD(p);
    w.loading = vh::invoke<bool>(kLoading);
    w.switching = vh::invoke<bool>(kSwitching);
    w.black = vh::invoke<bool>(kFadedOut);
    w.cutscene = vh::invoke<bool>(kCutscene);
    w.page = page || g_inside;
    w.busy = g_building;
    static uint64_t first = 0;
    if (!first && w.player) first = ws::now();
    static bool told = false;
    if (!told && !g_watch.started && first && ws::now() - first > 120000) {
        told = true;
        ws::log("room: not made ahead yet after two minutes: loading %d, switch %d, black %d, cutscene %d, page %d", w.loading, w.switching, w.black, w.cutscene, w.page);
    }
    switch (g_watch.step(w, ws::now())) {
    case AheadWatch::Nothing: return;
    case AheadWatch::Stop:
        if (g_pace.mode == BuildPace::Ahead) g_pace.mode = BuildPace::Stopped;
        return;
    case AheadWatch::Start:
        if (realKnown()) return g_watch.ended(true);
        break;
    }
    g_building = true;
    g_pace.mode = BuildPace::Ahead;
    ws::jobs::post([] {
        const Ped p = ws::me();
        if (g_pace.mode == BuildPace::Ahead && !g_inside && ws::exists(p) && !ENTITY::IS_ENTITY_DEAD(p)) build(p);
        else g_building = false, g_watch.ended(false);
    });
}
void close() {
    g_hold = g_inside = false;
    g_sweep.end("the room is left");
    lights(false);
    if (g_real.in) realLeave();
}
bool real() { return g_real.in; }
bool chairInSet(Place what) { return g_real.in && (what == Place::Barber ? g_real.barber : g_real.tattoo); }
void sweep() { g_sweep.ask(); }
bool inside() { return g_inside; }
void middle(const Ped& p) {
    if (!g_inside || g_fresh || !ws::exists(p)) return;
    const Vector3 c = ENTITY::GET_ENTITY_COORDS(p, FALSE);
    if (std::fabs(c.x - g_stand.x) + std::fabs(c.y - g_stand.y) + std::fabs(c.z - g_stand.z) < 0.05f) return;
    ENTITY::SET_ENTITY_COORDS_NO_OFFSET(p, g_stand, FALSE, FALSE, FALSE, -1.0f);
    ENTITY::SET_ENTITY_HEADING(p, 0.f);
    ENTITY::FREEZE_ENTITY_POSITION(p, TRUE);
}
bool lend(Place what, const Ped& p, Seat* s) {
    *s = Seat{};
    const char* const name = what == Place::Barber ? "salon" : "tattoo page";
    if (!g_inside || !ws::exists(p)) return false;
    const char* why = "switched off (studio_chairs=0)";
    if (g_chairs) why = g_real.in ? chairOfReal(what, s) : chairOfProps(what, s);
    if (!why) {
        ENTITY::SET_ENTITY_COORDS_NO_OFFSET(p, vec(s->at[0], s->at[1], s->at[2] + kBody), FALSE, FALSE, FALSE, -1.0f);
        ENTITY::SET_ENTITY_HEADING(p, s->heading);
        ENTITY::FREEZE_ENTITY_POSITION(p, TRUE);
        WAIT(0);
        const Vector3 c = ws::exists(p) ? ENTITY::GET_ENTITY_COORDS(p, FALSE) : Vector3{};
        if (std::fabs(c.x - s->at[0]) + std::fabs(c.y - s->at[1]) + std::fabs(c.z - s->at[2] - kBody) > 0.1f) why = "the player could not be put to its chair";
        else if (!s->fromSet && !ws::exists(s->chair)) why = "its chair went away";
    }
    if (why) {
        ws::log("studio chairs: the %s runs in the middle of the room: %s", name, why);
        *s = Seat{};
        middle(p);
        return false;
    }
    g_lent.clear();
    for (const Object& e : {s->chair, s->stool})
        if (e.valid()) g_lent.push_back(e);
    s->on = true;
    ws::log("studio chairs: the %s runs at the chair in its corner, %.2f %.2f from the middle, heading %.0f%s", name, s->x, s->y, s->heading / kRadians, s->fromSet ? ", out of the room's entity set" : what == Place::Tattoo && !s->stool.valid() ? ", no stool stands there" : "");
    return true;
}
void giveBack(Seat* s) {
    const bool roomThere = std::any_of(g_made.begin(), g_made.end(), [](const Made& m) { return m.p.group == room_plan::SOLID && ws::exists(m.e); });
    for (const Object& e : {s->chair, s->stool}) {
        const auto it = std::find_if(g_made.begin(), g_made.end(), [&](const Made& m) { return e.valid() && m.e == e; });
        if (it == g_made.end()) continue;
        if (!ws::exists(e)) {
            ws::log("studio chairs: %s is gone after the page%s", nameOf(it->p.key), roomThere ? ": it is made again" : "");
            if (roomThere) {
                if (g_rest.empty()) g_restTimes = {}, g_restFrames = {};
                g_rest.insert(g_rest.begin(), it->p);
            }
            g_made.erase(it);
            continue;
        }
        const bool ours = vh::invoke<bool>(0xB24B442EEC7E6F09ull, e, TRUE);
        const bool stood = stands(*it);
        ENTITY::SET_ENTITY_AS_MISSION_ENTITY(e, TRUE, TRUE);
        ENTITY::SET_ENTITY_VISIBLE(e, TRUE);
        ENTITY::SET_ENTITY_COLLISION(e, FALSE, FALSE, FALSE);
        put(*it);
        ws::detail("studio chairs: %s is back in the room (%s, %s)", nameOf(it->p.key), ours ? "still ours" : "the game had let go of it: claimed again", stood ? "it had not moved" : "it had moved");
    }
    g_lent.clear();
    *s = Seat{};
}
bool making() { return g_building || g_restBusy || (g_restGo && !g_rest.empty()); }
int props() { return int(g_made.size()); }
bool madeAhead() { return cfg::ownRoom && g_ahead && !g_real.id; }
bool byTheGame() { return cfg::ownRoom && g_real.id; }

void tick() {
    if (g_studio) watchRest();
    if (g_hold) {
        const Ped p = ws::me();
        if (ws::exists(p) && !ENTITY::IS_ENTITY_DEAD(p)) hold(p);
    }
    if (g_real.pinned && !g_inside && ws::now() - g_real.pinnedAt > 60000) realUnpin();
    if (g_real.in) {
        watchReal();
        g_sweep.tick();
    }
    if (!g_lit) return;
    if (g_real.in) {
        if (g_real.bright <= 0) return;
    } else if (g_studio && !g_file.lights.empty())
        for (const room_file::Light& l : g_file.lights) GRAPHICS::DRAW_LIGHT_WITH_RANGE(world(l.at), l.r, l.g, l.b, l.range, l.strength);
    else for (const V& l : room_plan::lights()) GRAPHICS::DRAW_LIGHT_WITH_RANGE(world(l), 255, 250, 242, kOurRange, kOurLight);
    if (ws::now() - g_modifierAt < 500) return;
    g_modifierAt = ws::now();
    const int now = GRAPHICS::GET_TIMECYCLE_MODIFIER_INDEX();
    if (now == g_modifier) return;
    ws::log("room: the brightness was changed by something else (index %d, ours %d): set again", now, g_modifier);
    brighter();
}
void hurry() { g_pace.mode = BuildPace::Fast; }
void rest() {
    g_pace.mode = BuildPace::Stopped;
    if (!g_inside) realUnpin();
}
void helperMain() {
    while (!instance::running()) WAIT(500);
    for (;; WAIT(0)) {
        perf::Scope perfScope(perf::kRoomHelper);
        while (!g_todo.empty() && g_pace.mayTake(g_atWork, ws::now())) {
            const Piece p = g_todo.back();
            g_todo.pop_back();
            ++g_atWork;
            if (!make(p)) ++g_failed;
            --g_atWork;
            if (g_pace.mode == BuildPace::Gentle) ++g_gentle;
            if (g_pace.mode == BuildPace::Ahead) ++g_times.made;
            g_pace.made(ws::now());
        }
        if (!g_rest.empty() && g_restGo && !g_restBusy && !g_building && g_todo.empty() && !g_atWork && ws::now() - g_restLast >= (g_inside ? kRestInside : kRestOutside)) makeRest();
    }
}
}
