// Wardrobe Studio: the wardrobe's own room. All rights reserved.

// 48 of the game's props (172 with room_plan=1) make a closed white room under open country, 60 m down. It is made quietly in the world once a
// save has loaded, or at the first visit, and stays until the game closes; every visit makes only what is missing.
// Object creation: third_party/kerosene, from Kerosene (MIT).
#include "buildpace.h"
#include "room.h"

#include <algorithm>
#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <map>
#include <vector>

#include "config.h"
#include "inifile.h"
#include "instance.h"
#include "room_plan.h"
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
constexpr float kDiscTop = 0.0255f;
constexpr float kDrop = 0.10f;
constexpr float kOurLight = 4.f, kOurRange = 9.f;
constexpr uint64_t kBuildMs = 8000;

constexpr const char* kBrighter = "MISSION_Coastguard_Cargoship_C1";
constexpr uint64_t kRequestModel = 0x9DB903CF05D701C5ull, kModelLoaded = 0x622A2E49ED7C4747ull, kModelRelease = 0xD742B065B5269106ull,
                   kModelBox = 0x2FAB58182347222Aull, kSetModifier = 0xDF6B189FEBC2F881ull;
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
Vector3 world(V p) { return vec(kFloor.x + p.x, kFloor.y + p.y, kFloor.z + p.z); }
Vector3 standing() { return vec(kFloor.x, kFloor.y, kFloor.z + kBody + kDrop); }

std::wstring stateFile() { return ws::moduleDir() + L"WardrobeStudio_room.state"; }
void keep() {
    if (FILE* f = _wfopen(stateFile().c_str(), L"w")) {
        fprintf(f, "%lu %d\n", GetCurrentProcessId(), int(g_lit));
        for (const Made& m : g_made) fprintf(f, "%llX %llX\n", (unsigned long long)m.e.a, (unsigned long long)m.e.b);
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
Vector3 originOf(const Made& m) {
    const V d = room_plan::turn(m.middle, m.p.pitch, m.p.yaw);
    return world({m.p.at.x - d.x, m.p.at.y - d.y, m.p.at.z - d.z});
}

bool stands(const Made& m) {
    if (!ws::exists(m.e)) return false;
    const Vector3 c = ENTITY::GET_ENTITY_COORDS(m.e, FALSE), want = originOf(m);
    if (std::fabs(c.x - want.x) + std::fabs(c.y - want.y) + std::fabs(c.z - want.z) > 0.05f) return false;
    for (const V a : {V{1, 0, 0}, V{0, 0, 1}}) {
        const Vector3 q = ENTITY::GET_OFFSET_FROM_ENTITY_IN_WORLD_COORDS(m.e, vec(a.x, a.y, a.z));
        const V w = room_plan::turn(a, m.p.pitch, m.p.yaw);
        if (std::fabs(q.x - c.x - w.x) + std::fabs(q.y - c.y - w.y) + std::fabs(q.z - c.z - w.z) > 0.05f) return false;
    }
    return true;
}
void put(const Made& m) {
    ENTITY::SET_ENTITY_COORDS_NO_OFFSET(m.e, originOf(m), FALSE, FALSE, FALSE, -1.0f);
    ENTITY::SET_ENTITY_ROTATION(m.e, vec(m.p.pitch * kRadians, 0, m.p.yaw * kRadians), 2, TRUE);
    ENTITY::FREEZE_ENTITY_POSITION(m.e, TRUE);
}
bool ofLargePlan(uint64_t key) { return key == room_plan::kRug || key == room_plan::kBlind || key == room_plan::kGate; }
bool make(const Piece& p) {
    Made m;
    const uint64_t key = modelOf(p.key);
    m.p = p, m.middle = g_middle[key];
    std::string why;
    if (!vspawn::object(key, originOf(m), &m.e, &why) || !ws::exists(m.e)) {
        ws::log("room: a prop (%016llX) was not made: %s", (unsigned long long)key, why.c_str());
        if (ofLargePlan(key)) g_planBad = true;
        if (key != room_plan::kSheet) return false;
        g_fullSheets = true;
        return loadModel(room_plan::kSheetFull, ws::now() + 2500) && make(p);
    }
    ENTITY::SET_ENTITY_AS_MISSION_ENTITY(m.e, TRUE, TRUE);
    put(m);
    ENTITY::SET_ENTITY_VISIBLE(m.e, p.group != room_plan::SOLID);
    if (p.group == room_plan::SOLID) ENTITY::SET_ENTITY_COLLISION(m.e, TRUE, TRUE, FALSE);
    if (p.group == room_plan::PANEL || p.group == room_plan::LAMP) ENTITY::_SET_ENTITY_LIGHTS_ENABLED(m.e, TRUE);
    g_made.push_back(m);
    return true;
}
bool same(const Piece& a, const Piece& b) { return a.key == b.key && a.at.x == b.at.x && a.at.y == b.at.y && a.at.z == b.at.z; }

bool g_fresh = true;
Vector3 g_stand{};
bool buildPlan(const Ped& p) {
    const uint64_t t = ws::now();
    uint64_t until = t + kBuildMs;
    g_gentle = 0;
    const std::vector<Piece> plan = room_plan::room(g_plan);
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
    if (!g_fullSheets && std::find(keys.begin(), keys.end(), room_plan::kSheet) != keys.end() && !loadModel(room_plan::kSheet, std::min(until, t + 2500))) {
        g_fullSheets = true;
        until = ws::now() + kBuildMs;
        ws::log("room: the plain sheet is not there: the full one is taken (its wall can change its look for a moment)");
    }
    for (const uint64_t k : keys) {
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
            ws::log("room: making it ahead, quietly: %d props to make, plan %d", int(todo.size()), g_plan);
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
            if (!stands(m)) {
                ++wrong;
                if (ws::exists(m.e)) put(m);
            }
        if (!wrong || ws::now() - from > 1500) break;
    }
    if (kept != before || !todo.empty()) keep();
    g_fresh |= !todo.empty();
    const bool whole = !wrong && g_made.size() == plan.size();
    if (g_pace.mode != BuildPace::Ahead || (!whole && !g_planBad)) ws::log("room: %s in %llu ms: %d of %d props (%d stood already, %d had gone, %d made slowly behind the box), %d not in place, plan %d%s", whole ? "ready" : g_pace.mode == BuildPace::Stopped ? "put off" : "NOT whole",
            (unsigned long long)(ws::now() - t), int(g_made.size()), int(plan.size()), int(kept), int(before - kept), g_gentle, wrong, g_plan, g_plan != 1 ? "" : g_fullSheets ? ", full sheets" : ", plain sheets");
    return whole;
}
bool build(const Ped& p) {
    g_building = true;
    g_planBad = false;
    bool whole = buildPlan(p);
    if (g_planBad && g_plan != 1 && g_pace.mode != BuildPace::Stopped) {
        ws::log("room: plan %d can't be made in this game: the old room of many sheets (room_plan=1) is made instead", g_plan);
        const std::vector<Piece> old = room_plan::room(g_plan = 1);
        std::vector<Made> keep;
        for (const Made& m : g_made)
            if (std::any_of(old.begin(), old.end(), [&](const Piece& q) { return same(q, m.p); })) keep.push_back(m);
            else removeOne(m.e);
        g_made = keep;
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
    GRAPHICS::SET_TIMECYCLE_MODIFIER_STRENGTH(float(cfg::roomBrightness) / 20.f);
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
void lights(bool on) {
    if (on == g_lit) return;
    g_lit = on;
    wind(on);
    rain(on);
    if (on) {
        const int other = GRAPHICS::GET_TIMECYCLE_MODIFIER_INDEX();
        if (other != -1) ws::log("room: another timecycle modifier (index %d) was on; it is replaced", other);
        brighter();
        g_modifierAt = ws::now();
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
    while (still < 6 && ws::now() - t < 1500 && ws::exists(p)) {
        WAIT(0);
        const float z = ENTITY::GET_ENTITY_COORDS(p, FALSE).z;
        if (z < kFloor.z + kBody - 0.5f) break;
        still = std::fabs(z - last) < 0.002f && ws::now() - t > 200 ? still + 1 : 0;
        last = z;
    }
    if (!ws::exists(p)) return false;
    ENTITY::FREEZE_ENTITY_POSITION(p, TRUE);
    Vector3 c = ENTITY::GET_ENTITY_COORDS(p, FALSE);
    const float over = c.z - kBody - kFloor.z;
    const bool ok = over > -0.3f && over < 0.4f && std::fabs(c.x - kFloor.x) < 1.f && std::fabs(c.y - kFloor.y) < 1.f;
    ws::log("room: the player stands %.3f m over the floor after %llu ms%s", over, (unsigned long long)(ws::now() - t), ok ? "" : ": NOT held by the room");
    if (!ok) return false;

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
}

void load() {
    g_plan = std::clamp(setting(L"room_plan", 2, "how the white room is built: 2 = the finished one, 1 = the older one of many small pieces, 3 = blinds for walls"), 1, 3);
    g_ahead = setting(L"room_ahead", 1, "1 = the white room is made quietly beforehand so the pages open faster, 0 = only when you open one") != 0;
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
            old.push_back(e);
        }
        if (lit) GRAPHICS::CLEAR_TIMECYCLE_MODIFIER(), wind(false), rain(false);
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
    g_pace.mode = BuildPace::Gentle;
    ws::jobs::post([] {
        const Ped p = ws::me();
        if (!g_inside && ws::exists(p) && !ENTITY::IS_ENTITY_DEAD(p)) build(p);
    });
}
void ahead(bool page) {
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
    case AheadWatch::Start: break;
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
    lights(false);
}
bool inside() { return g_inside; }

void tick() {
    if (g_hold) {
        const Ped p = ws::me();
        if (ws::exists(p) && !ENTITY::IS_ENTITY_DEAD(p)) hold(p);
    }
    if (!g_lit) return;
    for (const V& l : room_plan::lights()) GRAPHICS::DRAW_LIGHT_WITH_RANGE(world(l), 255, 250, 242, kOurRange, kOurLight);
    if (ws::now() - g_modifierAt < 500) return;
    g_modifierAt = ws::now();
    const int now = GRAPHICS::GET_TIMECYCLE_MODIFIER_INDEX();
    if (now == g_modifier) return;
    ws::log("room: the brightness was changed by something else (index %d, ours %d): set again", now, g_modifier);
    brighter();
}
void hurry() { g_pace.mode = BuildPace::Fast; }
void rest() { g_pace.mode = BuildPace::Stopped; }
void helperMain() {
    while (!instance::running()) WAIT(500);
    for (;; WAIT(0))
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
}
}
