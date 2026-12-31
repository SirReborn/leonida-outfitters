// Wardrobe Studio: a put-away pistol sits in the worn shoulder holster, the part that touches the game (holster.h). All rights reserved.

#include "holster.h"

#include <atomic>
#include <cstring>
#include <iterator>

#include "third_party/minhook/include/MinHook.h"
#include "overhook.h"

#include "common.h"
#include "config.h"
#include "takeoff.h"

namespace holster {
namespace {
constexpr uint32_t kImageSize = 0x0B06D000u;
constexpr uint64_t kJudge = 0x255FD10;
constexpr uint64_t kPlaceSays = 0x1092EF0;
constexpr uint64_t kStateNo = 0x255FDF0;
constexpr uint64_t kSeatNo = 0x545160;
constexpr uint64_t kSwitches = 0x4F3A1D0;
constexpr uint64_t kCarried = 0x50E1520;
constexpr uint64_t kResolve = 0x526E340;
constexpr uint8_t kJudgeGame[] = {0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xEC, 0x28, 0x31, 0xC0, 0x83, 0xFA, 0xFF, 0x0F, 0x84, 0xA7, 0x00, 0x00, 0x00};
constexpr uint8_t kPlaceGame[] = {0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xEC, 0x28, 0x01, 0x00, 0x00, 0x89, 0xD6, 0x48, 0x89, 0xCF};
constexpr uint8_t kStateGame[] = {0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xEC, 0x28, 0x89, 0xD6, 0x48, 0x89, 0xCB, 0x83, 0xFA, 0x12};
constexpr uint8_t kSeatGame[] = {0x41, 0x56, 0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xEC, 0x20, 0x8B, 0xA9, 0x9C, 0x00, 0x00, 0x00};
constexpr uint8_t kPartGame[] = {0x89, 0xC8, 0x25, 0x00, 0x00, 0x3E, 0x00, 0x3D, 0x00, 0x00, 0x06, 0x00, 0x75, 0x3A};
constexpr uint8_t kResolveGame[] = {0x56, 0x48, 0x83, 0xEC, 0x20, 0xE8};

constexpr uint64_t kGunAt = 0x650F4A03C4C6F56Cull;
constexpr uint64_t kWeaponOf = 0xCBF8B37FBB89EB79ull;
constexpr uint64_t kPointSeen = 0xA3F368F3981DE533ull;
constexpr uint64_t kAtPlace = 0x198C46E39DEC3567ull;
constexpr uint64_t kCutscene = 0x5729033625EDA6F2ull;
struct Place { const char *name, *bone; };
constexpr Place kBelt[] = {{"HUMAN_RIGHT_BELT_FRONT", "HH_R_WaistFront"}, {"HUMAN_RIGHT_WAISTBAND", "HH_R_WaistFront"}, {"HUMAN_RIGHT_BELT_BACK", "HH_R_WaistRear"},
                           {"HUMAN_LEFT_BELT_FRONT", "HH_R_WaistFront"}, {"HUMAN_LEFT_BELT_BACK", "HH_L_WaistRear"}};

using Judge = int (*)(uint64_t ped, int point, uint64_t weapon);
Judge g_game = nullptr;
overhook::Slot g_hook{kJudge, "shoulder holster: is a put-away gun seen"};
uint64_t g_base = 0;

std::atomic<uint64_t> g_ped{0};
std::atomic<int> g_point{0};
std::atomic<uint32_t> g_handle{0};
std::atomic<uint32_t> g_place{0};
std::atomic<int> g_passed{0};

enum Why : int { kUnread = 0, kRead = 1, kSwitchOff = 2, kPlaceNo = 4, kState = 8, kSeat = 16 };
uint32_t handleAt(uint64_t ped, int point, uint32_t* place) {
    const uint64_t on = reinterpret_cast<uint64_t (*)(uint32_t)>(g_base + kCarried)(*reinterpret_cast<const uint32_t*>(ped + 0x9C));
    const uint64_t row = on ? *reinterpret_cast<const uint64_t*>(on + 0x88 + uint64_t(point) * 0x28) : 0;
    if (!row) return 0;
    *place = *reinterpret_cast<const uint32_t*>(row + 0x30);
    return *reinterpret_cast<const uint32_t*>(row + 0x18);
}
int reasons(uint64_t ped, int point, uint32_t place) {
    const uint64_t s = reinterpret_cast<uint64_t (*)(uint32_t)>(g_base + kSwitches)(*reinterpret_cast<const uint32_t*>(ped + 0x9C));
    if (!s) return kUnread;
    const auto no = [&](uint64_t rva, uint32_t arg) { return reinterpret_cast<bool (*)(uint64_t, uint32_t)>(g_base + rva)(ped, arg); };
    return kRead | (*reinterpret_cast<const uint32_t*>(s + 0x156C) >> point & 1 ? 0 : kSwitchOff) | (no(kPlaceSays, place) ? 0 : kPlaceNo) |
           (no(kStateNo, uint32_t(point)) ? kState : 0) | (no(kSeatNo, uint32_t(point)) ? kSeat : 0);
}
int why(uint64_t ped, int point, uint32_t* handle, uint32_t* place) {
    __try {
        *handle = ped ? handleAt(ped, point, place) : 0;
        return *handle ? reasons(ped, point, *place) : kUnread;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return kUnread; }
}
int onJudge(uint64_t ped, int point, uint64_t weapon) {
    const int seen = perf::game(perf::kHookHolster, g_game, ped, point, weapon);
    const uint32_t ours = g_handle.load(std::memory_order_acquire);
    if (seen || !ours || !weapon || !ped || point != g_point.load(std::memory_order_relaxed) || ped != g_ped.load(std::memory_order_relaxed)) return seen;
    uint32_t handle = 0, place = 0;
    if (why(ped, point, &handle, &place) != (kRead | kPlaceNo) || handle != ours || place != g_place.load(std::memory_order_relaxed)) return seen;
    g_passed.fetch_add(1, std::memory_order_relaxed);
    return 1;
}
void say(const char* line) { ws::log("%s", line); }

bool hook() {
    g_base = reinterpret_cast<uint64_t>(getGameBase());
    const auto nt = reinterpret_cast<IMAGE_NT_HEADERS64*>(g_base + reinterpret_cast<IMAGE_DOS_HEADER*>(g_base)->e_lfanew);
    if (getGameVersion() != ws::kGameBuild || nt->OptionalHeader.SizeOfImage < kImageSize) return false;

    const auto fits = [](uint64_t rva, const auto& code) {
        const auto* at = reinterpret_cast<const uint8_t*>(g_base + rva);
        return memcmp(at, code, sizeof code) == 0 || overhook::jumps(at);
    };
    g_hook.fn = reinterpret_cast<uint8_t*>(g_base + kJudge);
    const char* no = nullptr;
    if (!fits(kJudge, kJudgeGame) || !fits(kPlaceSays, kPlaceGame) || !fits(kStateNo, kStateGame) || !fits(kSeatNo, kSeatGame) || !fits(kSwitches, kPartGame) ||
        !fits(kCarried, kPartGame) || !fits(kResolve, kResolveGame))
        no = "the game's code is not as expected";
    if (!no) {
        MH_STATUS st = MH_Initialize();
        if (st != MH_OK && st != MH_ERROR_ALREADY_INITIALIZED) no = MH_StatusToString(st);
        else if (!overhook::make(g_hook, reinterpret_cast<void*>(perf::hooked<perf::kHookHolster, &onJudge>), &g_game, true, say)) no = "no hook";
        else if ((st = MH_EnableHook(g_hook.fn)) != MH_OK) no = MH_StatusToString(st);
        else overhook::queued(g_hook, true);
    }
    ws::log("shoulder holster: %s%s", no ? "NOT on, pistols stay where the game has them: " : "on, every pistol and revolver", no ? no : "");
    return !no;
}

V3 v(const Vector3& a) { return {a.x, a.y, a.z}; }
Vector3 sdk(V3 a) { Vector3 o; o.x = a.x, o.y = a.y, o.z = a.z; return o; }
bool yes(BOOL b) { return (b & 0xFF) != 0; }
int boneOf(const Entity& e, const char* name) { return ENTITY::GET_ENTITY_BONE_INDEX_BY_NAME(e, int(ws::joaat(name))); }
V3 at(const Entity& e, int bone) { return v(ENTITY::GET_WORLD_POSITION_OF_ENTITY_BONE(e, bone)); }
M3 turnOf(const Entity& e, int bone) { return fromAngles(v(ENTITY::_GET_HEADING_OF_ENTITY_BONE(e, bone, FALSE, 2))); }
Entity gunAt(const Ped& p, int point) { return vh::invoke<Entity>(kGunAt, p, point); }
uint64_t pedOf(const Ped& p) {
    alignas(16) uint64_t handle[2];
    memcpy(handle, &p, sizeof handle);
    __try { return reinterpret_cast<uint64_t (*)(const void*)>(g_base + kResolve)(handle); } __except (EXCEPTION_EXECUTE_HANDLER) { return 0; }
}
void attach(const Entity& gun, const Ped& p, int bone, const Spot& s) {
    ENTITY::ATTACH_ENTITY_TO_ENTITY(gun, p, bone, sdk(s.pos), sdk(toAngles(s.turn)), FALSE, FALSE, FALSE, FALSE, 2);
}

bool judgeAgain(const Ped& p, int point, int reason) {
    if (!(reason & kRead) || (reason & kSwitchOff)) return false;
    vh::invoke<void>(kPointSeen, p, point, FALSE);
    vh::invoke<void>(kPointSeen, p, point, TRUE);
    return true;
}
std::string words(int r) {
    if (!(r & kRead)) return "not read";
    std::string o;
    if (r & kSwitchOff) o += "a script switched it off, ";
    if (r & kPlaceNo) o += "the place says no, ";
    if (r & kState) o += "his state says no, ";
    if (r & kSeat) o += "the seat says no, ";
    return o.empty() ? "nothing speaks against it" : o.substr(0, o.size() - 2);
}

struct Held {
    Ped ped{};
    Entity gun{};
    int point = 0, spine = -1, home = -1;
    const Gun* what = nullptr;
    Spot spot;
    float size = 1, farthest = 0, moving = 0;
    uint64_t since = 0, told = 0;
    int visible = -1, reason = -1;
};
Held g_held;
Keeper g_keeper;
int g_lines = 0;
template <class... A> void note(const char* f, A... a) {
    if (g_lines < 400) ws::log(f, a...);
    if (++g_lines == 400) ws::log("shoulder holster: no more lines in this session");
}

int beltPlace(const Ped& p, const Entity& gun) {
    for (int i = 0; i < int(std::size(kBelt)); ++i) if (vh::invoke<Entity>(kAtPlace, p, ws::joaat(kBelt[i].name)) == gun) return i;
    return -1;
}
void letHook(bool on, uint64_t ped, uint32_t handle, uint32_t place = 0) {
    g_handle.store(0, std::memory_order_release);
    if (!on) return;
    g_ped.store(ped, std::memory_order_relaxed), g_point.store(g_held.point, std::memory_order_relaxed);
    g_place.store(place, std::memory_order_relaxed);
    g_handle.store(handle, std::memory_order_release);
}
bool hang(const Ped& p, const Entity& gun, int point, int place, const Gun& what, int pouch, uint32_t kit, uint32_t shape, uint64_t now, bool again) {
    Held& h = g_held;
    const int s3 = boneOf(p, "SKEL_Spine3"), s4 = boneOf(p, "SKEL_Spine4"), s5 = boneOf(p, "SKEL_Spine5");
    uint32_t handle = 0, hash = 0;
    const uint64_t ped = pedOf(p);
    const int reason = why(ped, point, &handle, &hash);
    if (s3 < 0 || s4 < 0 || s5 < 0 || !handle) {
        note("shoulder holster: %s NOT hung: bones %d %d %d, handle %X", what.name, s3, s4, s5, handle);
        return false;
    }
    const float size = sizeOf(length(at(p, s4) - at(p, s3)) + length(at(p, s5) - at(p, s4)), kPouches[pouch]);
    const uint64_t since = again ? h.since : now;
    h = {p, gun, point, s3, place, &what, spotOf(pouch, what, size), size, 0, 0, since, now};
    attach(gun, p, s3, h.spot);
    letHook(true, ped, handle, hash);
    const bool asked = judgeAgain(p, point, reason);
    note("shoulder holster: %s %s (%08X) into %s of %08X (shape %08X), from point %d, %s, body size %.3f; before: %s%s", again ? "again" : "hung", what.name, what.weapon,
         pouch == kLucia ? "her pouch" : pouch == kJasonWide ? "his wide pouch" : "his pouch", kit, shape, point, kBelt[place].name, size, words(reason).c_str(),
         asked ? "" : "; NOT asked to show it");
    return true;
}
void putBack(const char* reason) {
    Held& h = g_held;
    letHook(false, 0, 0);
    if (!ws::exists(h.ped) || !ws::exists(h.gun) || !(gunAt(h.ped, h.point) == h.gun)) return note("shoulder holster: %s: the gun is gone already", reason);
    if (const int is = beltPlace(h.ped, h.gun); is >= 0) h.home = is;
    const int bone = boneOf(h.ped, kBelt[h.home].bone), own = boneOf(h.gun, "Wpn_Holster");
    const M3 gun = fromAngles(v(ENTITY::GET_ENTITY_ROTATION(h.gun, 2)));
    const Spot home = own < 0 ? Spot{} : homeOf(into(gun, at(h.gun, own) - v(ENTITY::GET_ENTITY_COORDS(h.gun, TRUE))), into(gun, turnOf(h.gun, own)), h.size);
    if (bone >= 0) attach(h.gun, h.ped, bone, home);
    uint32_t handle = 0, place = 0;
    judgeAgain(h.ped, h.point, why(pedOf(h.ped), h.point, &handle, &place));
    note("shoulder holster: %s: %s is back at %s, %s", reason, h.what->name, kBelt[h.home].name, yes(ENTITY::IS_ENTITY_VISIBLE(h.gun)) ? "STILL VISIBLE" : "hidden as the game has it");
}
void watch(uint64_t now) {
    Held& h = g_held;
    if (now - h.told < 250) return;
    h.told = now;
    uint32_t handle = 0, place = 0;
    const int visible = yes(ENTITY::IS_ENTITY_VISIBLE(h.gun)), reason = why(pedOf(h.ped), h.point, &handle, &place);
    if (visible == h.visible && reason == h.reason) return;
    h.visible = visible, h.reason = reason;
    const M3 bone = turnOf(h.ped, h.spine);
    const V3 is = into(bone, v(ENTITY::GET_ENTITY_COORDS(h.gun, TRUE)) - at(h.ped, h.spine)) - h.spot.pos * h.size;
    note("shoulder holster: %.1f s after: %s, %s; %.1f cm and %.0f degrees from the spot; shown by us %d times", (now - h.since) / 1000.f, visible ? "VISIBLE" : "hidden", words(reason).c_str(),
         length(is) * 100, apart(h.spot.turn, into(bone, fromAngles(v(ENTITY::GET_ENTITY_ROTATION(h.gun, 2))))), g_passed.load());
}
}

void tick() {
    static int state = 0;
    if (cfg::shoulderHolster == 0 || state == 2) return;
    if (!state) {
        if (!getGameBase()) return;
        state = hook() ? 1 : 2;
        return;
    }
    const Ped p = ws::me();
    const uint64_t now = ws::now();
    static uint64_t next = 0;
    static int pouch = kNoPouch;
    static uint32_t kit = 0, shape = 0, toldKit = 0;
    if (!(p == g_held.ped) && g_keeper.held()) {
        putBack("another character");
        g_keeper = {};
        next = 0;
    }
    if (!ws::exists(p)) return;
    if (now >= next) {
        next = now + 100;
        static takeoff::WornPiece worn[512];
        const int n = takeoff::wornPieces(p, worn, 512);
        if (n > 0) {
            pouch = kNoPouch, kit = 0;
            for (int i = 0; i < n; ++i) {
                if (worn[i].category != kShoulder) continue;
                kit = worn[i].kit, shape = worn[i].shown;
                if ((pouch = pouchOf(kit, shape)) != kNoPouch) break;
            }
            if (kit != toldKit && kit) note("shoulder holster: %08X (shape %08X) is worn: %s", kit, shape, pouch == kNoPouch ? "no pouch we know, left alone" : "takes a pistol");
            toldKit = kit;
        }
    }
    if (pouch == kNoPouch && !g_keeper.held()) return;

    Seen s;
    s.now = now, s.pouch = pouch;
    s.leaving = yes(STREAMING::IS_PLAYER_SWITCH_IN_PROGRESS());
    s.calm = !yes(vh::invoke<BOOL>(kCutscene)) && !yes(ENTITY::IS_ENTITY_DEAD(p));
    Entity gun{};
    int place = -1;
    const Gun* what = nullptr;
    static Entity other{};
    for (const int point : {2, 3}) {
        const Entity e = gunAt(p, point);
        if (!ws::exists(e) || e == gunAt(p, 0) || e == gunAt(p, 1) || !(ENTITY::GET_ENTITY_ATTACHED_TO(e) == p)) continue;
        const uint32_t weapon = uint32_t(vh::invoke<int>(kWeaponOf, e));
        const Gun* g = gunOf(weapon);
        const int belt = beltPlace(p, e);
        if (g && belt >= 0) {
            gun = e, place = s.place = belt, what = g, s.point = point, s.fits = true;
            break;
        }
        if (!(e == other)) note("shoulder holster: %s (%08X) at point %d is left alone: %s", g ? g->name : "a weapon", weapon, point,
                                !g ? "not a pistol of our list" : "not at the belt, the game has a holster for it");
        other = e;
    }
    s.gun = gun.a ^ gun.b * 0x9E3779B97F4A7C15ull;
    uint32_t handle = 0, hash = 0;
    const bool seat = s.point && why(pedOf(p), s.point, &handle, &hash) & kSeat;
    s.calm = s.calm && !seat;
    if (g_keeper.held() && gun == g_held.gun) {
        const M3 bone = turnOf(p, g_held.spine);
        const float off = length(into(bone, v(ENTITY::GET_ENTITY_COORDS(gun, TRUE)) - at(p, g_held.spine)) - g_held.spot.pos * g_held.size);
        const bool still = ENTITY::GET_ENTITY_SPEED(p) < .5f;
        s.off = off;
        s.turn = apart(g_held.spot.turn, into(bone, fromAngles(v(ENTITY::GET_ENTITY_ROTATION(gun, 2)))));
        if (seat && s.off >= Keeper::kFar && s.turn >= Keeper::kTurned) letHook(false, 0, 0);
        if (now - g_held.since > 500) (still ? g_held.farthest : g_held.moving) = std::max(still ? g_held.farthest : g_held.moving, off);
    }
    const bool held = g_keeper.held();
    switch (const Do d = g_keeper.tick(s)) {
    case Do::Hang:
    case Do::HangAgain:
        if (hang(p, gun, s.point, place, *what, pouch, kit, shape, now, d == Do::HangAgain)) break;
        if (held) putBack("it cannot be hung");
        g_keeper.refuse();
        break;
    case Do::PutBack: putBack(s.leaving ? "the character is switched" : "the holster is off"); break;
    case Do::GiveUp: putBack("something else keeps moving the gun, a pause of 30 s"); break;
    case Do::Gone: {
        letHook(false, 0, 0);
        const char* to = gunAt(p, 0) == g_held.gun || gunAt(p, 1) == g_held.gun ? "in the hand" : ws::exists(g_held.gun) ? "somewhere else" : "gone";
        note("shoulder holster: %s left the pouch after %.1f s, now %s; never more than %.1f cm off standing, %.1f on the move", g_held.what->name, (now - g_held.since) / 1000.f, to, g_held.farthest * 100, g_held.moving * 100);
        break;
    }
    case Do::None:
        if (g_keeper.held()) watch(now);
        break;
    }
}

void onUnload(bool processExit) {
    letHook(false, 0, 0);
    if (processExit || !g_hook.enabled) return;
    if (!overhook::covered(g_hook)) {
        MH_DisableHook(g_hook.fn);
        g_hook.enabled = false;
        return;
    }
    overhook::g_keep = true;
    const bool on = overhook::passOn(g_hook, reinterpret_cast<void*>(g_game));
    ws::log("shoulder holster: unload: another mod is hooked on top: %s", on ? "its calls go on to the game" : "it could NOT be led past ours");
}
}
