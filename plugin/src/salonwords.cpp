// Wardrobe Studio: the prompt of a real salon says "Hair & Makeup" for Jason too, where he can get makeup. All rights reserved.

#include "salonwords.h"

#include <atomic>
#include <bit>
#include <cmath>
#include <cstring>

#include "third_party/minhook/include/MinHook.h"
#include "overhook.h"

#include "config.h"
#include "nativeshop.h"
#include "pagecall.h"

namespace salonwords {
namespace {
constexpr uint32_t kImageSize = 0x0B06D000u;
constexpr uint64_t kSetLabel = 0x4511250;
constexpr uint64_t kMakeText = 0x3758AE0;
constexpr uint64_t kInStock = 0x3E9B220;
constexpr uint64_t kStock = 0xABB8E50;
constexpr uint8_t kSetLabelGame[] = {0x56, 0x57, 0x48, 0x83, 0xEC, 0x28, 0x89, 0xD6, 0xE8};
constexpr uint8_t kMakeTextGame[] = {0x48, 0x83, 0xEC, 0x28, 0x4C, 0x89, 0x4C, 0x24, 0x20, 0x45, 0x31, 0xC9, 0xE8};
constexpr uint8_t kInStockGame[] = {0x41, 0x56, 0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xEC, 0x20, 0x4C, 0x8B, 0x35};
constexpr uint32_t kHair = 0x185CDBEAu, kHairMakeup = 0x81A3AA0Du;
constexpr uint32_t kProgram = 0xE47A9882u;
constexpr uint32_t kSalonPlace = 0xB0F66050u;
constexpr uint32_t kMens = 0x50D3744Eu;

constexpr uint32_t kTabs[] = {0x78133487u, 0xBF65E494u, 0x41E8F702u, 0x26171B99u, 0x5916C8FAu, 0xC2CD4A0Du, 0x4EB9566Cu};
constexpr int kMost = 4096, kFrames = 96;

struct Salon { uint32_t area, store; float at[3]; const char* name; };
constexpr Salon kSalons[] = {
    {0x8804B508u, 0xF69F33D7u, {-2769.7f, 4337.7f, 22.2f}, "Captain Starlings Barber Shop"},
    {0x16E4AB92u, 0xD1CD66DCu, {-171.4f, 2185.7f, 2.2f}, "Onyx Salon"},
    {0x27476E39u, 0xE8479728u, {-4949.3f, -3352.6f, 2.8f}, "Lori Scott Hair & Beauty"},
    {0xFBBF83D9u, 0x1A2AFAFAu, {1905.6f, 1617.7f, 4.5f}, "Oomph!"},
    {0xA7ECD6D7u, 0xBB623326u, {-1307.1f, 810.5f, 5.5f}, "Salon Belle"},
    {0xBE139356u, 0xC3FDCE9Du, {-1053.5f, 149.5f, 2.2f}, "Salon Perez"},
    {0xF2D4F14Eu, 0x014245B5u, {-1238.5f, 2904.8f, 10.4f}, "A Better You"},
    {0xFD2D6D37u, 0x2CC2202Cu, {-3203.2f, -6686.3f, 2.1f}, "Barnacle Beauties"},
    {0xBD239316u, 0x9ED57A0Du, {-637.3f, 1193.9f, 2.0f}, "Crosstown Cutz"},
    {0xB9A62751u, 0x42D74C56u, {-6329.3f, 3282.1f, 4.5f}, "Pearl House Hair Salon"},
    {0xB5BEBDA2u, 0x80FCBE68u, {-1214.3f, 1126.2f, 4.1f}, "Fabiola's Unisex Salon"},
    {0x423683F1u, 0xADA497ABu, {-2562.0f, -3403.4f, 9.4f}, "Sara's Unisex Salon"},
    {0xDB91749Fu, 0x86A15085u, {1828.2f, 602.4f, 3.1f}, "Gabriel Wexler"},
    {0x4661319Fu, 0xBCDFBD01u, {-6942.2f, 174.7f, 13.3f}, "Hair By Clair"},
    {0x32DF8A88u, 0x2042872Du, {-2571.6f, -3550.3f, 8.3f}, "Kurt's Barber Shop"},
    {0x48627A12u, 0x0BCF5E37u, {-1200.2f, -1748.3f, 3.0f}, "Au Courant"},
    {0x54794605u, 0x9A097AB9u, {-290.2f, 1808.4f, 2.6f}, "Clip & Fade"},
    {0x0543CD8Fu, 0x1A09FAACu, {-2817.2f, 751.0f, 2.8f}, "Bellissima Hair Salon"},
};
constexpr int kAll = int(sizeof kSalons / sizeof kSalons[0]);
constexpr float kNear = 70.f;

using SetLabel = void (*)(uint32_t option, uint32_t label);
using MakeText = void* (*)(void* out, uint32_t table, uint32_t label, void* values);
SetLabel g_setLabel = nullptr;
MakeText g_makeText = nullptr;
overhook::Slot g_hooks[2] = {{kSetLabel, "the words of a prompt"}, {kMakeText, "the making of a text"}};
uint64_t g_base = 0;
std::atomic<bool> g_jason{false};
std::atomic<float> g_at[3];

enum How { kSeat, kStylist, kKnown, kHows };
constexpr const char* kHowSays[kHows] = {"at the seat", "at the stylist", "with his looks known to the police"};
std::atomic<int> g_count[kAll + 1][kHows][2];

int nearest(float x, float y, float z) {
    for (int i = 0; i < kAll; ++i) {
        const float dx = x - kSalons[i].at[0], dy = y - kSalons[i].at[1], dz = z - kSalons[i].at[2];
        if (dx * dx + dy * dy + dz * dz < kNear * kNear) return i;
    }
    return -1;
}
int nearestTo(uint64_t place) {
    float p[3];
    for (int i = 0; i < 3; ++i) p[i] = std::bit_cast<float>(pagecall::f32(place + 4 * i));
    return std::isfinite(p[0]) && std::isfinite(p[1]) && std::isfinite(p[2]) ? nearest(p[0], p[1], p[2]) : -1;
}
int byArea(uint32_t area) {
    for (int i = 0; i < kAll; ++i)
        if (kSalons[i].area == area) return i;
    return -1;
}
int byStore(uint32_t store) {
    for (int i = 0; i < kAll; ++i)
        if (kSalons[i].store == store) return i;
    return -1;
}

bool asks(pagecall::Frame& f, uint32_t& arg1) {
    const uint64_t thread = nativeshop::scriptThread();
    pagecall::Frame all[kFrames];
    const int n = thread ? pagecall::frames(thread, all, kFrames) : 0;
    if (n < 1) return false;
    f = all[n - 1];
    if (!f.arg0 || pagecall::f32(f.program + 0x10) != kProgram) return false;
    arg1 = pagecall::f32(pagecall::f64(pagecall::f64(thread + 0x48) + 0x10) + 8);
    return true;
}
bool in(const pagecall::Frame& f, uint32_t from, uint32_t to) { return f.offset >= from && f.offset < to; }

struct Pair { uint32_t item, tab; };
struct Default { uint32_t type, pad; const Pair* pairs; uint16_t n; uint8_t rest[6]; };
struct Store { uint32_t id, type; const Pair* with; uint16_t withN; uint8_t a[6]; const Pair* without; uint16_t withoutN; uint8_t b[6]; };
static_assert(sizeof(Default) == 24 && sizeof(Store) == 40);
bool makeup(const Pair& p) {
    for (uint32_t t : kTabs)
        if (p.tab == t) return true;
    return false;
}
bool sells(uint32_t store) {
    __try {
        const uint64_t t = *reinterpret_cast<const uint64_t*>(g_base + kStock);
        if (!t) return false;
        const auto* stores = *reinterpret_cast<const Store* const*>(t + 0x30);
        const auto* defaults = *reinterpret_cast<const Default* const*>(t + 0x20);
        const int nStores = *reinterpret_cast<const uint16_t*>(t + 0x38), nDefaults = *reinterpret_cast<const uint16_t*>(t + 0x28);
        const Store* s = nullptr;
        for (int i = 0; stores && i < nStores && !s; ++i)
            if (stores[i].id == store) s = &stores[i];
        if (!s || s->type != kMens) return false;
        for (int i = 0; s->with && i < s->withN; ++i)
            if (makeup(s->with[i])) return true;
        for (int i = 0; defaults && i < nDefaults; ++i) {
            if (defaults[i].type != kMens) continue;
            for (int k = 0; defaults[i].pairs && k < defaults[i].n; ++k) {
                const Pair p = defaults[i].pairs[k];
                bool out = !makeup(p);
                for (int x = 0; s->without && x < s->withoutN && !out; ++x) out = s->without[x].item == p.item && s->without[x].tab == p.tab;
                if (!out) return true;
            }
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) {}
    return false;
}
uint32_t word(int salon, How how) {
    const bool yes = salon >= 0 && sells(kSalons[salon].store);
    g_count[salon < 0 ? kAll : salon][how][yes].fetch_add(1, std::memory_order_relaxed);
    return yes ? kHairMakeup : kHair;
}

uint32_t labelFor() {
    pagecall::Frame f;
    uint32_t arg1 = 0;
    if (!asks(f, arg1)) return kHair;
    using pagecall::f32, pagecall::f64;
    if (in(f, 0x00C700, 0x00C7C8)) {
        const uint64_t seat = f64(f.arg0 + 0x40);
        return f32(seat + 8) == kSalonPlace ? word(nearestTo(seat + 0x18), kSeat) : kHair;
    }
    if (in(f, 0x0033FC, 0x0034F9)) {
        if (f32(f64(f.arg0 + 0x58) + 0x1C) != kSalonPlace) return kHair;
        const int salon = byArea(f32(f.arg0 + 0x78));
        return word(salon >= 0 ? salon : nearest(g_at[0], g_at[1], g_at[2]), kStylist);
    }
    return kHair;
}
uint32_t textFor() {
    pagecall::Frame f;
    uint32_t arg1 = 0;
    if (!asks(f, arg1)) return kHair;

    if (!in(f, 0x037629, 0x0377E2) && !(in(f, 0x037036, 0x0372C4) && !arg1)) return kHair;
    return word(byStore(pagecall::f32(pagecall::f64(f.arg0 + 0x10) + 0x2C)), kKnown);
}
void onSetLabel(uint32_t option, uint32_t label) {
    if (label == kHair && g_jason.load(std::memory_order_relaxed)) {
        perf::Scope perfScope(perf::kHookSalonWords);
        label = labelFor();
    }
    g_setLabel(option, label);
}

void* onMakeText(void* out, uint32_t table, uint32_t label, void* values) {
    if (label == kHair && g_jason.load(std::memory_order_relaxed)) {
        perf::Scope perfScope(perf::kHookSalonWords);
        label = textFor();
    }
    return g_makeText(out, table, label, values);
}

void say(const char* line) { ws::log("%s", line); }
void hook() {
    g_base = reinterpret_cast<uint64_t>(getGameBase());
    const auto nt = reinterpret_cast<IMAGE_NT_HEADERS64*>(g_base + reinterpret_cast<IMAGE_DOS_HEADER*>(g_base)->e_lfanew);
    if (getGameVersion() != ws::kGameBuild || nt->OptionalHeader.SizeOfImage < kImageSize) return;

    const auto is = [](uint64_t rva, const auto& code) {
        const auto* at = reinterpret_cast<const uint8_t*>(g_base + rva);
        return memcmp(at, code, sizeof code) == 0 || overhook::jumps(at);
    };
    const char* why = nullptr;
    if (!is(kSetLabel, kSetLabelGame) || !is(kMakeText, kMakeTextGame) || !is(kInStock, kInStockGame)) why = "the game's code is not as expected";
    MH_STATUS st = MH_OK;
    if (!why && (st = MH_Initialize()) != MH_OK && st != MH_ERROR_ALREADY_INITIALIZED) why = MH_StatusToString(st);
    void* const ours[2] = {reinterpret_cast<void*>(&onSetLabel), reinterpret_cast<void*>(&onMakeText)};
    void* const game[2] = {&g_setLabel, &g_makeText};
    int on = 0;
    for (int i = 0; i < 2 && !why; ++i) {
        overhook::Slot& s = g_hooks[i];
        s.fn = reinterpret_cast<uint8_t*>(g_base + s.id);
        if (!overhook::make(s, ours[i], game[i], true, say)) continue;
        if (MH_EnableHook(s.fn) != MH_OK) continue;
        overhook::queued(s, true);
        ++on;
    }
    ws::log("salon prompt: \"Hair & Makeup\" for Jason where a salon sells him makeup: %s%s", on == 2 ? "on" : on ? "on in part" : "NOT on, the game's words stay: ", on ? "" : why ? why : "no hook");
}
}

void tick() {
    static bool tried = false;
    if (!tried) {
        if (!getGameBase()) return;
        tried = true;
        if (cfg::salonWords) hook();
        else ws::log("salon prompt: \"Hair & Makeup\" for Jason: switched off in WardrobeStudio.ini");
        return;
    }
    if (!g_hooks[0].enabled && !g_hooks[1].enabled) return;
    static uint64_t next = 0;
    const uint64_t now = GetTickCount64();
    if (now < next) return;
    next = now + 200;
    const Ped me = ws::me();
    const bool jason = ws::who(me) == "Jason";
    if (jason) {
        const Vector3 at = ENTITY::GET_ENTITY_COORDS(me, FALSE);
        g_at[0] = at.x, g_at[1] = at.y, g_at[2] = at.z;
    }
    g_jason.store(jason, std::memory_order_relaxed);
    static int told[kAll + 1][kHows][2], lines = 0;
    for (int i = 0; i <= kAll; ++i)
        for (int h = 0; h < kHows; ++h)
            for (int yes = 0; yes < 2; ++yes) {
                const int n = g_count[i][h][yes].load(std::memory_order_relaxed);
                if (n == told[i][h][yes] || lines >= 40) continue;
                ++lines;
                ws::log("salon prompt: %s, %s, Jason: %s", i < kAll ? kSalons[i].name : "a salon that is not known", kHowSays[h],
                        yes ? "\"Hair & Makeup\", it sells him makeup" : i < kAll ? "the game's \"Hair\", no makeup for him here" : "the game's \"Hair\"");
                told[i][h][yes] = n;
            }
}

void onUnload(bool processExit) {
    if (processExit) return;
    g_jason = false;
    void* const game[2] = {reinterpret_cast<void*>(g_setLabel), reinterpret_cast<void*>(g_makeText)};
    for (int i = 0; i < 2; ++i) {
        overhook::Slot& s = g_hooks[i];
        if (!s.enabled) continue;
        if (!overhook::covered(s)) {
            MH_DisableHook(s.fn);
            s.enabled = false;
            continue;
        }
        overhook::g_keep = true;
        ws::log("salon prompt: unload: another mod is hooked on top of %s: %s", s.name, overhook::passOn(s, game[i]) ? "its calls go on to the game" : "it could NOT be led past ours");
    }
}
}
