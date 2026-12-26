// Wardrobe Studio: eye looks of our own. All rights reserved.
#include "eyelooks.h"
#include "common.h"
#include "perf.h"
#include "third_party/minhook/include/MinHook.h"
#include "overhook.h"
#include <atomic>
#include <cstring>
#include <vector>

namespace eyelooks {
namespace {
constexpr uint32_t kImageSize = 0x0B06D000u;
constexpr uint64_t kTake = 0x5524FD0;
constexpr uint8_t kTakeGame[12] = {0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53};
constexpr uint64_t kCount = 0xA9D7B60;
constexpr size_t kRow = 0xB0;
constexpr uint32_t kLike = 0xF536874Bu;
struct Table { uint8_t* rows; uint16_t count, room; };
struct Row { uint32_t name, iris, inner, pupil; float dark, light; };
constexpr Row kRows[] = {
#include "eyerows.inc"
};

using Take = void (*)(Table*);
Take g_take = nullptr;
overhook::Slot g_hook{kTake, "eye looks: the game's table"};
uint64_t g_base = 0;

uint32_t nameOf(const uint8_t* row) { uint32_t n; memcpy(&n, row, 4); return n; }

std::vector<uint8_t> longer(const Table& t, int& added) {
    std::vector<uint8_t> v;
    added = 0;
    const uint8_t* like = nullptr;
    for (int i = 0; i < t.count && !like; ++i) if (nameOf(t.rows + i * kRow) == kLike) like = t.rows + i * kRow;
    if (!like) return v;
    v.assign(t.rows, t.rows + t.count * kRow);
    for (const Row& r : kRows) {
        bool there = false;
        for (size_t at = 0; at < v.size() && !there; at += kRow) there = nameOf(v.data() + at) == r.name;
        if (there) continue;
        uint8_t one[kRow];
        memcpy(one, like, kRow);
        memcpy(one, &r.name, 4);
        memcpy(one + 8, &r.iris, 12);
        memcpy(one + 0x14, &r.dark, 8);
        memset(one + 0xA0, 0, 16);
        v.insert(v.end(), one, one + kRow);
        ++added;
    }
    if (!added) v.clear();
    return v;
}

void onTake(Table* t) {
    int added = 0;
    std::vector<uint8_t> v;
    if (t && t->rows && t->count && t->count < 4096) v = longer(*t, added);
    if (v.empty()) {
        perf::game(perf::kHookEyeLooks, g_take, t);
        ws::log("eye looks: NONE added (table of %d)", t ? t->count : 0);
        return;
    }
    const Table was = *t;
    t->rows = v.data();
    t->count = t->room = static_cast<uint16_t>(was.count + added);
    perf::game(perf::kHookEyeLooks, g_take, t);
    *t = was;
    ws::log("eye looks: %d of ours behind the game's %d, the engine has %d", added, was.count, *reinterpret_cast<uint16_t*>(g_base + kCount));
}

void install(uint64_t base) {
    const auto nt = reinterpret_cast<IMAGE_NT_HEADERS64*>(base + reinterpret_cast<IMAGE_DOS_HEADER*>(base)->e_lfanew);
    if (getGameVersion() != ws::kGameBuild || nt->OptionalHeader.SizeOfImage < kImageSize) return;
    g_base = base;
    const int have = *reinterpret_cast<uint16_t*>(base + kCount);
    const auto say = [](const char* line) { ws::log("%s", line); };
    const char* why = nullptr;
    g_hook.fn = reinterpret_cast<uint8_t*>(base + kTake);
    if (!overhook::jumps(g_hook.fn) && memcmp(g_hook.fn, kTakeGame, sizeof kTakeGame) != 0) why = "its code is not as expected";
    if (!why) {
        MH_STATUS st = MH_Initialize();
        if (st != MH_OK && st != MH_ERROR_ALREADY_INITIALIZED) why = MH_StatusToString(st);
        else if (!overhook::make(g_hook, reinterpret_cast<void*>(perf::hooked<perf::kHookEyeLooks, &onTake>), &g_take, true, say)) why = "see above";
        else if ((st = MH_EnableHook(g_hook.fn)) != MH_OK) why = MH_StatusToString(st);
        else overhook::queued(g_hook, true);
    }
    ws::log("eye looks: %s%s%s", why ? "hook NOT on: " : "waiting for the game's table", why ? why : "", have ? " (it was loaded before us: rows added earlier stay, new ones need a restart)" : "");
}

DWORD WINAPI earlyThread(void* module) {
    {
        perf::Scope perfScope(perf::kEarlyThread);
        void* base = nullptr;
        for (int i = 0; i < 6000 && !(base = getGameBase()); i++) Sleep(20);
        if (base) install(reinterpret_cast<uint64_t>(base));
    }
    FreeLibraryAndExitThread(static_cast<HMODULE>(module), 0);
}
}

void early() {
    HMODULE held = nullptr;
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS, reinterpret_cast<LPCWSTR>(&earlyThread), &held)) return;
    if (HANDLE thread = CreateThread(nullptr, 0, earlyThread, held, 0, nullptr)) CloseHandle(thread);
    else FreeLibrary(held);
}

void onUnload(bool processExit) {
    if (processExit || !g_hook.enabled) return;
    if (overhook::covered(g_hook)) {
        overhook::g_keep = true;
        overhook::passOn(g_hook, reinterpret_cast<void*>(g_take));
    } else {
        MH_DisableHook(g_hook.fn);
    }
    g_hook.enabled = false;
}
}
