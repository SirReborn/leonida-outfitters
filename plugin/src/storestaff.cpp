// Wardrobe Studio: the cashier and the manager of our own store. All rights reserved.

#include "storestaff.h"

#include <cmath>
#include <cstdio>
#include <cstring>

#include "common.h"
#include "config.h"
#include "homewardrobe.h"
#include "nativeshop.h"
#include "salon.h"
#include "staffdress.h"
#include "staffrule.h"
#include "studio.h"
#include "tattoopage.h"
#include "third_party/kerosene/spawn.h"

namespace storestaff {
namespace {
using namespace staff;
constexpr uint64_t kInteriorByName = 0xABBC7BD3B2060572ull,
    kSetRole = 0x575318448FBD32EAull, kGetRole = 0xD2089D29DD0ED348ull,
    kTrespassing = 0xC5A271146D698CDFull, kMakeReport = 0x9D19D207FE70CF28ull,
    kIncident = 0xF0A0B942B6F71A39ull,
    kAreaByHash = 0x07DF407B3A0722FFull, kInArea = 0xAEB48D53CC973E22ull,
    kBlockedResponses = 0x29EE980A60D27C04ull,
    kRequestModel = 0x9DB903CF05D701C5ull, kModelLoaded = 0x622A2E49ED7C4747ull, kModelDone = 0xD742B065B5269106ull, kModelOf = 0x6DEF2C9A2589560Cull,
    kGoal = 0x5BCEDE49ECAADB25ull, kWantedLevel = 0xF6740262543ACD06ull;
constexpr uint64_t kLoading[] = {0x24BA3073F323F757ull, 0x6F9A64F38E2B40A7ull};
constexpr uint64_t kSwitch = 0xAD6886E212DF34E0ull, kScene = 0x5729033625EDA6F2ull,
    kSphereSeen = 0x05D67639D16BE4A0ull,
    kGameplayCam = 0xB7CB1BED799F158Eull, kOnScreen = 0x272487E09EC3EA2Aull;
constexpr int kStoryFlow = int(0x21C9DE02u), kGameFlow = int(0x621C3BD5u);
constexpr uint32_t kStandShopkeeper = 0x2380A8BFu, kLawFaction = 0;
const char* const kVar = "WARDROBESTUDIO_STORE_STAFF";

struct Person {
    Shift shift;
    Ped ped{};
    Body body;
    int health = 0, role = -1;
    bool fled = false, fought = false, used = false;
    Return back;
};
Person g_who[kPeople];
struct Order { bool on = false; unsigned run = 0; } g_order[kPeople];
unsigned g_run[kPeople] = {};
bool g_making = false;
Watch g_watch;
LawBook g_law;
uint64_t g_slow = 0, g_fast = 0;
Clearing g_clearing;
Clear g_clearFor = Clear::No;
int g_signs = -1, g_signLines = 0;
int g_zone = -1, g_interior = 0, g_trespass = -1, g_area = 0, g_areaTries = 0;
bool g_known = false, g_told = false, g_shot = false, g_visit = false, g_inArea = false;

Vector3 vec(const float p[3]) {
    Vector3 v{};
    v.x = p[0], v.y = p[1], v.z = p[2];
    return v;
}
bool yes(uint64_t native) { return vh::invoke<bool>(native); }
const char* yn(bool b) { return b ? "yes" : "no"; }

void remember() {
    std::string s;
    for (const Person& p : g_who)
        if (p.ped.valid()) s += ws::fmt("%llx %llx ", (unsigned long long)p.ped.a, (unsigned long long)p.ped.b);
    SetEnvironmentVariableA(kVar, s.empty() ? nullptr : s.c_str());
}
bool oneOfOurs(const Entity& e) {
    const uint64_t m = ws::exists(e) ? vh::invoke<uint64_t>(kModelOf, e) : 0;
    for (const Post& p : kPosts)
        if (m == p.model) return true;
    return false;
}

bool erase(const Ped& ped) {
    if (!ws::exists(ped)) return true;
    ENTITY::SET_ENTITY_AS_MISSION_ENTITY(ped, TRUE, TRUE);
    Entity ref = ped;
    PED::DELETE_PED(reinterpret_cast<Any>(&ref));
    if (!ws::exists(ped)) return true;
    ref = ped;
    ENTITY::DELETE_ENTITY(reinterpret_cast<Any>(&ref));
    return !ws::exists(ped);
}
Ped g_going[kPeople * 2] = {};
void remove(Ped& ped) {
    if (ped.valid() && !erase(ped)) {
        ENTITY::SET_ENTITY_VISIBLE(ped, FALSE);
        for (Ped& g : g_going)
            if (!g.valid()) { g = ped; break; }
    }
    ped = Ped{};
    remember();
}

bool stale(int i, unsigned run) { return g_run[i] != run; }
template <class F> bool until(uint64_t ms, int i, unsigned run, F done) {
    for (const uint64_t t0 = ws::now(); ws::now() - t0 < ms; WAIT(0)) {
        if (stale(i, run)) return false;
        if (done()) return true;
    }
    return false;
}
void dress(const Ped& ped, int i, unsigned run) {
    const Outfit& o = *kPosts[i].wear;
    staffdress::Key keys[8];
    int n = 0, on = 0;
    for (int k = 0; k < 8 && o.wear[k].item; ++k) {
        std::string why;
        if (!staffdress::key(ped, o.wear[k].item, o.wear[k].style, &keys[k], &why)) {
            ws::log("staff: %s: piece %08X is left out: %s", kPosts[i].say, o.wear[k].item, why.c_str());
            continue;
        }
        staffdress::request(keys[k]), ++n;
    }
    if (!n) return ws::log("staff: %s keeps the clothes of the model", kPosts[i].say);
    until(5000, i, run, [&] {
        for (const auto& k : keys)
            if (k.lo && staffdress::loaded(k) == 0) return false;
        return true;
    });
    if (stale(i, run)) return;
    for (const uint32_t item : o.off) staffdress::takeOff(ped, item);
    for (const auto& k : keys)
        if (k.lo && staffdress::loaded(k) == 1 && staffdress::wear(ped, k)) ++on;
    ws::log("staff: %s wears the %s: %d of %d pieces taken", kPosts[i].say, o.say, on, n);
}
Ped make(int i, unsigned run) {
    const Post& p = kPosts[i];
    vh::invoke<void>(kRequestModel, p.model, FALSE);
    if (!until(6000, i, run, [&] { return vh::invoke<bool>(kModelLoaded, p.model); })) {
        if (!stale(i, run)) ws::log("staff: %s: the model did not load in 6 s: not this visit", p.say);
        vh::invoke<void>(kModelDone, p.model);
        return Ped{};
    }
    const float in[3] = {p.x, p.y, 0.05f};
    float at[3];
    toWorld(in, at);
    Ped ped{};
    std::string why;
    const bool ok = vspawn::ped(p.model, vec(at), heading(p), &ped, &why);
    vh::invoke<void>(kModelDone, p.model);
    if (!ok || !ws::exists(ped)) return ws::log("staff: %s could not be made: %s: not this visit", p.say, why.c_str()), Ped{};
    ENTITY::SET_ENTITY_AS_MISSION_ENTITY(ped, TRUE, TRUE);
    g_who[i].ped = ped;
    remember();
    if (stale(i, run)) return ped;
    dress(ped, i, run);
    until(3000, i, run, [&] { return !ws::exists(ped) || PED::IS_PED_READY_TO_RENDER(ped); });
    if (stale(i, run) || !ws::exists(ped)) return ped;
    ENTITY::SET_ENTITY_HEADING(ped, heading(p));
    ENTITY::SET_ENTITY_VISIBLE(ped, TRUE);
    PED::SET_BLOCKING_OF_NON_TEMPORARY_EVENTS(ped, FALSE);
    vh::invoke<void>(kBlockedResponses, ped, uint64_t(0));
    TASK::TASK_START_SCENARIO_AT_POSITION(ped, kStandShopkeeper, vec(at), heading(p), -1, FALSE, TRUE, 0, -1.0f, FALSE);
    return ped;
}
void giveRole(int i) {
    Person& w = g_who[i];
    if (!ws::exists(w.ped)) return;
    vh::invoke<void>(kSetRole, w.ped, kPosts[i].role, g_area);
    w.role = int(vh::invoke<uint32_t>(kGetRole, w.ped));
    ws::log("staff: %s has role %d (asked for %d) for area %d", kPosts[i].say, w.role, kPosts[i].role, g_area);
}

bool pageUp() { return nativeshop::busy() || homewardrobe::busy() || salon::busy() || tattoopage::busy() || studio::away(); }
void findArea() {
    if (g_area || g_areaTries >= 20) return;
    ++g_areaTries;
    g_area = vh::invoke<int>(kAreaByHash, kArea);
    const int other = SCRIPT::VI_GET_SCRIPT_AREA_BY_NAME(int(kArea));
    if (g_area || other) {
        ws::log("staff: the store's area is there: %d (the other way to ask says %d)", g_area, other);
        if (!g_area) g_area = other;
        for (int i = 0; i < kPeople; ++i)
            if (g_who[i].shift.works()) giveRole(i);
    } else if (g_areaTries == 20)
        ws::log("staff: the game does not name an area of our store: either the area data is not installed or it is not listed by name; roles are set without one");
}

Signs signs() {
    Signs s;
    s.change = yes(kSwitch), s.scene = yes(kScene);
    s.story = vh::invoke<bool>(kGoal, kStoryFlow), s.game = vh::invoke<bool>(kGoal, kGameFlow);
    s.gameplayCam = yes(kGameplayCam);
    s.seen = g_zone >= 0;
    for (const Person& p : g_who)
        if (!s.seen && ws::exists(p.ped)) s.seen = vh::invoke<bool>(kOnScreen, p.ped);
    const int now = int(s.change) | int(s.scene) << 1 | int(s.story) << 2 | int(s.game) << 3;
    if (now != g_signs && (now || g_signs > 0) && g_signLines < 40) {
        ++g_signLines;
        ws::log("staff: the game says: change of character %s, scene %s, mission (21C9DE02) %s, game context (621C3BD5) %s; ordinary camera %s, staff seen %s%s", yn(s.change), yn(s.scene),
                yn(s.story), yn(s.game), yn(s.gameplayCam), yn(s.seen), now == 8 ? ": the last one does not count, they stay" : "");
    }
    g_signs = now;
    return s;
}
const char* text(Clear c) {
    return c == Clear::Change ? "a change of character" : c == Clear::Scene ? "a cutscene (5729033625EDA6F2, not the ordinary camera)" : "a mission (goal context 21C9DE02), and nobody sees it";
}
void drop(int i, const char* why) {
    ++g_run[i];
    g_order[i].on = false;
    if (g_who[i].ped.valid()) ws::log("staff: %s taken away: %s", kPosts[i].say, why), remove(g_who[i].ped);
    g_who[i].body = Body{};
    g_who[i].fled = g_who[i].fought = g_who[i].used = false;
    g_who[i].back.clear();
}
const char* text(Why w) {
    switch (w) {
    case Why::Far: return "the player is far away";
    case Why::Busy: return text(g_clearFor);
    case Why::Loading: return "a save is being loaded";
    case Why::Gone: return "gone, not by us: nobody new in this visit";
    case Why::Died: return "dead: nobody new before the next day";
    case Why::Left: return "ran out of the store: nobody new before the next day";
    case Why::Fell: return "is no longer in the store: nobody new before the next day";
    default: return "";
    }
}
void slowLook(const float pos[3], uint64_t now) {
    Around a;
    a.now = now;
    a.dist = distance(pos);
    a.loading = yes(kLoading[0]) || yes(kLoading[1]);
    if (a.dist < kFar || g_visit) {
        const Signs s = signs();
        g_clearFor = g_clearing.look(s, now);
        a.busy = g_clearFor != Clear::No;
        a.wait = s.any();
        a.day = (CLOCK::GET_CLOCK_YEAR() * 13 + CLOCK::GET_CLOCK_MONTH()) * 32 + CLOCK::GET_CLOCK_DAY_OF_MONTH();
        const int id = vh::invoke<int>(kInteriorByName, kInterior);
        const bool ready = id > 0 && INTERIOR::IS_VALID_INTERIOR(id) && INTERIOR::IS_INTERIOR_READY(id);
        if (id != g_interior || ready != g_known) {
            if (id <= 0) ws::log("staff: our store is not installed (the game knows no such interior): nobody is made");
            else ws::log("staff: the store is interior %d, loaded: %s", id, yn(ready));
            g_interior = id, g_known = ready;
        } else if (id <= 0 && !g_told) ws::log("staff: our store is not installed (the game knows no such interior): nobody is made"), g_told = true;
        a.store = ready && !g_making && !pageUp();
    }
    for (Ped& g : g_going)
        if (g.valid() && erase(g)) g = Ped{};
    for (int i = 0; i < kPeople; ++i) {
        Person& w = g_who[i];
        const bool had = w.shift.have();
        switch (w.shift.look(a, w.body)) {
        case Do::Make:
            ws::log("staff: %s is made (visit begins, %.0f m away, day %d)", kPosts[i].say, a.dist, a.day);
            g_order[i] = {true, ++g_run[i]};
            break;
        case Do::Remove: drop(i, text(w.shift.why)); break;
        case Do::Nothing:
            if (w.shift.why == Why::Far || w.shift.why == Why::Loading) drop(i, text(w.shift.why));
            else if (w.shift.why != Why::None) {
                ws::log("staff: %s: %s", kPosts[i].say, text(w.shift.why));
                if (had && !w.shift.have()) drop(i, text(w.shift.why));
            }
            break;
        }
    }
    const bool visit = g_who[0].shift.visit();
    if (visit != g_visit || a.loading) {
        g_visit = visit;
        g_watch.clear(), g_law.clear();
        g_area = g_areaTries = 0, g_trespass = -1, g_zone = -1, g_inArea = false;
        g_signLines = 0;
    }
    if (visit && g_known) findArea();
}
void bodies(const Ped& me, Seen& s) {
    for (int i = 0; i < kPeople; ++i) {
        Person& w = g_who[i];
        if (!w.shift.have()) continue;
        Body b;
        b.there = ws::exists(w.ped);
        if (b.there) {
            b.dead = ENTITY::IS_ENTITY_DEAD(w.ped);
            const Vector3 c = ENTITY::GET_ENTITY_COORDS(w.ped, FALSE);
            const float at[3] = {c.x, c.y, c.z};
            b.inside = b.dead || zoneAt(at) >= 0;
            b.fleeing = !b.dead && PED::IS_PED_FLEEING(w.ped);
            const bool fight = !b.dead && PED::IS_PED_IN_COMBAT(w.ped, me), used = !b.dead && PED::IS_PED_USING_ANY_SCENARIO(w.ped, FALSE);
            if (b.fleeing != w.fled) ws::log("staff: (a) %s %s", kPosts[i].say, b.fleeing ? "runs away: the game's own reaction" : "no longer runs");
            if (fight != w.fought) ws::log("staff: (a) %s %s", kPosts[i].say, fight ? "fights the player: the game's own reaction" : "no longer fights");
            if (used != w.used) ws::log("staff: %s %s", kPosts[i].say, used ? "stands at work" : "has stopped working (reacts, or was pushed)");
            w.fled = b.fleeing, w.fought = fight, w.used = used;
            s.dead[i] = b.dead;
            s.hurt[i] = ENTITY::HAS_ENTITY_BEEN_DAMAGED_BY_ENTITY(w.ped, me, TRUE, TRUE);
            s.aimed[i] = !b.dead && PLAYER::IS_PLAYER_FREE_AIMING_AT_ENTITY(PLAYER::GET_PLAYER_INDEX(), w.ped);
            s.able[i] = !b.dead && w.shift.works();
        }
        w.body = b;
    }
}

void work(int i, bool walk) {
    const Post& p = kPosts[i];
    const Ped& ped = g_who[i].ped;
    const float in[3] = {p.x, p.y, 0.05f};
    float at[3];
    toWorld(in, at);
    TASK::CLEAR_PED_TASKS(ped, TRUE, FALSE);
    if (!walk) ENTITY::SET_ENTITY_COORDS(ped, vec(at), FALSE, FALSE, TRUE, FALSE, -1.0f), ENTITY::SET_ENTITY_HEADING(ped, heading(p));
    TASK::TASK_START_SCENARIO_AT_POSITION(ped, kStandShopkeeper, vec(at), heading(p), -1, FALSE, walk ? FALSE : TRUE, 0, -1.0f, FALSE);
}
void backToWork(const Ped& me, const float pos[3], const Seen& s) {
    const bool wanted = vh::invoke<int>(kWantedLevel, PLAYER::GET_PLAYER_INDEX()) > 0;
    const bool rough = wanted || s.shot || PED::IS_PED_IN_MELEE_COMBAT(me) || PED::IS_PED_SHOOTING(me);
    for (int i = 0; i < kPeople; ++i) {
        Person& w = g_who[i];
        At a;
        a.now = s.now;
        a.able = w.shift.works() && w.body.there && !w.body.dead && ws::exists(w.ped);
        if (a.able) {
            const Vector3 c = ENTITY::GET_ENTITY_COORDS(w.ped, FALSE);
            const float in[3] = {kPosts[i].x, kPosts[i].y, 1.f};
            float post[3];
            toWorld(in, post);
            const bool by = std::hypot(c.x - pos[0], c.y - pos[1]) < 25.f;
            a.busy = w.fled || w.fought || s.aimed[i] || PED::IS_PED_RAGDOLL(w.ped) || PED::IS_PED_IN_MELEE_COMBAT(w.ped) || (by && rough);
            a.working = w.used;
            a.off = std::hypot(c.x - post[0], c.y - post[1]);
            a.seen = vh::invoke<bool>(kOnScreen, w.ped) || vh::invoke<bool>(kSphereSeen, vec(post), 1.0f) || std::hypot(post[0] - pos[0], post[1] - pos[1]) < 2.f;
        }
        switch (w.back.look(a)) {
        case Go::Walk:
            ws::log("staff: %s is calm, %.1f m off the post: walks back (%d of %d)", kPosts[i].say, a.off, w.back.walks(), Return::kWalks);
            work(i, true);
            break;
        case Go::Put:
            ws::log("staff: %s did not get back, %.1f m off the post: put there, nobody looks", kPosts[i].say, a.off);
            work(i, false);
            break;
        case Go::Back: ws::log("staff: %s is back at work", kPosts[i].say); break;
        case Go::Nothing: break;
        }
    }
}
void report(const Word& w, const Ped& me) {
    Report rec;
    uint8_t* r = rec.r;
    const Ped& by = g_who[w.by].ped;
    const int none = -1;
    memcpy(r + 0x18, w.at, 12);
    memcpy(r + 0x28, &kRules[w.crime].name, 4);
    memcpy(r + 0x2C, &me, 16);
    memcpy(r + 0x3C, &by, 16);
    memcpy(r + 0x8C, &none, 4);
    r[0x92] = 1;
    const bool taken = vh::invoke<bool>(kMakeReport, by, reinterpret_cast<uint64_t>(r));
    if (taken) g_law.reported(ws::now());
    ws::log("staff: (b) the %s REPORTS: %s (%08X): the game %s it", kPosts[w.by].say, kRules[w.crime].say, kRules[w.crime].name, taken ? "took" : "did NOT take");
}
void fastLook(const Ped& me, const float pos[3], uint64_t now) {
    Seen s;
    s.now = now;
    s.zone = zoneAt(pos);
    s.shot = g_shot, g_shot = false;
    s.armed = WEAPON::IS_PED_ARMED(me, 7);
    bodies(me, s);
    backToWork(me, pos, s);
    if (s.zone != g_zone) {
        ws::log("staff: the player is %s%s, room %08X", s.zone < 0 ? "out of the store" : kZones[s.zone].say, s.zone >= 0 && kZones[s.zone].off ? " (OFF LIMITS)" : "", INTERIOR::GET_ROOM_KEY_FROM_ENTITY(me));
        g_zone = s.zone;
    }
    const int t = vh::invoke<bool>(kTrespassing, me, 7);
    if (t != g_trespass) {
        if (g_trespass >= 0 || t) ws::log("staff: (a) the game says the player is trespassing: %s (our numbers: %s)", yn(t), yn(s.zone >= 0 && kZones[s.zone].off));
        g_trespass = t;
    }
    if (const bool in = g_area && vh::invoke<bool>(kInArea, me, g_area, 0); in != g_inArea) ws::log("staff: the game says the player is in the store's area: %s", yn(in)), g_inArea = in;

    const Word w = g_watch.look(s, cfg::storeStaffReports, pos);
    const Rule& c = kRules[w.crime];
    const char* by = w.by < 0 ? "nobody" : kPosts[w.by].say;
    switch (w.say) {
    case Say::Warn:
        ws::log("staff: seen: %s; %s would tell the police in %.1f s%s", c.say, by, c.wait / 1000.f, cfg::storeStaffReports ? "" : " (off: store_staff_reports = 0, only the game may react)");
        if (cfg::storeStaffReports && w.by >= 0) ws::notify(w.crime == kTrespass ? "Staff only. Leave this room" : "The %s is calling the police", by);
        break;
    case Say::Stopped: ws::log("staff: the player left the room in time: no report"); break;
    case Say::NoOne: ws::log("staff: %s, but nobody is left to report it", c.say); break;
    case Say::WouldReport: ws::log("staff: (b) is off: the %s would have reported now: %s", by, c.say); break;
    case Say::Report: report(w, me); break;
    case Say::Nothing: break;
    }

    const int level = vh::invoke<int>(kWantedLevel, PLAYER::GET_PLAYER_INDEX()), score = LAW::GET_WANTED_SCORE(me);
    const bool incident = vh::invoke<bool>(kIncident, me, kLawFaction);
    const Law l = g_law.look(now, level, score, incident, s.zone >= 0);
    if (l != Law::Same)
        ws::log("staff: POLICE: wanted level %d, score %d, incident %s: %s", level, score, yn(incident),
                l == Law::Ours   ? "after OUR report (b)"
                : l == Law::Game ? "by the GAME itself (a), nothing was reported by us"
                : l == Law::Down ? "less than before"
                                 : "outside our store, not our doing");
}
}

void load() {
    char v[256] = {};
    if (!GetEnvironmentVariableA(kVar, v, sizeof v)) return;
    int n = 0, used = 0;
    unsigned long long a = 0, b = 0;
    for (const char* p = v; sscanf_s(p, "%llx %llx%n", &a, &b, &used) == 2; p += used) {
        Ped ped;
        ped.a = a, ped.b = b;
        if (oneOfOurs(ped)) remove(ped), ++n;
    }
    SetEnvironmentVariableA(kVar, nullptr);
    if (n) ws::log("staff: %d people of the earlier copy of the plugin removed", n);
}

void tick() {
    if (!cfg::storeStaff) return;
    const uint64_t now = ws::now();
    const bool inside = g_visit && g_zone >= 0;
    if (inside && !g_shot) g_shot = PED::IS_PED_SHOOTING(ws::me());
    const bool slow = now >= g_slow, fast = g_visit && now >= g_fast;
    if (!slow && !fast) return;
    const Ped me = ws::me();
    if (!ws::exists(me)) return;
    const Vector3 c = ENTITY::GET_ENTITY_COORDS(me, FALSE);
    const float pos[3] = {c.x, c.y, c.z};
    if (slow) {
        slowLook(pos, now);
        const float d = distance(pos);
        g_slow = now + (g_visit ? 500 : d > 300.f ? 2000 : 1000);
    }
    if (g_visit && fast) {
        fastLook(me, pos, now);
        g_fast = now + (g_zone >= 0 ? 100 : 400);
    }
}

void fiberMain() {
    for (;; WAIT(250))
        for (int i = 0; i < kPeople; ++i) {
            if (!g_order[i].on) continue;
            const unsigned run = g_order[i].run;
            g_order[i].on = false;
            g_making = true;
            perf::Scope perfScope(perf::kStaffFiber);
            Ped ped = make(i, run);
            if (stale(i, run)) {
                if (g_who[i].ped == ped) g_who[i].ped = Ped{};
                remove(ped);
            } else {
                const bool ok = ws::exists(ped);
                g_who[i].ped = ok ? ped : Ped{};
                g_who[i].body = Body{ok, false, false, true};
                g_who[i].shift.made(ok);
                remember();
                if (ok) ws::log("staff: %s stands in the store", kPosts[i].say), giveRole(i);
            }
            g_making = false;
        }
}

void onUnload(bool) {}
}
