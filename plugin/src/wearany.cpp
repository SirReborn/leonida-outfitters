// Wardrobe Studio: wear anything with anything. All rights reserved.

#include "wearany.h"

#include <algorithm>
#include <atomic>
#include <cstring>
#include <intrin.h>
#include <iterator>

#include "third_party/minhook/include/MinHook.h"
#include "overhook.h"
#include "config.h"
#include "perf.h"

namespace wearany {
namespace {
struct Kind { uint32_t group; uint8_t kind; };
constexpr Kind kKinds[] = {
#include "wearkinds.inc"
};
constexpr uint64_t kList = 0x2778000, kCollect = 0x2776D40, kLookPass = 0x2791BB0, kBuildPass = 0x27A7630, kRow = 0x3E49510;
constexpr uint64_t kFromFill = 0x2772820, kFromNative = 0x3EB1DDC;
constexpr uint8_t kListGame[] = {0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xEC, 0x20, 0x48, 0x89, 0xD6, 0xE8},
                  kCollectGame[] = {0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x83, 0xEC, 0x28, 0x89, 0xCB, 0x89, 0xD7, 0x31},
                  kLookGame[] = {0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0xB8, 0x88, 0x60, 0x00, 0x00, 0xE8},
                  kBuildGame[] = {0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53, 0xB8, 0x48, 0x60, 0x00, 0x00, 0xE8},
                  kRowGame[] = {0x56, 0x0F, 0xB7, 0x05};

struct Row { uint32_t room, count; const uint32_t* list; };
struct Set { uint32_t room, count; uint32_t* slot; };
using ListFn = void (*)(uint32_t, Set*);
using CollectFn = void (*)(uint32_t, uint32_t, Set*);
using PassFn = void (*)(uint64_t);
ListFn g_list = nullptr;
CollectFn g_collect = nullptr;
PassFn g_look = nullptr, g_build = nullptr;
overhook::Slot g_hooks[] = {{kList, "wear anything: the take-off list"}, {kCollect, "wear anything: a new piece"},
                            {kLookPass, "wear anything: the look pass"}, {kBuildPass, "wear anything: the build pass"}};
uint64_t g_base = 0;
std::atomic<bool> g_off{false};
std::atomic<uint32_t> g_heads[16];
thread_local bool t_fill = false, t_on = false;

uint64_t kinds(uint32_t group) {
    uint64_t bits = 0;
    for (auto* k = std::lower_bound(std::begin(kKinds), std::end(kKinds), group, [](const Kind& a, uint32_t g) { return a.group < g; });
         k != std::end(kKinds) && k->group == group; ++k) bits |= uint64_t(1) << k->kind;
    return bits;
}
static_assert([] { for (auto& k : kKinds) if (k.kind > 63) return false; return true; }());

bool put(Set* s, uint32_t v) {
    const uint32_t mask = s->room - 1;
    uint32_t i = v & mask;
    while (s->slot[i] && s->slot[i] != v) i = (i + 1) & mask;
    if (s->slot[i] == v) return true;
    s->slot[i] = v;
    s->count++;
    return true;
}

bool shortList(uint32_t group, Set* set) {
    perf::Scope perfScope(perf::kHookWearAny);
    const uint64_t mine = kinds(group);
    if (!mine) return false;
    const Row* row = reinterpret_cast<const Row* (*)(uint32_t)>(g_base + kRow)(group);
    if (!row || !row->count) return true;
    if (!set->room || (set->room & (set->room - 1)) || set->count + row->count >= set->room / 2) return false;
    for (uint32_t i = 0; i < row->count; ++i) {
        const uint32_t v = row->list[i];
        if (!v) continue;
        const uint64_t theirs = kinds(v);
        if (!theirs || (theirs & mine)) put(set, v);
    }
    return true;
}
void onList(uint32_t group, Set* set) {
    const uint64_t from = reinterpret_cast<uint64_t>(_ReturnAddress()) - g_base;
    if (g_off.load(std::memory_order_relaxed) || !(t_on || from == kFromNative) || !shortList(group, set)) g_list(group, set);
}

struct On {
    const bool was = t_on;
    explicit On(bool on) { t_on = on; }
    ~On() { t_on = was; }
};

void onCollect(uint32_t kit, uint32_t style, Set* set) {
    const uint64_t from = reinterpret_cast<uint64_t>(_ReturnAddress()) - g_base;
    On on(from == kFromFill && t_fill);
    g_collect(kit, style, set);
}

bool hasLead(uint64_t pieces) {
    __try {
        const uint32_t n = *reinterpret_cast<const uint32_t*>(pieces);
        if (n > 1024) return false;
        for (uint32_t i = 0; i < n; ++i) {
            const uint64_t entry = *reinterpret_cast<const uint64_t*>(pieces + 8 + uint64_t(i >> 4) * 8) + uint64_t(i & 15) * 8;
            if (*reinterpret_cast<const uint8_t*>(entry) != 4) continue;
            const uint32_t kit = *reinterpret_cast<const uint32_t*>(entry + 4);
            for (const auto& h : g_heads) {
                const uint32_t id = h.load(std::memory_order_relaxed);
                if (!id) break;
                if (id == kit) return true;
            }
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) {}
    return false;
}
bool leadIn(uint64_t pieces) {
    perf::Scope perfScope(perf::kHookWearAny);
    return hasLead(pieces);
}
void onLook(uint64_t look) {
    On on(leadIn(look + 0x2D8));
    g_look(look);
}
void onBuild(uint64_t pieces) {
    On on(leadIn(pieces));
    g_build(pieces);
}
void say(const char* line) { ws::log("%s", line); }
}

void head(uint32_t kit) {
    if (!g_base || !kit) return;
    for (auto& h : g_heads) {
        uint32_t was = h.load(std::memory_order_relaxed);
        if (was == kit) return;
        if (!was && h.compare_exchange_strong(was, kit)) {
            ws::log("wear anything: head %08X known", kit);
            return;
        }
        if (was == kit) return;
    }
}
void fill(bool leadPiece) { t_fill = leadPiece; }

int install(uint64_t base) {
    struct { const uint8_t* game; size_t n; void* ours; void* onward; } const what[] = {
        {kListGame, sizeof kListGame, reinterpret_cast<void*>(&onList), &g_list}, {kCollectGame, sizeof kCollectGame, reinterpret_cast<void*>(&onCollect), &g_collect},
        {kLookGame, sizeof kLookGame, reinterpret_cast<void*>(&onLook), &g_look}, {kBuildGame, sizeof kBuildGame, reinterpret_cast<void*>(&onBuild), &g_build}};
    if (memcmp(reinterpret_cast<const void*>(base + kRow), kRowGame, sizeof kRowGame) != 0) return 0;
    for (int i = 0; i < 4; ++i) {
        g_hooks[i].fn = reinterpret_cast<uint8_t*>(base + g_hooks[i].id);
        if (!overhook::jumps(g_hooks[i].fn) && memcmp(g_hooks[i].fn, what[i].game, what[i].n) != 0) return 0;
    }
    MH_STATUS st = MH_Initialize();
    if (st != MH_OK && st != MH_ERROR_ALREADY_INITIALIZED) return 0;
    g_base = base;
    bool ok = true;
    for (int i = 0; i < 4 && ok; ++i) ok = overhook::make(g_hooks[i], what[i].ours, what[i].onward, true, say) && overhook::queue(g_hooks[i], true, say);
    if (!ok || MH_ApplyQueued() != MH_OK) {
        for (auto& h : g_hooks) if (h.created) MH_RemoveHook(h.fn), h.created = false;
        g_base = 0;
        return 0;
    }
    for (auto& h : g_hooks) overhook::queued(h, true);
    return 4;
}

void tick() {
    static bool tried = false;
    if (tried || !getGameBase()) return;
    tried = true;
    if (!cfg::wearAnything) return;
    const char* why = getGameVersion() != ws::kGameBuild ? "not game build 1.0.2.1" : !cfg::noFiller ? "it needs no_filler = 1" : nullptr;
    if (!why && !install(reinterpret_cast<uint64_t>(getGameBase()))) why = "the game's code is not as expected";
    ws::log("wear anything: clothes of different kinds stay on together (wear_anything = 1): %s%s", why ? "NOT on: " : "on", why ? why : "");
}

void onUnload(bool processExit) {
    if (processExit || !g_base) return;
    g_off = true;
    void* const onward[] = {reinterpret_cast<void*>(g_list), reinterpret_cast<void*>(g_collect), reinterpret_cast<void*>(g_look), reinterpret_cast<void*>(g_build)};
    for (int i = 0; i < 4; ++i) {
        auto& h = g_hooks[i];
        if (!h.enabled) continue;
        if (!overhook::covered(h)) {
            MH_DisableHook(h.fn);
            h.enabled = false;
            continue;
        }
        overhook::g_keep = true;
        ws::log("%s: unload: another mod is hooked on top: %s", h.name, overhook::passOn(h, onward[i]) ? "its calls go on to the game" : "it could NOT be led past ours");
    }
}
}
