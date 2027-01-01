// UiKit's input: keeping keys and pad buttons from the game while a plugin asks (uiBlockGameInput / Key / Pad), and
// reading every pad for the plugins (uiGetPadState, uiGetPadKind).
//
// Adapted from ViceHook (MIT, (c) 2026 Ethan Aldrich; see ..\NOTICE.md): the fork's src\input.cpp (GetAsyncKeyState,
// XInputGetState and larp's GameInput, pad kind) and upstream's SDL 3 part (larp builds that read pads with SDL 3).
//
// The layers feed the game's keyboard bindings from GetAsyncKeyState and its pads from XInputGetState, or under larp
// from the title's GameInput (larp implements it; PlayStation pads included) or from SDL 3 (other larp builds). UiKit
// hooks the ones present, with its own MinHook, and answers "not pressed" for what is blocked.
//
// Order beside a loader's own detours on the same functions: UiKit hooks only when a plugin first asks for a block
// (or, for SDL, first reads the pad), long after the loader hooked at its start, so UiKit's detour is the outer one:
// the game's calls pass UiKit first (blocked), the loader's own reads go through the loader's trampoline beneath
// UiKit (never blocked by UiKit), as with the fork. UiKit never removes these hooks (it is pinned): a hot reload cannot
// leave a chain jumping into freed code.
//
// GameInput's GetGamepadState is not hooked in its code: what stands in the reading's table there may be another mod's
// own stub (Kerosene's), which that mod must find unchanged (issue 52). UiKit's function takes the table entry only
// while a block is on, and puts back what stood there as soon as none is. The fork hooks the function only once a pad
// is there, so UiKit waits until the function already carries a detour, or 10 s after it first saw a GameInput pad (no
// loader is going to hook it then).
#define UIKIT_BUILDING
#include <windows.h>
#include <xinput.h>

#include <algorithm>
#include <atomic>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <string>
#include <vector>

#include "MinHook.h"
#include "internal.h"
#include "../../shared/uikit.h"

namespace {

using KeyFn = SHORT(WINAPI*)(int);
using PadFn = DWORD(WINAPI*)(DWORD, XINPUT_STATE*);
KeyFn g_key;   // the original GetAsyncKeyState once hooked
PadFn g_pad;   // XInputGetState: the trampoline once hooked, else the function itself (null without XInput)
PadFn g_padRead;

// The blocks every script asked, merged (overlay.cpp), and when that was last done.
std::atomic<uint32_t> g_block, g_padMask;
std::atomic<uint64_t> g_keyMask[4];
std::atomic<ULONGLONG> g_blockAt;

bool live() {
    // A block lapses when the scripts stop (pause menu, loading): never strand the player.
    return GetTickCount64() - g_blockAt.load(std::memory_order_relaxed) < 500;
}
bool keyBlocked(int vk) {
    if (!live()) return false;
    if (g_block.load(std::memory_order_relaxed) & UI_BLOCK_KEYBOARD) return true;
    return vk > 0 && vk < 256 && ((g_keyMask[vk >> 6].load(std::memory_order_relaxed) >> (vk & 63)) & 1);
}
uint32_t padBlocked() { return live() ? g_padMask.load(std::memory_order_relaxed) : 0; }

SHORT WINAPI hkKey(int vk) { return keyBlocked(vk) ? 0 : g_key(vk); }

// Looked up about once a frame, not once per key: GetTickCount64 moves every 10 to 16 ms.
bool gameInFront() {
    static std::atomic<ULONGLONG> at{0};
    static std::atomic<bool> front{false};
    const ULONGLONG now = GetTickCount64();
    if (at.exchange(now, std::memory_order_relaxed) != now) {
        DWORD pid = 0;
        if (const HWND fg = GetForegroundWindow()) GetWindowThreadProcessId(fg, &pid);
        front.store(pid == GetCurrentProcessId(), std::memory_order_relaxed);
    }
    return front.load(std::memory_order_relaxed);
}

thread_local bool t_ours;  // UiKit's own read: never blocked

DWORD WINAPI hkPad(DWORD slot, XINPUT_STATE* state) {
    DWORD r = g_pad(slot, state);
    if (r == ERROR_SUCCESS && state && !t_ours) {
        const uint32_t m = padBlocked();
        state->Gamepad.wButtons &= ~WORD(m & 0xFFFF);
        if (m & UI_PAD_LT) state->Gamepad.bLeftTrigger = 0;
        if (m & UI_PAD_RT) state->Gamepad.bRightTrigger = 0;
        if (m & UI_PAD_LS) state->Gamepad.sThumbLX = state->Gamepad.sThumbLY = 0;
        if (m & UI_PAD_RS) state->Gamepad.sThumbRX = state->Gamepad.sThumbRY = 0;
    }
    return r;
}

std::mutex g_hookLock;
bool g_mhOk;

// The original is stored before the hook goes live: the layer's threads may call the target the moment it is on.
template <typename F>
bool hook(void* target, void* detour, F* original) {
    if (!target) return false;
    if (!g_mhOk) {
        MH_STATUS st = MH_Initialize();
        g_mhOk = st == MH_OK || st == MH_ERROR_ALREADY_INITIALIZED;
        if (!g_mhOk) return false;
    }
    void* tramp = nullptr;
    if (MH_CreateHook(target, detour, &tramp) != MH_OK) return false;
    F before = *original;
    *original = reinterpret_cast<F>(tramp);
    if (MH_EnableHook(target) != MH_OK) {
        *original = before;
        MH_RemoveHook(target);
        return false;
    }
    return true;
}

// True when the function starts with a jump (another module's detour is on it).
bool carriesDetour(const void* fn) {
    __try {
        const uint8_t* p = static_cast<const uint8_t*>(fn);
        return p[0] == 0xE9 || (p[0] == 0xFF && p[1] == 0x25) || (p[0] == 0x48 && p[1] == 0xB8 && p[10] == 0xFF);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return false;
    }
}

// ---- GameInput (larp's) ---------------------------------------------------------------------------------------
// The title imports GameInputCreate from GameInput.dll (ordinal 1), bound by larp. UiKit calls it, reads the newest
// gamepad reading (IGameInput::GetCurrentReading, vtable 4) and hooks the reading's GetGamepadState
// (IGameInputReading vtable 22). Vtable order and structs from the Windows SDK's GameInput.h (the v0 API).
struct GIGamepadState {  // GameInputGamepadState
    uint32_t buttons;
    float leftTrigger, rightTrigger, leftX, leftY, rightX, rightY;
};
struct GIDeviceInfo {  // the start of GameInputDeviceInfo
    uint32_t infoSize;
    uint16_t vendorId, productId;
};
constexpr uint32_t kGIKindGamepad = 0x00040000;
using GICreate = HRESULT(WINAPI*)(void** gameInput);
using GIGetReading = HRESULT(WINAPI*)(void* self, uint32_t kind, void* device, void** reading);
using GIRelease = ULONG(WINAPI*)(void* self);
using GIGetDevice = void(WINAPI*)(void* self, void** device);
using GIGetDeviceInfo = const GIDeviceInfo*(WINAPI*)(void* self);
using GIGetGamepad = bool(WINAPI*)(void* self, GIGamepadState* state);
void** vt(void* obj) { return *static_cast<void***>(obj); }

void* g_gi;                 // our IGameInput
void* g_giTarget;           // GetGamepadState (from the first reading)
bool g_giRead;              // reading is on (off after a fault)
ULONGLONG g_giRetry, g_giFirstPad;
bool g_giGaveUp;
std::atomic<bool> g_wantPads{false}, g_wantKeys{false};

const struct { uint32_t gi; WORD xi; } kGIMap[] = {
    {0x0001, XINPUT_GAMEPAD_START},         {0x0002, XINPUT_GAMEPAD_BACK},
    {0x0004, XINPUT_GAMEPAD_A},             {0x0008, XINPUT_GAMEPAD_B},
    {0x0010, XINPUT_GAMEPAD_X},             {0x0020, XINPUT_GAMEPAD_Y},
    {0x0040, XINPUT_GAMEPAD_DPAD_UP},       {0x0080, XINPUT_GAMEPAD_DPAD_DOWN},
    {0x0100, XINPUT_GAMEPAD_DPAD_LEFT},     {0x0200, XINPUT_GAMEPAD_DPAD_RIGHT},
    {0x0400, XINPUT_GAMEPAD_LEFT_SHOULDER}, {0x0800, XINPUT_GAMEPAD_RIGHT_SHOULDER},
    {0x1000, XINPUT_GAMEPAD_LEFT_THUMB},    {0x2000, XINPUT_GAMEPAD_RIGHT_THUMB},
};

// UiKit's function in the readings' table (hkGIGamepad), only while a block is on. Every reading of a layer shares one
// table. g_giUnder is what stood there, set before ours goes in.
constexpr ULONGLONG kGIAskMs = 100;  // asked for this recently: stay in, the block goes live at the asker's uiFrame
std::atomic<GIGetGamepad> g_giUnder{nullptr};
std::atomic<void**> g_giSlot{nullptr};
std::atomic<bool> g_giIn{false};       // ours stands in the slot
std::atomic<bool> g_giCovered{false};  // another mod put its own over ours and may call ours for good: g_giUnder is fixed
std::atomic<ULONGLONG> g_giAskAt{0};   // the last time a pad block was asked for
std::mutex g_giSlotLock;               // the slot's writes; the game's thread only ever tries it
thread_local bool t_giProbe, t_giHit;  // is ours called when the game calls the slot?

// Puts `to` in the slot if `from` stands there. The page stays writable (this runs at every box). A write that faults,
// because another mod changed the protection in between, is only a "no": tried again later.
bool giSwap(void** slot, void* from, void* to) {
    __try {
        MEMORY_BASIC_INFORMATION mbi{};
        if (!VirtualQuery(slot, &mbi, sizeof mbi)) return false;
        constexpr DWORD kExec = PAGE_EXECUTE | PAGE_EXECUTE_READ | PAGE_EXECUTE_READWRITE | PAGE_EXECUTE_WRITECOPY;
        constexpr DWORD kWrite = PAGE_READWRITE | PAGE_WRITECOPY | PAGE_EXECUTE_READWRITE | PAGE_EXECUTE_WRITECOPY;
        DWORD old = 0;
        if (!(mbi.Protect & kWrite) &&
            !VirtualProtect(slot, sizeof(void*), (mbi.Protect & kExec) ? PAGE_EXECUTE_READWRITE : PAGE_READWRITE, &old))
            return false;
        return InterlockedCompareExchangePointer(slot, to, from) == from;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return false;
    }
}

bool WINAPI hkGIGamepad(void* self, GIGamepadState* st);

// No block is on: the slot gets back what stood there. If another mod put its own over ours, that stays, and ours
// under it (it only passes on then).
void giOut() {
    std::unique_lock<std::mutex> lock(g_giSlotLock, std::try_to_lock);
    if (!lock || !g_giIn) return;
    void** slot = g_giSlot;
    void* ours = reinterpret_cast<void*>(&hkGIGamepad);
    if (!giSwap(slot, ours, reinterpret_cast<void*>(g_giUnder.load())) && *slot != ours) g_giCovered = true;
    if (*slot != ours) g_giIn = false;  // else the write failed: again at the next read
}

bool WINAPI hkGIGamepad(void* self, GIGamepadState* st) {
    if (t_giProbe) t_giHit = true;
    bool r = g_giUnder.load()(self, st);
    const uint32_t m = padBlocked();
    if (!m && g_giIn && GetTickCount64() - g_giAskAt.load(std::memory_order_relaxed) >= kGIAskMs) giOut();
    if (t_ours || !r || !st) return r;
    if (m) {
        for (auto& k : kGIMap) if (m & k.xi) st->buttons &= ~k.gi;
        if (m & UI_PAD_LT) st->leftTrigger = 0;
        if (m & UI_PAD_RT) st->rightTrigger = 0;
        if (m & UI_PAD_LS) st->leftX = st->leftY = 0;
        if (m & UI_PAD_RS) st->rightX = st->rightY = 0;
    }
    return r;
}

// The RVA of the GameInputCreate import slot in an image's import table, or 0. rvaToPtr maps an RVA to readable bytes.
template <typename F>
uint32_t giSlotIn(IMAGE_NT_HEADERS64* nt, F rvaToPtr) {
    const auto& dir = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    if (!dir.VirtualAddress) return 0;
    auto d = static_cast<IMAGE_IMPORT_DESCRIPTOR*>(rvaToPtr(dir.VirtualAddress));
    for (; d && d->Name; d++) {
        auto name = static_cast<char*>(rvaToPtr(d->Name));
        if (!name || _stricmp(name, "GameInput.dll") != 0) continue;
        auto names = static_cast<IMAGE_THUNK_DATA64*>(rvaToPtr(d->OriginalFirstThunk ? d->OriginalFirstThunk : d->FirstThunk));
        for (int i = 0; names && names[i].u1.AddressOfData; i++) {
            const ULONGLONG n = names[i].u1.AddressOfData;
            bool create = false;
            if (IMAGE_SNAP_BY_ORDINAL64(n)) create = IMAGE_ORDINAL64(n) == 1;
            else if (auto ibn = static_cast<IMAGE_IMPORT_BY_NAME*>(rvaToPtr(uint32_t(n & 0x7FFFFFFF))))
                create = strcmp(ibn->Name, "GameInputCreate") == 0;
            if (create) return d->FirstThunk + uint32_t(i * sizeof(IMAGE_THUNK_DATA64));
        }
    }
    return 0;
}

// The slot's RVA in a mapped copy of the exe file; 1 = another build than the running game, 0 = not found.
uint32_t giSlotInFile(uint8_t* file, uint64_t fileSize, uint8_t* game) {
    __try {
        auto nt = reinterpret_cast<IMAGE_NT_HEADERS64*>(file + reinterpret_cast<IMAGE_DOS_HEADER*>(file)->e_lfanew);
        auto ntGame = reinterpret_cast<IMAGE_NT_HEADERS64*>(game + reinterpret_cast<IMAGE_DOS_HEADER*>(game)->e_lfanew);
        if (nt->FileHeader.TimeDateStamp != ntGame->FileHeader.TimeDateStamp) return 1;
        auto sec = IMAGE_FIRST_SECTION(nt);
        const int nsec = nt->FileHeader.NumberOfSections;
        return giSlotIn(nt, [&](uint32_t rva) -> void* {
            for (int i = 0; i < nsec; i++) {
                const uint32_t va = sec[i].VirtualAddress, len = std::max(sec[i].Misc.VirtualSize, sec[i].SizeOfRawData);
                if (rva >= va && rva < va + len) {
                    const uint64_t off = uint64_t(rva - va) + sec[i].PointerToRawData;
                    return off < fileSize ? file + off : nullptr;
                }
            }
            return nullptr;
        });
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return 0;
    }
}

// larp clears the loaded image's import table after binding it, so the slot is found in the game exe on disk (the
// folder named in larp's game-dir.txt, beside larp's bin folder) and read in memory.
uint32_t giSlotOnDisk(uint8_t* game) {
    wchar_t exe[MAX_PATH];
    if (!GetModuleFileNameW(nullptr, exe, MAX_PATH)) return 0;
    std::wstring dirTxt(exe);
    dirTxt.resize(dirTxt.find_last_of(L"\\/") + 1);
    dirTxt += L"..\\game-dir.txt";
    HANDLE f = CreateFileW(dirTxt.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, 0, nullptr);
    if (f == INVALID_HANDLE_VALUE) return 0;
    char buf[1024] = {};
    DWORD got = 0;
    ReadFile(f, buf, sizeof buf - 1, &got, nullptr);
    CloseHandle(f);
    std::string dir(buf, got);
    if (dir.rfind("\xEF\xBB\xBF", 0) == 0) dir.erase(0, 3);
    while (!dir.empty() && (dir.back() == '\r' || dir.back() == '\n' || dir.back() == ' ' || dir.back() == '\\')) dir.pop_back();
    wchar_t wdir[MAX_PATH] = {};
    if (!MultiByteToWideChar(CP_UTF8, 0, dir.c_str(), -1, wdir, MAX_PATH)) return 0;
    std::wstring path = std::wstring(wdir) + L"\\game_scarlett_master.exe";
    HANDLE h = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING, 0, nullptr);
    if (h == INVALID_HANDLE_VALUE) return 0;
    LARGE_INTEGER size{};
    GetFileSizeEx(h, &size);
    HANDLE m = CreateFileMappingW(h, nullptr, PAGE_READONLY, 0, 0, nullptr);
    CloseHandle(h);
    if (!m) return 0;
    auto file = static_cast<uint8_t*>(MapViewOfFile(m, FILE_MAP_READ, 0, 0, 0));
    CloseHandle(m);
    if (!file) return 0;
    uint32_t slot = giSlotInFile(file, uint64_t(size.QuadPart), game);
    UnmapViewOfFile(file);
    if (slot == 1) {
        ukLog("input: the game exe on disk is another build than the running game");
        slot = 0;
    }
    return slot;
}

// The same slot found in the loaded image alone, for layers without larp's game-dir.txt (VODKA). They clear the import
// directory after binding, but the entries stay: GameInput.dll's is the one whose Name field (offset 12) holds the
// address of that name. Method from Kerosene (MIT, src\pads.cpp). Only a slot bound outside the game image counts.
uint32_t giSlotByName(uint8_t* base) {
    static const char kName[] = "GameInput.dll";
    auto nt = reinterpret_cast<IMAGE_NT_HEADERS64*>(base + reinterpret_cast<IMAGE_DOS_HEADER*>(base)->e_lfanew);
    const uint32_t image = nt->OptionalHeader.SizeOfImage;
    auto sec = IMAGE_FIRST_SECTION(nt);
    for (int s = 0; s < nt->FileHeader.NumberOfSections; s++) {
        const uint32_t va = sec[s].VirtualAddress, ch = sec[s].Characteristics;
        if ((ch & IMAGE_SCN_MEM_EXECUTE) || !(ch & IMAGE_SCN_MEM_READ) || va >= image) continue;
        uint8_t* lo = base + va;
        const uint32_t len = std::min<uint32_t>(sec[s].Misc.VirtualSize, image - va);
        __try {
            for (uint32_t i = 0; i + sizeof kName <= len; i++) {
                const void* g = memchr(lo + i, 'G', len - i - (sizeof kName - 1));
                if (!g) break;
                i = uint32_t(static_cast<const uint8_t*>(g) - lo);
                if (_strnicmp(reinterpret_cast<const char*>(lo + i), kName, sizeof kName) != 0) continue;
                const uint32_t nameRva = va + i;
                for (uint32_t j = 0; j + sizeof(IMAGE_IMPORT_DESCRIPTOR) <= len; j += 4) {
                    auto d = reinterpret_cast<const IMAGE_IMPORT_DESCRIPTOR*>(lo + j);
                    if (d->Name != nameRva || !d->FirstThunk || d->FirstThunk > image - 8) continue;
                    const auto fn = *reinterpret_cast<uint8_t**>(base + d->FirstThunk);  // its only import: ordinal 1
                    if (fn && (fn < base || fn >= base + image)) return d->FirstThunk;
                }
            }
        } __except (EXCEPTION_EXECUTE_HANDLER) {
            continue;  // a page that cannot be read: the next section
        }
    }
    return 0;
}

GICreate findGameInputCreate() {
    uint8_t* base = ukGameImage();
    if (!base) return nullptr;
    auto nt = reinterpret_cast<IMAGE_NT_HEADERS64*>(base + reinterpret_cast<IMAGE_DOS_HEADER*>(base)->e_lfanew);
    uint32_t slot = giSlotIn(nt, [&](uint32_t rva) -> void* { return base + rva; });
    const char* from = "the import table";
    if (!slot) slot = giSlotOnDisk(base), from = "the game exe on disk";
    if (!slot) slot = giSlotByName(base), from = "its name in the loaded game";
    if (!slot) {
        ukLog("input: the game's GameInput was not found: only XInput and SDL 3 pads are read");
        return nullptr;
    }
    void* fn = *reinterpret_cast<void**>(base + slot);
    MEMORY_BASIC_INFORMATION at{};  // CNF 2 may bind an import to a stub of its own, outside every module
    const bool stub = fn && !ukModuleOf(base) && VirtualQuery(fn, &at, sizeof at) && at.State == MEM_COMMIT &&
                      (at.Protect & (PAGE_EXECUTE_READ | PAGE_EXECUTE_READWRITE | PAGE_EXECUTE));
    if (!fn || (!ukModuleOf(fn) && !stub)) return nullptr;
    ukLog("input: GameInputCreate found (slot game+0x%X, from %s)", slot, from);
    return reinterpret_cast<GICreate>(fn);
}

void* giReading() {
    void* rd = nullptr;
    if (FAILED(reinterpret_cast<GIGetReading>(vt(g_gi)[4])(g_gi, kGIKindGamepad, nullptr, &rd))) return nullptr;
    return rd;
}

// Ours into the slot, over `cur`. Not once another mod holds ours: changing what ours calls could close a circle.
bool giIn(void** slot, void* cur) {
    std::lock_guard<std::mutex> lock(g_giSlotLock);
    if (g_giCovered && (slot != g_giSlot || cur != reinterpret_cast<void*>(g_giUnder.load()))) return false;
    g_giUnder = reinterpret_cast<GIGetGamepad>(cur);
    g_giSlot = slot;
    g_giIn = giSwap(slot, cur, reinterpret_cast<void*>(&hkGIGamepad));
    return g_giIn;
}

void giStart(ULONGLONG now) {
    if (g_giTarget || g_giGaveUp || now < g_giRetry) return;
    g_giRetry = now + 2000;  // no pad yet, or not bound yet: look again later
    __try {
        if (!g_gi) {
            GICreate create = findGameInputCreate();
            if (!create) { g_giGaveUp = true; return; }  // the title doesn't use GameInput here
            HRESULT hr = create(&g_gi);
            if (FAILED(hr) || !g_gi) { g_gi = nullptr; return; }
        }
        void* rd = giReading();
        if (!rd) return;  // no pad connected yet
        g_giTarget = vt(rd)[22];
        reinterpret_cast<GIRelease>(vt(rd)[2])(rd);
        g_giRead = true;
        g_giFirstPad = now;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        g_giGaveUp = true;
        ukLog("input: GameInput faulted (0x%08X): GameInput pads are not read", GetExceptionCode());
    }
}

// Puts ours in the readings' table for a block (see the top of this file). Under g_padLock, on the asking thread.
void giBlock(ULONGLONG now) {
    static bool said, off;
    if (!g_giTarget || off || g_giIn) return;
    // The wait is for a loader that hooks it too. VISE does not, and there the menu would share the pad with the game.
    static const bool vise = GetModuleHandleW(L"vise_core.dll") != nullptr;
    if (!vise && !carriesDetour(g_giTarget) && now - g_giFirstPad < 10000) return;
    bool in = false;
    __try {
        void* rd = giReading();
        if (!rd) return;
        void** slot = &vt(rd)[22];
        void* cur = *slot;
        // Ours may already be called, under a mod that came during an earlier block.
        GIGamepadState s;
        t_ours = t_giProbe = true;
        t_giHit = false;
        reinterpret_cast<GIGetGamepad>(cur)(rd, &s);
        t_ours = t_giProbe = false;
        reinterpret_cast<GIRelease>(vt(rd)[2])(rd);
        in = t_giHit || giIn(slot, cur);
        if (t_giHit && cur == reinterpret_cast<void*>(&hkGIGamepad)) g_giIn = true;  // the mod over ours has gone again
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        t_ours = t_giProbe = false;
        off = true;
        ukLog("input: GameInput faulted (0x%08X): GameInput pads cannot be blocked", GetExceptionCode());
        return;
    }
    if (said) return;
    said = true;
    ukLog(in ? "input: GameInput pads can be blocked (GetGamepadState, only while a block is on)"
             : "input: GameInput's GetGamepadState not taken: those pads cannot be blocked");
}

GIGamepadState g_giState;
bool g_giOn;
int g_padKind = 1;  // the last GameInput pad: 1 Xbox (or other), 2 PlayStation

void giPoll(ULONGLONG now) {
    giStart(now);
    g_giOn = false;
    if (!g_giRead) return;
    __try {
        void* rd = giReading();
        if (!rd) return;
        t_ours = true;
        g_giOn = reinterpret_cast<GIGetGamepad>(vt(rd)[22])(rd, &g_giState);  // ours in it lets our own read through
        t_ours = false;
        static ULONGLONG kindAt;
        // CNF 2 ends the game at every GameInput call it has not built, and GetDevice is one (build ee424ca0e9 has Release,
        // the two key calls and GetGamepadState). Its Sony pads are found by sonyPadPlugged.
        if (!ukCnf() && g_giOn && now - kindAt > 3000) {  // which pad: Sony (vendor 0x054C) or not
            kindAt = now;
            void* dev = nullptr;
            reinterpret_cast<GIGetDevice>(vt(rd)[6])(rd, &dev);
            if (dev) {
                const GIDeviceInfo* info = reinterpret_cast<GIGetDeviceInfo>(vt(dev)[3])(dev);
                g_padKind = info && info->vendorId == 0x054C ? 2 : 1;
                reinterpret_cast<GIRelease>(vt(dev)[2])(dev);
            }
        }
        reinterpret_cast<GIRelease>(vt(rd)[2])(rd);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        t_ours = false;
        g_giOn = false;
        g_giRead = false;  // blocking goes on; only stop reading
        ukLog("input: reading GameInput faulted (0x%08X): GameInput pads are not read", GetExceptionCode());
    }
}

// ---- SDL 3 (larp builds that read pads with it) --------------------------------------------------------------
// From upstream ViceHook: no SDL call of UiKit's own (every SDL gamepad call takes SDL's joystick lock, which the
// layer's input thread can hold for long); the two functions the layer reads its pads with are hooked, and the pads
// are what the layer last read. Without SDL3.dll none of this runs.
enum : int { kSdlSouth, kSdlEast, kSdlWest, kSdlNorth, kSdlBack, kSdlGuide, kSdlStart, kSdlLeftStick,
             kSdlRightStick, kSdlLeftShoulder, kSdlRightShoulder, kSdlUp, kSdlDown, kSdlLeft, kSdlRight };
enum : int { kSdlLeftX, kSdlLeftY, kSdlRightX, kSdlRightY, kSdlLeftTrigger, kSdlRightTrigger, kSdlAxes };
const struct { int sdl; WORD bit; } kSdlButtons[] = {
    {kSdlSouth, XINPUT_GAMEPAD_A},       {kSdlEast, XINPUT_GAMEPAD_B},
    {kSdlWest, XINPUT_GAMEPAD_X},        {kSdlNorth, XINPUT_GAMEPAD_Y},
    {kSdlBack, XINPUT_GAMEPAD_BACK},     {kSdlStart, XINPUT_GAMEPAD_START},
    {kSdlLeftStick, XINPUT_GAMEPAD_LEFT_THUMB}, {kSdlRightStick, XINPUT_GAMEPAD_RIGHT_THUMB},
    {kSdlLeftShoulder, XINPUT_GAMEPAD_LEFT_SHOULDER}, {kSdlRightShoulder, XINPUT_GAMEPAD_RIGHT_SHOULDER},
    {kSdlUp, XINPUT_GAMEPAD_DPAD_UP},    {kSdlDown, XINPUT_GAMEPAD_DPAD_DOWN},
    {kSdlLeft, XINPUT_GAMEPAD_DPAD_LEFT}, {kSdlRight, XINPUT_GAMEPAD_DPAD_RIGHT},
};
WORD sdlBit(int b) {
    for (auto& k : kSdlButtons) if (k.sdl == b) return k.bit;
    return 0;
}

using SdlButtonFn = bool(__cdecl*)(void*, int);
using SdlAxisFn = int16_t(__cdecl*)(void*, int);
SdlButtonFn g_sdlButton;
SdlAxisFn g_sdlAxis;
HMODULE g_sdlMod;
ULONGLONG g_sdlLook;

constexpr int kSdlMax = 8;
constexpr ULONGLONG kSdlStaleMs = 1000;
constexpr ULONGLONG kSdlReuseMs = 5000;
struct SdlSeen {
    std::atomic<void*> pad;
    std::atomic<uint32_t> buttons;
    std::atomic<int16_t> axes[kSdlAxes];
    std::atomic<ULONGLONG> at;
};
SdlSeen g_sdlSeen[kSdlMax];

SdlSeen* sdlSlot(void* pad, ULONGLONG now) {
    if (!pad) return nullptr;
    for (auto& s : g_sdlSeen)
        if (s.pad.load(std::memory_order_relaxed) == pad) return &s;
    for (auto& s : g_sdlSeen) {
        void* old = s.pad.load(std::memory_order_relaxed);
        ULONGLONG at = s.at.load(std::memory_order_relaxed);
        if (old && (at >= now || now - at < kSdlReuseMs)) continue;
        if (!s.pad.compare_exchange_strong(old, pad)) continue;
        s.buttons.store(0, std::memory_order_relaxed);
        for (auto& a : s.axes) a.store(0, std::memory_order_relaxed);
        return &s;
    }
    return nullptr;
}

bool __cdecl hkSdlButton(void* pad, int b) {
    bool down = g_sdlButton(pad, b);
    if (b >= 0 && b < 32) {
        ULONGLONG now = GetTickCount64();
        if (SdlSeen* s = sdlSlot(pad, now)) {
            if (down) s->buttons.fetch_or(1u << b, std::memory_order_relaxed);
            else s->buttons.fetch_and(~(1u << b), std::memory_order_relaxed);
            s->at.store(now, std::memory_order_relaxed);
        }
    }
    if (down) {
        const WORD bit = sdlBit(b);
        if (bit && (padBlocked() & bit)) return false;
    }
    return down;
}

int16_t __cdecl hkSdlAxis(void* pad, int a) {
    int16_t v = g_sdlAxis(pad, a);
    if (a >= 0 && a < kSdlAxes) {
        ULONGLONG now = GetTickCount64();
        if (SdlSeen* s = sdlSlot(pad, now)) {
            s->axes[a].store(v, std::memory_order_relaxed);
            s->at.store(now, std::memory_order_relaxed);
        }
        const uint32_t m = padBlocked();
        if ((a == kSdlLeftTrigger && (m & UI_PAD_LT)) || (a == kSdlRightTrigger && (m & UI_PAD_RT))) return 0;
        if ((m & UI_PAD_LS) && (a == kSdlLeftX || a == kSdlLeftY)) return 0;
        if ((m & UI_PAD_RS) && (a == kSdlRightX || a == kSdlRightY)) return 0;
    }
    return v;
}

// Looks for SDL3.dll and hooks it (no SDL call); again every 2 s, so a reloaded SDL3.dll is hooked again. A hook on an
// old copy is left alone (UiKit never removes hooks).
void sdlFind(ULONGLONG now) {
    if (now < g_sdlLook) return;
    g_sdlLook = now + 2000;
    HMODULE m = GetModuleHandleW(L"SDL3.dll");
    if (!m || m == g_sdlMod) return;
    g_sdlMod = m;
    void* button = reinterpret_cast<void*>(GetProcAddress(m, "SDL_GetGamepadButton"));
    void* axis = reinterpret_cast<void*>(GetProcAddress(m, "SDL_GetGamepadAxis"));
    std::lock_guard<std::mutex> lock(g_hookLock);
    if (!button || !hook(button, reinterpret_cast<void*>(&hkSdlButton), &g_sdlButton)) {
        ukLog("input: SDL3.dll is loaded but SDL_GetGamepadButton is not hooked: its pads are not read or blocked");
        return;
    }
    const bool sticks = axis && hook(axis, reinterpret_cast<void*>(&hkSdlAxis), &g_sdlAxis);
    ukLog("input: SDL 3 pads read from the layer's own reads%s", sticks ? "" : " (no sticks or triggers)");
}

SHORT flipY(int16_t v) { return static_cast<SHORT>(v == -32768 ? 32767 : -v); }  // SDL: down positive; XInput: up
BYTE trigger(int16_t v) { return static_cast<BYTE>(v <= 0 ? 0 : v >> 7); }

// ---- every pad, merged -----------------------------------------------------------------------------------------
// Polling an empty XInput slot is slow (about a millisecond), so empty slots are only looked at again every 2 s.
std::mutex g_padLock;
XINPUT_STATE g_padState[XUSER_MAX_COUNT];
bool g_padOn[XUSER_MAX_COUNT];
ULONGLONG g_padRetry[XUSER_MAX_COUNT];
ULONGLONG g_padPolled;
XINPUT_GAMEPAD g_merged;
bool g_anyPad, g_sdlAny, g_xinputLooked;

SHORT stick(float v) { return SHORT(v >= 1.f ? 32767 : v <= -1.f ? -32767 : v * 32767.f); }
void mergeStick(SHORT& x, SHORT& y, SHORT nx, SHORT ny) {
    if (abs(int(nx)) + abs(int(ny)) > abs(int(x)) + abs(int(y))) x = nx, y = ny;
}
void merge(const XINPUT_GAMEPAD& g) {
    g_anyPad = true;
    g_merged.wButtons |= g.wButtons;
    g_merged.bLeftTrigger = std::max(g_merged.bLeftTrigger, g.bLeftTrigger);
    g_merged.bRightTrigger = std::max(g_merged.bRightTrigger, g.bRightTrigger);
    mergeStick(g_merged.sThumbLX, g_merged.sThumbLY, g.sThumbLX, g.sThumbLY);
    mergeStick(g_merged.sThumbRX, g_merged.sThumbRY, g.sThumbRX, g.sThumbRY);
}

PadFn xinputGetState() {
    if (!g_xinputLooked) {
        g_xinputLooked = true;
        HMODULE x = GetModuleHandleW(L"xinput1_4.dll");
        if (!x) x = LoadLibraryW(L"xinput1_4.dll");
        g_padRead = x ? reinterpret_cast<PadFn>(GetProcAddress(x, "XInputGetState")) : nullptr;
    }
    return g_pad ? g_pad : g_padRead;  // the trampoline once UiKit hooked it (reads beneath UiKit's block)
}

// Under g_padLock.
void pollPadsLocked() {
    const ULONGLONG now = GetTickCount64();
    if (now == g_padPolled) return;
    g_padPolled = now;
    g_merged = {};
    g_anyPad = g_sdlAny = false;
    sdlFind(now);
    giPoll(now);
    if (PadFn read = xinputGetState()) {
        t_ours = true;
        for (DWORD i = 0; i < XUSER_MAX_COUNT; i++) {
            if (!g_padOn[i] && now < g_padRetry[i]) continue;
            g_padOn[i] = read(i, &g_padState[i]) == ERROR_SUCCESS;
            if (!g_padOn[i]) g_padRetry[i] = now + 2000;
            else merge(g_padState[i].Gamepad);
        }
        t_ours = false;
    }
    if (g_giOn) {
        const GIGamepadState& s = g_giState;
        XINPUT_GAMEPAD g{};
        for (auto& k : kGIMap) if (s.buttons & k.gi) g.wButtons |= k.xi;
        g.bLeftTrigger = BYTE(std::min(1.f, std::max(0.f, s.leftTrigger)) * 255.f);
        g.bRightTrigger = BYTE(std::min(1.f, std::max(0.f, s.rightTrigger)) * 255.f);
        g.sThumbLX = stick(s.leftX);
        g.sThumbLY = stick(s.leftY);
        g.sThumbRX = stick(s.rightX);
        g.sThumbRY = stick(s.rightY);
        merge(g);
    }
    for (auto& s : g_sdlSeen) {
        ULONGLONG at = s.at.load(std::memory_order_relaxed);
        if (!s.pad.load(std::memory_order_relaxed) || !(at >= now || now - at < kSdlStaleMs)) continue;
        g_sdlAny = true;
        uint32_t bits = s.buttons.load(std::memory_order_relaxed);
        XINPUT_GAMEPAD g{};
        for (auto& b : kSdlButtons)
            if (bits & (1u << b.sdl)) g.wButtons |= b.bit;
        g.sThumbLX = s.axes[kSdlLeftX].load(std::memory_order_relaxed);
        g.sThumbLY = flipY(s.axes[kSdlLeftY].load(std::memory_order_relaxed));
        g.sThumbRX = s.axes[kSdlRightX].load(std::memory_order_relaxed);
        g.sThumbRY = flipY(s.axes[kSdlRightY].load(std::memory_order_relaxed));
        g.bLeftTrigger = trigger(s.axes[kSdlLeftTrigger].load(std::memory_order_relaxed));
        g.bRightTrigger = trigger(s.axes[kSdlRightTrigger].load(std::memory_order_relaxed));
        merge(g);
    }
}

// A Sony pad (vendor 0x054C) among the HID devices Windows sees. larp hands the title its DualSense as a plain
// GameInput pad, so GameInput's vendor id can't tell. Looked at again every 5 s.
bool sonyPadPlugged() {
    static ULONGLONG at;
    static bool sony;
    const ULONGLONG now = GetTickCount64();
    if (at && now - at < 5000) return sony;
    at = now;
    sony = false;
    UINT n = 0;
    if (GetRawInputDeviceList(nullptr, &n, sizeof(RAWINPUTDEVICELIST)) != 0 || !n) return sony;
    std::vector<RAWINPUTDEVICELIST> list(n);
    n = GetRawInputDeviceList(list.data(), &n, sizeof(RAWINPUTDEVICELIST));
    if (n == UINT(-1)) return sony;
    for (UINT i = 0; i < n && !sony; i++) {
        if (list[i].dwType != RIM_TYPEHID) continue;
        RID_DEVICE_INFO info{};
        info.cbSize = sizeof info;
        UINT size = sizeof info;
        if (GetRawInputDeviceInfoW(list[i].hDevice, RIDI_DEVICEINFO, &info, &size) == UINT(-1)) continue;
        sony = info.hid.dwVendorId == 0x054C && info.hid.usUsagePage == 1 && (info.hid.usUsage == 5 || info.hid.usUsage == 4);
    }
    return sony;
}

}  // namespace

void inputSetBlocks(uint32_t block, uint32_t pad, const uint64_t keys[4]) {
    g_block = block;
    g_padMask = pad;
    for (int i = 0; i < 4; i++) g_keyMask[i] = keys[i];
    g_blockAt = GetTickCount64();
}

void inputWant(bool keys, bool pads) {
    if (keys && !g_wantKeys.exchange(true)) {
        std::lock_guard<std::mutex> lock(g_hookLock);
        void* gaks = reinterpret_cast<void*>(GetProcAddress(GetModuleHandleW(L"user32.dll"), "GetAsyncKeyState"));
        if (hook(gaks, reinterpret_cast<void*>(&hkKey), &g_key))
            ukLog("input: keys can be blocked (GetAsyncKeyState hooked%s)", carriesDetour(gaks) ? ", after the loader's" : "");
        else
            ukLog("input: GetAsyncKeyState not hooked: keys cannot be blocked");
    }
    if (pads && !g_wantPads.exchange(true)) {
        {
            std::lock_guard<std::mutex> lock(g_hookLock);
            xinputGetState();
            void* get = reinterpret_cast<void*>(g_padRead);
            if (get && hook(get, reinterpret_cast<void*>(&hkPad), &g_pad))
                ukLog("input: XInput pads can be blocked (XInputGetState hooked)");
            else
                ukLog("input: XInputGetState %s", get ? "not hooked: XInput pads cannot be blocked" : "missing");
        }
        std::lock_guard<std::mutex> lock(g_padLock);
        pollPadsLocked();  // SDL / GameInput: found here, SDL hooked
    }
    if (pads) {  // every frame a pad block is asked for
        const ULONGLONG now = GetTickCount64();
        g_giAskAt = now;
        if (!g_giIn) {
            std::lock_guard<std::mutex> lock(g_padLock);
            giStart(now);
            giBlock(now);
        }
    }
}

// g_key is the trampoline once UiKit blocks keys: beneath our block, so the answer is the key itself.
UIKIT_API int uiKeyDown(int vk) {
    if (vk <= 0 || vk >= 256 || !gameInFront()) return 0;
    const KeyFn read = g_key;
    return ((read ? read(vk) : GetAsyncKeyState(vk)) & 0x8000) ? 1 : 0;
}

UIKIT_API BOOL uiGetPadState(UiPadState* out) {
    if (!out) return FALSE;
    static_assert(sizeof(UiPadState) == sizeof(XINPUT_GAMEPAD), "UiPadState has XINPUT_GAMEPAD's layout");
    std::lock_guard<std::mutex> lock(g_padLock);
    pollPadsLocked();
    memcpy(out, &g_merged, sizeof g_merged);
    return g_anyPad ? TRUE : FALSE;
}

UIKIT_API int uiGetPadKind() {
    std::lock_guard<std::mutex> lock(g_padLock);
    pollPadsLocked();
    if (!g_anyPad) return 0;
    if (g_giOn && g_padKind == 2) return 2;
    if ((g_giOn || g_sdlAny) && sonyPadPlugged()) return 2;  // the layer's pad, and a Sony pad is plugged in
    return 1;
}
