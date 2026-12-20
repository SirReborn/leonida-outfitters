// Wardrobe Studio: the wardrobe and the stores add no clothes of their own.
// All rights reserved.

#include "nofill.h"
#include "bodyhide.h"

#include <intrin.h>

#include <algorithm>
#include <atomic>
#include <cstring>
#include <iterator>

#include "third_party/minhook/include/MinHook.h"
#include "overhook.h"
#include "common.h"
#include "config.h"
#include "nativeshop.h"
#include "scriptcode.h"

namespace nofill {
namespace {
constexpr uint32_t kImageSize = 0x0B06D000u;
constexpr uint64_t kResolve = 0x526E340;
constexpr uint64_t kMetaPed = 0xFE83B0;
constexpr uint64_t kHasTag = 0x3E47C30;
constexpr uint8_t kHasTagGame[] = {0x41, 0x56, 0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xEC, 0x20, 0x41, 0x89, 0xCE};
constexpr uint32_t kTagGroup = 0x2F77D9, kShoes = 0x11BD1F84;

scriptcode::Patch g_flags{0x75FA64, 4, {0x2F, 0x27, 0x58, 0x46}};
constexpr uint8_t kAddNothing[4] = {0x2F, 0xB9, 0x3E, scriptcode::operand(1 | 2 | 4, 0)};
static_assert(scriptcode::operand(7, 0) == 0x46 && scriptcode::operand(6, 0) == 0xDB);

scriptcode::Patch g_random{0x2D17C4, 4, {0xD7, 0x32, 0xAA, 0x50}, {}, false, scriptcode::kGamemodes};
constexpr uint8_t kAlwaysReturn[4] = {0xD7, 0x32, scriptcode::operand(1, 0), 0x50};
static_assert(scriptcode::operand(3, 0) == 0xAA);

constexpr uint64_t kFill = 0x2772770;
constexpr uint8_t kFillGame[] = {0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xEC, 0xA8};
constexpr uint32_t kNoBottom = 2, kNoTop = 4, kAddShoes = 0x80;
constexpr uint32_t kMark = 1;
constexpr uint32_t kAll = kNoBottom | kNoTop | kAddShoes;
constexpr uint64_t kAfter = 3000;

constexpr uint32_t kBottoms[] = {0x768BC00A, 0x1D4C528A, 0x917311A8, 0xA0E3AB7F, 0x4E347DC1};
constexpr uint32_t kTops[] = {0x96B79275, 0xA997270C, 0x3F50F104, 0xB7174333, 0x34596CE1, 0x1B3E549C, 0xB26E035D, 0x1FA32872, 0x70D4BE6A};
constexpr uint32_t kOnePieces[] = {0xF6D4976D, 0xB26E035D, 0x1FA32872, 0x596DBAB8, 0xE067789F, 0xAC82AD6B};

struct Whole { uint32_t key, pieces[3]; };
constexpr Whole kWhole[] = {
    {0xED2F3B67, {0x893FBA12, 0xBC7C9A00}},
    {0xDB061715, {0xA82B7015, 0xBC7C9A00}},
    {0xE6884DAF, {0x2A3584E7, 0x39713557}},
    {0x9A920F14, {0xF15B22AD, 0x4DDB4AAE}},
    {0x0729F6DD, {0x283DEC85, 0xF15B22AD}},
    {0x83BB35BD, {0xD87AA34C, 0x2A8310C1}},
    {0x488CB98C, {0x019AA11B, 0x63AD613B}},
    {0x59A5FE97, {0x70DF527D, 0x5464E88B}},
    {0xB7BC35B4, {0xA68E975C, 0x8A8DE1B8, 0x66155AAC}},
    {0x0C3A3DDB, {0x6642D828, 0x5464E88B}},
    {0xF6776AFD, {0xBA7D5449, 0x019AA11B}},
    {0x138B96ED, {0x019AA11B, 0xFAB32F2D}},
    {0xCB3EF48A, {0xBA7D5449, 0x315C9C28}},
    {0x70A9969D, {0x9C3F71EC, 0xF31F7A17}},
    {0x67E56C0A, {0x580978F9, 0x315C9C28}},
    {0x541A5FD7, {0x5A98B754, 0xECAC0E87}},
    {0x06CC0CD0, {0x41C88AC5}},
    {0xF4A267ED, {0xC0DEF5CB}},
    {0xBD578890, {0x45B8D964}},
    {0x4F15B367, {0x0263CEF9, 0x016E4F77, 0x7A820385}},
    {0x0DBF33FA, {0xB3D031DF, 0x2F892BB0, 0x8F342CE9}},
    {0xD1D3D46B, {0x2662C789, 0xE6AC4964, 0xD2240E19}},
    {0x9DAB220E, {0x9A1F432C, 0x146DA4E6, 0xE0E0AB92}},
    {0x60CD7F39, {0xAC4AE783, 0x0300020B, 0xEBBAC146}},
    {0xD89A0ABE, {0xA901B152, 0x82E770EB}},
    {0xA038384F, {0x3975A1AF, 0x82E770EB}},
    {0x96F2111A, {0x4E0917E3, 0xD6241987}},
};
constexpr uint64_t kOutfit = 0x3E479A0;
constexpr uint8_t kOutfitGame[] = {0x0F, 0xB6, 0xC1, 0x48, 0x8D, 0x0C, 0x40, 0xC1, 0xE1, 0x04, 0x48, 0x03, 0x0D};

uint64_t g_base = 0;
bool g_canAsk = false;
int g_told = 0;

using Fill = uint64_t (*)(uint32_t, uint64_t, const void*, const void*, const void*, uint32_t);
Fill g_fill = nullptr;
overhook::Slot g_hook{kFill, "no filler: the look fill"};
std::atomic<uint64_t> g_lead[2];
std::atomic<uint64_t> g_marked{0};
std::atomic<bool> g_inUse{false};
std::atomic<uint32_t> g_bare[2];
std::atomic<int> g_shown[2] = {-1, -1};
std::atomic<uint32_t> g_seen[2] = {~0u, ~0u};
std::atomic<bool> g_wears[2];
static_assert(std::size(kWhole) <= 32);
std::atomic<uint64_t> g_route[16];

int wholeOf(uint32_t key) {
    for (int i = 0; i < int(std::size(kWhole)); i++) if (kWhole[i].key == key) return i;
    return -1;
}

bool gameCompletes(int lead, const void* item, bool marked) {
    constexpr auto relaxed = std::memory_order_relaxed;
    const uint32_t key = item ? *static_cast<const uint32_t*>(item) : 0;
    const int whole = key ? wholeOf(key) : -1;
    if (marked) g_shown[lead].store(whole, relaxed);
    if (whole >= 0) {
        g_seen[lead].fetch_or(1u << whole, relaxed);
        return true;
    }
    const bool wears = g_wears[lead].load(relaxed);
    if (!key) return wears || (!marked && g_shown[lead].load(relaxed) >= 0);

    return wears && g_canAsk && !reinterpret_cast<uint64_t (*)(uint32_t, uint32_t)>(g_base + kOutfit)(0, key);
}

uint64_t onFill(uint32_t set, uint64_t ped, const void* item, const void* over1, const void* over2, uint32_t flags) {
    const uint64_t model = ped ? *reinterpret_cast<const uint64_t*>(ped + 0x20) : 0;
    const int lead = !model ? -1 : model == g_lead[0].load(std::memory_order_relaxed) ? 0 : model == g_lead[1].load(std::memory_order_relaxed) ? 1 : -1;
    if (lead >= 0) {
        const uint64_t now = GetTickCount64();
        if (flags & kMark) g_marked.store(now, std::memory_order_relaxed);
        const bool inUse = g_inUse.load(std::memory_order_relaxed) || now - g_marked.load(std::memory_order_relaxed) < kAfter;
        const uint32_t stop = inUse ? kAll : g_bare[lead].load(std::memory_order_relaxed);
        uint32_t ours = (flags | (stop & (kNoBottom | kNoTop))) & ~((stop & kAddShoes) | kMark);
        const bool marked = (flags & kMark) != 0;
        if (gameCompletes(lead, item, marked)) ours = marked ? (flags & ~(kMark | kNoBottom | kNoTop)) | kAddShoes : flags;
        if (ours != (flags & ~kMark)) {
            const uint64_t from = (reinterpret_cast<uint64_t>(_ReturnAddress()) - g_base) | uint64_t(flags) << 40;
            for (auto& r : g_route) {
                uint64_t was = 0;
                if (r.load(std::memory_order_relaxed) == from || r.compare_exchange_strong(was, from) || was == from) break;
            }
        }
        flags = ours;
    }
    return g_fill(set, ped, item, over1, over2, flags);
}

void sayHook(const char* line) { ws::log("%s", line); }

void hookFill() {
    static bool tried = false;
    if (tried) return;
    tried = true;
    g_hook.fn = reinterpret_cast<uint8_t*>(g_base + kFill);
    const bool known = overhook::jumps(g_hook.fn) || memcmp(g_hook.fn, kFillGame, sizeof kFillGame) == 0;
    MH_STATUS st = MH_ERROR_UNSUPPORTED_FUNCTION;
    if (known) {
        st = MH_Initialize();
        if (st == MH_ERROR_ALREADY_INITIALIZED) st = MH_OK;
        if (st == MH_OK && overhook::make(g_hook, reinterpret_cast<void*>(&onFill), reinterpret_cast<void*>(&g_fill), true, sayHook)
            && overhook::queue(g_hook, true, sayHook)) {
            st = MH_ApplyQueued();
            if (st == MH_OK) overhook::queued(g_hook, true);
        }
    }
    ws::log("no filler: the game adds no clothes to Jason and Lucia by itself: %s", g_hook.enabled ? "on" : known ? MH_StatusToString(st) : "NOT on: the code is not as expected");
}

void learnLead(const Ped& p) {
    const std::string name = ws::who(p);
    if (name == "Other") return;
    alignas(16) uint64_t handle[2];
    memcpy(handle, &p, sizeof handle);
    const uint64_t ped = reinterpret_cast<uint64_t (*)(const void*)>(g_base + kResolve)(handle);
    if (ped) g_lead[name == "Lucia"].store(*reinterpret_cast<const uint64_t*>(ped + 0x20), std::memory_order_relaxed);
}

void sayRoutes() {
    static int said = 0;
    while (said < 16) {
        const uint64_t r = g_route[said].load();
        if (!r) return;
        ws::log("no filler: stopped default clothes asked for at 0x%llX with flags 0x%X", r & 0xFFFFFFFFFFull, unsigned(r >> 40));
        said++;
    }
}

bool ready() {
    static bool checked = false;
    if (checked) return g_base != 0;
    const uint64_t base = reinterpret_cast<uint64_t>(getGameBase());
    if (!base) return false;
    checked = true;
    auto nt = reinterpret_cast<IMAGE_NT_HEADERS64*>(base + reinterpret_cast<IMAGE_DOS_HEADER*>(base)->e_lfanew);
    if (getGameVersion() != ws::kGameBuild || nt->OptionalHeader.SizeOfImage != kImageSize)
        ws::log("no filler: NOT on: not game build 1.0.2.1");
    else g_base = base;
    return g_base != 0;
}

void keep() {
    static const uint64_t since = ws::now();
    const uint64_t program = scriptcode::shared();
    if (!program) {
        if (!g_told && ws::now() - since > 15000) {
            ws::log("no filler: NOT on yet: the wardrobe script is not found");
            g_told = 3;
        }
        return;
    }
    if (g_flags.on && !scriptcode::isGame(program, g_flags)) return;
    const bool ok = scriptcode::put(program, g_flags, kAddNothing);
    if (g_told != (ok ? 1 : 2)) ws::log("no filler: the wardrobe adds no clothes by itself: %s", ok ? "on" : "NOT on: the script is not as expected");
    g_told = ok ? 1 : 2;
}

void keepRandom() {
    static int told = 0;
    const uint64_t program = scriptcode::gamemodes();
    if (!program) return;
    if (!g_inUse.load() && !((g_bare[0].load() | g_bare[1].load()) & kAddShoes)) {
        if (g_random.on && scriptcode::restore(program, g_random)) { ws::log("no filler: no random footwear when leaving home: off, not needed"); told = 0; }
        return;
    }
    const bool ok = scriptcode::put(program, g_random, kAlwaysReturn);
    if (told != (ok ? 1 : 2)) ws::log("no filler: no random footwear when leaving home: %s", ok ? "on" : "NOT on: the script is not as expected");
    told = ok ? 1 : 2;
}

template <size_t N> bool in(const uint32_t (&list)[N], uint32_t cat) {
    for (const uint32_t c : list) if (c == cat) return true;
    return false;
}

bool shoesOn(const Ped& p, uint32_t& shoes, uint32_t& missing, uint32_t* ids = nullptr, int* n = nullptr) {
    alignas(16) uint64_t handle[2];
    static_assert(sizeof(Ped) == 16);
    memcpy(handle, &p, sizeof handle);
    shoes = 0;
    missing = kAll;
    const int room = n ? *n : 0;
    if (n) *n = 0;
    __try {
        const uint64_t ped = reinterpret_cast<uint64_t (*)(const void*)>(g_base + kResolve)(handle);
        const uint32_t ecs = ped ? *reinterpret_cast<const uint32_t*>(ped + 0x9C) : 0;
        const uint64_t meta = ecs ? reinterpret_cast<uint64_t (*)(uint32_t)>(g_base + kMetaPed)(ecs) : 0;
        if (!meta) return false;
        const uint32_t count = *reinterpret_cast<const uint32_t*>(meta + 0x160);
        if (count < 20 || count > 512) return false;
        for (uint32_t i = 0; i < count; i++) {
            const uint64_t block = *reinterpret_cast<const uint64_t*>(meta + 0x168 + uint64_t(i / 3) * 8);
            const uint64_t kit = *reinterpret_cast<const uint64_t*>(block + uint64_t(i % 3) * 0x28);
            const uint32_t id = *reinterpret_cast<const uint32_t*>(kit + 0x50);
            if (reinterpret_cast<bool (*)(uint32_t, uint32_t, uint32_t)>(g_base + kHasTag)(id, kTagGroup, kShoes)) shoes = id;
            if (n && *n < room) ids[(*n)++] = id;
            const uint32_t cat = *reinterpret_cast<const uint32_t*>(kit + 0x54);
            if (in(kBottoms, cat)) missing &= ~kNoBottom;
            if (in(kTops, cat)) missing &= ~kNoTop;
            if (in(kOnePieces, cat)) missing &= ~(kNoBottom | kNoTop);
        }
        if (shoes) missing &= ~kAddShoes;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
    return true;
}

void followWhole(const Ped& p) {
    const std::string name = ws::exists(p) ? ws::who(p) : "Other";
    if (name == "Other") return;
    const int lead = name == "Lucia";
    const uint32_t seen = g_seen[lead].load();
    if (!seen) return;
    uint32_t shoes = 0, missing = 0, ids[128];
    int n = int(std::size(ids)), worn = -1;
    if (!shoesOn(p, shoes, missing, ids, &n) || !n) return;
    const auto on = [&](uint32_t id) { return !id || std::find(ids, ids + n, id) != ids + n; };
    for (int i = 0; i < int(std::size(kWhole)) && worn < 0; i++)
        if ((seen >> i & 1) && on(kWhole[i].pieces[0]) && on(kWhole[i].pieces[1]) && on(kWhole[i].pieces[2])) worn = i;
    static int told[2] = {-1, -1};
    if (worn != told[lead]) {
        if (worn < 0) ws::log("no filler: outfit %08X is off: the game adds nothing again", kWhole[told[lead]].key);
        else ws::log("no filler: outfit %08X is worn: the game may add its pants and shoes (now missing:%s%s%s)", kWhole[worn].key,
                     missing & kNoBottom ? " pants" : "", missing & kAddShoes ? " shoes" : "", missing & (kNoBottom | kAddShoes) ? "" : " nothing");
        told[lead] = worn;
    }
    g_wears[lead].store(worn >= 0);
    if (worn < 0 && !g_inUse.load()) g_seen[lead].store(0);
}

void setBare(int lead, uint32_t to, const char* why) {
    if (g_bare[lead].exchange(to) == to) return;
    ws::log("no filler: %s: %s stays without:%s%s%s%s", why, lead ? "Lucia" : "Jason", to & kNoBottom ? " pants" : "", to & kNoTop ? " top" : "",
            to & kAddShoes ? " shoes" : "", to ? "" : " nothing, the game may complete the look");
}

bool follow() {
    static bool seeded[2] = {};
    static uint64_t last = 0, nextLook = 0;
    const uint64_t now = GetTickCount64(), marked = g_marked.load(std::memory_order_relaxed);
    const bool was = g_inUse.load(std::memory_order_relaxed);
    if (marked > last) last = marked;
    if (was && (bodyhide::copyStands() || nativeshop::busy())) last = now;
    const bool inUse = last && now - last < kAfter;
    if (inUse) {
        g_inUse.store(true, std::memory_order_relaxed);
        return !was;
    }
    if (!was && now < nextLook) return false;
    nextLook = now + 1000;
    const Ped p = ws::me();
    const std::string name = ws::exists(p) ? ws::who(p) : "Other";
    uint32_t shoes = 0, missing = 0;
    if (name == "Other" || !shoesOn(p, shoes, missing)) return false;
    const int lead = name == "Lucia";
    if (was) setBare(lead, missing, "wardrobe left");
    else if (!seeded[lead] && INTERIOR::GET_INTERIOR_FROM_ENTITY(p) != 0) setBare(lead, missing, "first look, indoors");
    else setBare(lead, g_bare[lead].load() & missing, "dressed again");
    seeded[lead] = true;
    if (was) g_shown[0] = g_shown[1] = -1;
    g_inUse.store(false, std::memory_order_relaxed);
    return was;
}
}

void tick() {
    if (!cfg::noFiller || !ready()) return;
    static uint64_t next = 0;
    const bool turned = follow();
    if (!turned && ws::now() < next) return;
    next = ws::now() + 1000;
    keep();
    keepRandom();
    g_canAsk = memcmp(reinterpret_cast<const void*>(g_base + kOutfit), kOutfitGame, sizeof kOutfitGame) == 0;
    hookFill();
    static const bool canTell = memcmp(reinterpret_cast<const void*>(g_base + kHasTag), kHasTagGame, sizeof kHasTagGame) == 0;
    const Ped p = ws::me();
    if (ws::exists(p)) learnLead(p);
    if (canTell) followWhole(p);
    sayRoutes();
    uint32_t shoes = 0, missing = 0;
    static uint32_t told = 1;
    if (!canTell || !ws::exists(p) || !shoesOn(p, shoes, missing) || shoes == told) return;
    told = shoes;
    if (shoes) ws::log("no filler: footwear on the body: %08X", shoes);
    else ws::log("no filler: bare, no footwear on the body");
}

void onUnload(bool processExit) {
    if (processExit) return;
    if (overhook::g_keep && g_hook.enabled) MH_DisableHook(g_hook.fn);
    if (g_random.on) ws::log("no filler: unload: the random footwear rule %s", scriptcode::restore(scriptcode::gamemodes(), g_random) ? "put back" : "NOT put back");
    if (!g_flags.on) return;
    ws::log("no filler: unload: the game's code %s", scriptcode::restore(scriptcode::shared(), g_flags) ? "put back" : "NOT put back");
}
}
