// Wardrobe Studio: "has this bone?" for an object without a skeleton. All rights reserved.

#include "boneguard.h"

#include <atomic>
#include <cstring>
#include <windows.h>
#include "third_party/minhook/include/MinHook.h"

#include "overhook.h"
#include "ui.h"

namespace boneguard {
namespace {
constexpr uint64_t kCheck = 0x4F9F6D0;
constexpr uint32_t kImageSize = 0x0B06D000u;
constexpr uint8_t kStart[] = {0x48, 0x83, 0xEC, 0x28, 0x4C, 0x8D, 0x44, 0x24, 0x24, 0xE8};
using Check = bool (*)(void* skeleton, uint32_t bone);
Check g_game = nullptr;
std::atomic<long long> g_saved{0};
bool answer(void* skeleton, uint32_t bone) {
    if (skeleton) return perf::game(perf::kHookBone, g_game, skeleton, bone);
    g_saved.fetch_add(1, std::memory_order_relaxed);
    return false;
}
}

long long saved() { return g_saved.load(); }

bool put(uint8_t* check) {
    const char* why = !overhook::jumps(check) && memcmp(check, kStart, sizeof kStart) != 0 ? "its code is not as expected" : nullptr;
    if (!why) {
        MH_STATUS st = MH_Initialize();
        if (st == MH_OK || st == MH_ERROR_ALREADY_INITIALIZED) st = MH_CreateHook(check, reinterpret_cast<void*>(perf::hooked<perf::kHookBone, &answer>), reinterpret_cast<void**>(&g_game));
        if (st == MH_OK) st = MH_EnableHook(check);
        if (st != MH_OK) why = MH_StatusToString(st);
    }
    ws::log("bone guard: %s%s", why ? "NOT on: " : "on: objects without a skeleton no longer crash the game", why ? why : "");
    return !why;
}

bool on() {
    static int state = -1;
    if (state >= 0) return state == 1;
    const auto base = reinterpret_cast<uint8_t*>(getGameBase());
    if (!base) return false;
    const auto nt = reinterpret_cast<IMAGE_NT_HEADERS64*>(base + reinterpret_cast<IMAGE_DOS_HEADER*>(base)->e_lfanew);
    state = getGameVersion() == ws::kGameBuild && nt->OptionalHeader.SizeOfImage >= kImageSize && put(base + kCheck);
    return state == 1;
}
}
