// Wardrobe Studio: the player opens a wardrobe of the game: what is worn at that moment counts as owned, so the look can be saved there. All rights reserved.

#include "wardrobeopen.h"

#include <atomic>
#include <cstring>

#include "third_party/minhook/include/MinHook.h"
#include "overhook.h"

#include "autoadd.h"
#include "config.h"
#include "nativeshop.h"
#include "scriptcode.h"
#include "takeoff.h"

namespace wardrobeopen {
namespace {
constexpr uint64_t kNative = 0x4BD8670;
constexpr uint8_t kNativeGame[] = {0x56, 0x57, 0x48, 0x83, 0xEC, 0x38, 0x83, 0x79, 0x10, 0x00};
constexpr uint32_t kFlag = 369, kCall = 0x7B28F4;
constexpr uint64_t kGiveUp = 3000;
using NativeFn = void (*)(void*);
NativeFn g_game = nullptr;
overhook::Slot g_hook{0x40BE3B9CE6EC01B3ull, "a wardrobe opens"};
std::atomic<bool> g_off{false};
std::atomic<uint32_t> g_opens{0};

bool opens(uint64_t thread) {
    const uint64_t frame = thread ? *reinterpret_cast<const uint64_t*>(thread + 0x48) : 0;
    if (frame < 0x10000) return false;
    const uint64_t at = *reinterpret_cast<const uint64_t*>(frame), program = *reinterpret_cast<const uint64_t*>(frame + 8);
    if (program < 0x10000 || *reinterpret_cast<const uint32_t*>(program + 0x10) != scriptcode::kShared) return false;
    return at == *reinterpret_cast<const uint64_t*>(program + 0xE8) + kCall;
}
void onNative(void* call) {
    __try {
        const uint64_t* a = *static_cast<uint64_t**>(call);
        if (static_cast<uint32_t>(a[2]) == kFlag && static_cast<uint32_t>(a[3]) && !g_off.load(std::memory_order_relaxed) && opens(nativeshop::scriptThread())) ++g_opens;
    } __except (EXCEPTION_EXECUTE_HANDLER) {}
    perf::game(perf::kHookWardrobe, g_game, call);
}
void say(const char* line) { ws::log("%s", line); }

void hook() {
    const uint64_t base = reinterpret_cast<uint64_t>(getGameBase());
    g_hook.fn = reinterpret_cast<uint8_t*>(base + kNative);
    const char* why = !overhook::jumps(g_hook.fn) && memcmp(g_hook.fn, kNativeGame, sizeof kNativeGame) != 0 ? "its code is not as expected" : nullptr;
    if (!why) {
        MH_STATUS st = MH_Initialize();
        if (st == MH_ERROR_ALREADY_INITIALIZED) st = MH_OK;
        if (st == MH_OK && !overhook::make(g_hook, reinterpret_cast<void*>(perf::hooked<perf::kHookWardrobe, &onNative>), &g_game, true, say)) why = "no hook";
        if (!why && st == MH_OK) st = MH_EnableHook(g_hook.fn);
        if (!why && st != MH_OK) why = MH_StatusToString(st);
    }
    if (!why) overhook::queued(g_hook, true);
    ws::log("own worn: what is worn when a wardrobe of the game is opened counts as owned: %s%s", why ? "NOT on: " : "on", why ? why : "");
}
}

void tick() {
    static bool tried = false;
    if (!tried) {
        if (!cfg::ownWorn || !getGameBase()) return;
        tried = true;
        if (getGameVersion() == ws::kGameBuild) hook();
        return;
    }
    static uint32_t seen = 0;
    static uint64_t since = 0;
    const uint32_t n = g_opens.load();
    if (n != seen) seen = n, since = ws::now();
    if (!since) return;
    if (!cfg::ownWorn) { since = 0; return; }
    static unsigned worn[512];
    const int pieces = takeoff::wornKits(ws::me(), worn, 512);
    if (pieces <= 0 && ws::now() - since < kGiveUp) return;
    since = 0;
    ws::log("own worn: a wardrobe of the game opens, %d pieces and body parts worn", pieces > 0 ? pieces : 0);
    if (pieces > 0) autoadd::atWardrobe(worn, pieces);
}

void onUnload(bool processExit) {
    if (processExit || !g_hook.enabled) return;
    g_off = true;
    if (!overhook::covered(g_hook)) {
        MH_DisableHook(g_hook.fn);
        g_hook.enabled = false;
        return;
    }
    overhook::g_keep = true;
    const bool on = overhook::passOn(g_hook, reinterpret_cast<void*>(g_game));
    ws::log("own worn: unload: another mod is hooked on top: %s", on ? "its calls go on to the game" : "it could NOT be led past ours");
}
}
