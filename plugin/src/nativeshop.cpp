// Wardrobe Studio: opens the game's own shop page for our store anywhere in the world. All rights reserved.
// The script-VM pieces (game TLS slot, current script thread, programs, type records, heap scan, script calls) follow
// ViceHook's src/flow.cpp, spawn.cpp and core.cpp (MIT License, Copyright (c) 2026 Ethan Aldrich; see
// uikit/LICENSE-VICEHOOK.txt). Hooks: MinHook v1.3.3 (BSD 2-Clause, third_party/minhook).
// The two carrier hooks run only while the page is open.
#include "nativeshop.h"
#include "autoadd.h"
#include "pagemarks.h"
#include "cashsum.h"
#include "camkit.h"
#include "config.h"
#include "floorhere.h"
#include "handframe.h"
#include "keptanswer.h"
#include "mousezoom.h"
#include "pagecall.h"
#include "pagecount.h"
#include "room.h"
#include "scriptframes.h"
#include "turnkeys.h"
#include "scriptcode.h"
#include "stackbase.h"
#include "stallwatch.h"
#include "threadfollow.h"
#include "scenefile.h"
#include "viewagain.h"
#include "zoomwatch.h"
#include "takeoff.h"
#include "savedoutfits.h"
#include "takeoffall.h"
#include "wearstyle.h"
#include "wheelstyle.h"
#include "wornwatch.h"
#include "ui.h"

#include <intrin.h>

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <cstring>
#include <mutex>
#include <unordered_map>

#include <nlohmann/json.hpp>

#include "third_party/minhook/include/MinHook.h"
#include "overhook.h"
#include <psapi.h>

namespace nativeshop {
namespace {

constexpr uint32_t kImageSize = 0x0B06D000u;
constexpr uint64_t kPlayerPedId = 0x6471F11FF69D8A77ull;
constexpr uint64_t kDoesEntityExist = 0xD1F0E9882BD42914ull;
constexpr uint64_t kGetFrameCount = 0x030EFF3E882056A7ull;
constexpr size_t kScriptCallRva = 0x3DE1F10, kOldSpaceRva = 0xABCE1E8, kYoungSpaceRva = 0xABCE178;
constexpr uint64_t kHeaderMask = 0x00FFFFFFFFFFFFFFull;
constexpr uint8_t kThreadDone = 2;
constexpr DWORD kNoResult = 1, kVmSuspect = 2;
constexpr uint32_t kShared = 0x08D17348u, kScriptbase = 0xE435BF6Cu, kStoryProg = 0x17CA1D94u, kStoryModes = 0x0E8E47D1u,
                   kHostRoot = 0x5B5EEFFEu;

constexpr uint32_t kFnFactory = 0x78AAA7, kFnListAdd = 0x022111, kFnPreload = 0x65F0D0, kFnLoaded = 0x16C142,
                   kFnOpen = 0x16C08E, kFnTick = 0x05B0F7, kFnRelease = 0x16C11B;

constexpr uint32_t kFnBackMode = 0x68D984;

constexpr uint32_t kFnShowExit = 0x29A99B, kFnPageClose = 0x6D3673;
constexpr uint64_t kHoldCloseMs = 400;

constexpr uint32_t kStoreMale = 0x70937E59u, kStoreFemale = 0xBF7FF544u, kNode = 0x8B4AFEEFu, kHeader = 0x69294698u,
                   kTypeMale = 0xC5EC48EBu, kTypeFemale = 0x424C6125u, kArea = 0x3CC94B50u, kSceneFlags = 1;

constexpr uint64_t kActivateGoalContext = 0xA2BD4F18E965537Bull;
constexpr uint64_t kDeactivateGoalContext = 0xEB6E2CA502645108ull;
constexpr uint32_t kGoalItemShop = 0x8F48BEEDu;
constexpr int kPollFrames = 300, kIdleFrames = 30, kMakeTries = 3;
constexpr uint64_t kStartTimeoutMs = 15000;

struct TypeId { uint32_t index; uint64_t hash; const char* name; };

const TypeId kTW{0x1BFF, 0x3EDA3A7ABD0045D0ull, "shared wardrobe controller 0x1BFF"};
const TypeId kTC{0x1C4B, 0x3F8F10A2FE2014E0ull, "shared item shop controller 0x1C4B"};
const TypeId kTB{0x2B93, 0x621F871517D46182ull, "shared barber controller 0x2B93"};
const TypeId kTList{0x187, 0x2BCF501C40424374ull, "scriptbase List<object> 0x187"};
const TypeId kTRun{0x47, 0x072624EBA9FDCFA2ull, "scriptbase started-host object list holder 0x47"};

enum State : int { kIdle, kArmed, kFind, kPreload, kPoll, kOpen, kTick, kFinished };
enum Result : int { kResOk, kResFailBeforePage, kResCancelled };
std::atomic<int> g_state{kIdle};
std::atomic<int> g_result{kResOk};
std::atomic<bool> g_inStep{false}, g_cancel{false}, g_fallback{false}, g_vmSuspect{false};
std::atomic<bool> g_upFlag{false}, g_closingFlag{false};
std::atomic<int32_t> g_frame{-1};
void* g_fiber[2] = {};
uint64_t g_openAt = 0;
stallwatch::Watch g_stall;
std::atomic<uint64_t> g_otherTh{0};
std::atomic<uint32_t> g_otherN{0};
stallwatch::Watch g_quiet;
bool g_quietTold = false;
stallwatch::Watch g_odd;
bool g_oddTold = false;
std::atomic<uint32_t> g_oddFor{0};
std::atomic<uint32_t> g_callN{0}, g_keepN{0}, g_lentN{0};
std::atomic<uint32_t> g_fiberN{0}, g_unknownN{0};
std::atomic<uint64_t> g_baseGame{0}, g_baseHere{0};
std::mutex g_posLock;
float g_pos[3] = {}, g_head = 0.f;
floorrule::Floor g_floor{};
bool g_posOk = false, g_male = true;
constexpr nativeshop::Goods kWardrobe{kStoreMale, kStoreFemale, kNode, kHeader, kTypeMale, kTypeFemale};
nativeshop::Goods g_goods = kWardrobe;
bool g_spot = false;
Place g_place{};
int g_goalId = 0;
void goalOn() {
    if (g_goalId) return;
    g_goalId = vh::invoke<int>(kActivateGoalContext, kGoalItemShop);
    ws::detail("native shop: goal context %08X (item shop: holds phone calls) activated, id %d", kGoalItemShop, g_goalId);
}
void goalOff() {
    if (!g_goalId) return;
    vh::invoke<void>(kDeactivateGoalContext, g_goalId);
    ws::detail("native shop: goal context id %d deactivated (the phone resumes after its own 30 s pause)", g_goalId);
    g_goalId = 0;
}

uint64_t g_base = 0;
bool inImage(uint64_t q) { return q >= g_base && q < g_base + kImageSize; }

bool readable(uint64_t from, size_t size) {
    constexpr uint64_t kLowest = 0x10000, kHighest = 0x7FFFFFFFFFFFull;
    constexpr DWORD kMayRead = PAGE_READONLY | PAGE_READWRITE | PAGE_WRITECOPY | PAGE_EXECUTE_READ |
                               PAGE_EXECUTE_READWRITE | PAGE_EXECUTE_WRITECOPY;
    if (from < kLowest || from > kHighest || size > kHighest - from) return false;
    const uint64_t end = from + size;
    while (from < end) {
        MEMORY_BASIC_INFORMATION region;
        if (VirtualQuery(reinterpret_cast<const void*>(from), &region, sizeof region) == 0) return false;
        const bool ok = region.State == MEM_COMMIT && (region.Protect & kMayRead) && !(region.Protect & PAGE_GUARD);
        if (!ok) return false;
        from = reinterpret_cast<uint64_t>(region.BaseAddress) + region.RegionSize;
    }
    return true;
}
bool readBytes(uint64_t p, void* out, size_t n) {
    __try { memcpy(out, reinterpret_cast<const void*>(p), n); return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
bool readPtr(uint64_t p, void* out, size_t n) { return readable(p, n) && readBytes(p, out, n); }
bool fastRead(uint64_t p, void* out, size_t n) { return p >= 0x10000 && p <= 0x7FFFFFFFFFFFull && readBytes(p, out, n); }
uint64_t q64(uint64_t p) { uint64_t v = 0; readPtr(p, &v, 8); return v; }
uint32_t q32(uint64_t p) { uint32_t v = 0; readPtr(p, &v, 4); return v; }
uint8_t q8(uint64_t p) { uint8_t v = 0; readPtr(p, &v, 1); return v; }
uint64_t f64(uint64_t p) { uint64_t v = 0; fastRead(p, &v, 8); return v; }
uint32_t f32(uint64_t p) { uint32_t v = 0; fastRead(p, &v, 4); return v; }
uint8_t f8(uint64_t p) { uint8_t v = 0; fastRead(p, &v, 1); return v; }
bool isObj(uint64_t obj, uint64_t rec) { return obj && rec && (q64(obj) & kHeaderMask) == rec; }
unsigned long long ull(uint64_t v) { return static_cast<unsigned long long>(v); }
double msNow() {
    static LARGE_INTEGER f{};
    if (!f.QuadPart) QueryPerformanceFrequency(&f);
    LARGE_INTEGER t;
    QueryPerformanceCounter(&t);
    return double(t.QuadPart) * 1000.0 / double(f.QuadPart);
}

int g_slot = -1;
uint64_t g_slotTriedAt = 0;
uint8_t* blockAt(int slot, bool checked) {
    uint64_t b = 0;
    const uint64_t a = __readgsqword(0x58) + uint64_t(slot) * 8;
    return (checked ? readPtr(a, &b, 8) : fastRead(a, &b, 8)) ? reinterpret_cast<uint8_t*>(b) : nullptr;
}

uint64_t askProgram(uint64_t method, uint64_t thread) {
    using Method = uint64_t (*)(uint64_t self);
    __try { return reinterpret_cast<Method>(method)(thread); } __except (EXCEPTION_EXECUTE_HANDLER) { return 0; }
}

bool isGameSlot(int slot) {
    const uint64_t block = reinterpret_cast<uint64_t>(blockAt(slot, true));
    const uint64_t thread = block ? q64(block + 0x1478) : 0;
    const uint64_t methods = thread ? q64(thread) : 0;
    if (!inImage(methods)) return false;
    const uint64_t method = q64(methods + 4 * sizeof(uint64_t));
    if (!inImage(method)) return false;
    const uint64_t program = askProgram(method, thread);
    return program && q32(program + 0x144) != 0 && readable(q64(program + 0x148), 24);
}
uint64_t curThread() {
    if (g_slot < 0 && GetTickCount64() - g_slotTriedAt > 500) {
        g_slotTriedAt = GetTickCount64();
        for (int k = 0; k < 128 && g_slot < 0; ++k)
            if (isGameSlot(k)) g_slot = k;
        static bool told = false;
        if (g_slot >= 0) ws::detail("native shop: the game's TLS slot is %d", g_slot);
        else if (!told) ws::log("native shop: no game TLS slot found from this thread (tried again every 0.5 s)");
        told = true;
    }
    if (g_slot < 0) return 0;
    uint8_t* blk = blockAt(g_slot, false);
    uint64_t th = 0;
    if (!blk || !fastRead(reinterpret_cast<uint64_t>(blk) + 0x1478, &th, 8)) return 0;
    return th;
}

uint64_t importOf(uint64_t prog, uint32_t name) {
    const uint64_t tab = q64(prog + 0x148);
    const uint32_t n = q32(prog + 0x144);
    for (uint32_t i = 0; tab && i < n && i < 512; i++)
        if (q32(tab + i * 24ull + 8) == name) {
            const uint64_t p = q64(tab + i * 24ull);
            return q32(p + 0x10) == name ? p : 0;
        }
    return 0;
}

uint64_t typeRecord(uint64_t prog, const TypeId& t) {
    const uint64_t types = q64(prog + 0x30);
    if (!types) return 0;
    const uint64_t rec = types + 0x88ull * t.index;
    if (q64(rec + 0x10) == t.hash) return rec;
    ws::log("native shop: type record %s has hash %016llX at its index: searching the table", t.name, ull(q64(rec + 0x10)));
    for (uint32_t i = 0; i < 65536; ++i) {
        uint64_t h = 0;
        if (!readPtr(types + 0x88ull * i + 0x10, &h, 8)) break;
        if (h == t.hash) {
            ws::log("native shop: type %s found at index 0x%X instead", t.name, i);
            return types + 0x88ull * i;
        }
    }
    ws::log("native shop: type hash %016llX (%s) not found: REFUSED", ull(t.hash), t.name);
    return 0;
}

std::string tname(uint64_t obj) {
    if (!obj) return "null";
    const uint64_t rec = q64(obj) & kHeaderMask, prog = q64(rec + 0x50);
    const uint32_t idx = q32(rec + 0x1C);
    if (!rec || !prog || q64(prog + 0x30) + 0x88ull * idx != rec) return "(no script type)";
    return ws::fmt("type 0x%X of %08X", idx, q32(prog + 0x10));
}
bool hasType(uint64_t obj) { return obj && tname(obj)[0] == 't'; }

uint64_t gcCount() {
    if (g_slot < 0) return ~0ull;
    uint8_t* blk = blockAt(g_slot, false);
    const uint64_t heap = blk ? f64(reinterpret_cast<uint64_t>(blk) + 0x1470) : 0;
    uint64_t v = ~0ull;
    if (!heap || !fastRead(heap + 0x3978, &v, 8)) return ~0ull;
    return v;
}

template <typename F>
void scanHeaps(F&& fn) {
    perf::Scope perfScope(perf::kScanHeaps);
    std::vector<uint64_t> buf;
    uint64_t budget = 1ull << 30;
    for (size_t g : {kOldSpaceRva, kYoungSpaceRva}) {
        const uint64_t p = q64(g_base + g);
        MEMORY_BASIC_INFORMATION mi;
        if (!p || !VirtualQuery(reinterpret_cast<void*>(p), &mi, sizeof(mi))) continue;
        void* alloc = mi.AllocationBase;
        for (uint64_t q = reinterpret_cast<uint64_t>(alloc);
             budget && VirtualQuery(reinterpret_cast<void*>(q), &mi, sizeof(mi)) && mi.AllocationBase == alloc; q += mi.RegionSize) {
            if (mi.State != MEM_COMMIT || !(mi.Protect & (PAGE_READWRITE | PAGE_EXECUTE_READWRITE))) continue;
            const uint64_t n = std::min<uint64_t>(mi.RegionSize, budget);
            budget -= n;
            buf.resize(size_t(n / 8));
            if (!readPtr(q, buf.data(), size_t(n))) continue;
            for (size_t k = 0; k < buf.size(); k++) fn(q + k * 8, buf[k] & kHeaderMask);
        }
    }
}

struct FnRef { uint32_t offset, pad; uint64_t program; };
using ScriptCallFn = void (*)(void*, FnRef*, uint32_t, const uint64_t*, uint64_t*, uint32_t);
DWORD scriptCall(uint64_t thread, FnRef* fn, uint32_t argc, const uint64_t* args, uint64_t* ret, uint32_t retc, uint8_t* before,
                 uint8_t* after) {
    if (g_vmSuspect) return kVmSuspect;
    volatile bool saved = false;
    volatile uint8_t was = 0;
    __try {
        auto state = reinterpret_cast<uint8_t*>(thread + 0x10);
        was = *state;
        saved = true;
        *before = was;
        *state = 1;
        reinterpret_cast<ScriptCallFn>(g_base + kScriptCallRva)(reinterpret_cast<void*>(thread), fn, argc, args, ret, retc);
        const uint8_t done = *state;
        *after = done;
        *state = was;
        if (done == kThreadDone) return 0;
        g_vmSuspect = true;
        return kNoResult;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        const DWORD x = GetExceptionCode();
        if (saved) {
            __try { *reinterpret_cast<volatile uint8_t*>(thread + 0x10) = was; } __except (EXCEPTION_EXECUTE_HANDLER) {}
            g_vmSuspect = true;
        }
        return x;
    }
}

void scanNatives(std::unordered_map<uint64_t, uint8_t*>& want) {
    perf::Scope perfScope(perf::kScanNatives);
    auto* b = reinterpret_cast<uint8_t*>(g_base);
    auto nt = reinterpret_cast<IMAGE_NT_HEADERS64*>(b + reinterpret_cast<IMAGE_DOS_HEADER*>(b)->e_lfanew);
    auto& pd = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_EXCEPTION];
    auto funcs = reinterpret_cast<RUNTIME_FUNCTION*>(b + pd.VirtualAddress);
    const size_t count = pd.Size / sizeof(RUNTIME_FUNCTION);
    auto sec = IMAGE_FIRST_SECTION(nt);
    uint32_t t0 = 0, t1 = 0;
    for (int i = 0; i < nt->FileHeader.NumberOfSections; i++)
        if (memcmp(sec[i].Name, ".text", 6) == 0) t0 = sec[i].VirtualAddress, t1 = t0 + sec[i].Misc.VirtualSize;
    std::unordered_map<uint64_t, int> seen;
    for (size_t i = 0; i < count; i++) {
        const uint32_t begin = funcs[i].BeginAddress, end = funcs[i].EndAddress;
        if (begin < t0 || end > t1 || end - begin < 0x10) continue;
        uint8_t* f = b + begin;
        const uint32_t len = std::min<uint32_t>(end - begin, 0x50);
        for (uint32_t o = 0; o + 4 <= len; o++) {
            if (f[o] != 0x83 || f[o + 1] != 0x79 || f[o + 2] != 0x10 || f[o + 3] != 0x00) continue;
            uint8_t* tgt = nullptr;
            for (uint32_t k = o + 4; k < o + 16 && k + 6 <= end - begin; k++) {
                if (f[k] == 0x78) { tgt = f + k + 2 + static_cast<int8_t>(f[k + 1]); break; }
                if (f[k] == 0x0F && f[k + 1] == 0x88) { tgt = f + k + 6 + *reinterpret_cast<int32_t*>(f + k + 2); break; }
            }
            if (!tgt || tgt < b + t0 || tgt + 24 > b + t1) break;
            for (int k = 0; k < 14; k++) {
                if ((tgt[k] == 0x48 || tgt[k] == 0x49) && tgt[k + 1] >= 0xB8 && tgt[k + 1] <= 0xBF) {
                    const uint64_t id = *reinterpret_cast<uint64_t*>(tgt + k + 2);
                    auto it = want.find(id);
                    if (it != want.end()) it->second = ++seen[id] == 1 ? f : nullptr;
                    break;
                }
            }
            break;
        }
    }
}

using Carrier = overhook::Slot;
Carrier g_car[2] = {{kPlayerPedId, "PLAYER_PED_ID"}, {kDoesEntityExist, "DOES_ENTITY_EXIST"}};
Carrier g_cash = {0x516AB3462C14431D, "INVENTORY_TRY_GET_ITEMS_BY_PATHSET_DEEP"};
Carrier g_amount = {0x816B3FF0E9A2B799, "the amount of one item"};
constexpr uint64_t kFileLoaded = 0x2B9FD3899FC53CA0ull, kFileLoad = 0xA0EA9D0D2682726Full;
uint8_t *g_fileLoaded = nullptr, *g_fileLoad = nullptr;
bool g_scanned = false, g_mhInit = false;
void sayHook(const char* line) { ws::log("native shop: %s", line); }

constexpr size_t kCode = 0x40, kCodeLen = 0x34, kData = 0x20, kAlive = 0x80, kFuncTable = 0x100, kUnwind = 0x200;
constexpr size_t kCashCode = 0x100, kAmountCode = 0x280, kCashData = 0x300;
uint8_t* g_code = nullptr;
uint8_t* g_data = nullptr;
HMODULE carrierBody(void*);
cashsum::Shared* cash() { return g_data ? reinterpret_cast<cashsum::Shared*>(g_data + kCashData) : nullptr; }

void emitThunk(uint8_t* t, uint8_t* d) {
    uint8_t* p = t;
    auto rel = [&](const void* target, int after) {
        const int32_t v = int32_t(static_cast<const uint8_t*>(target) - (p + 4 + after));
        memcpy(p, &v, 4);
        p += 4;
    };
    *p++ = 0x53;
    *p++ = 0x48; *p++ = 0x83; *p++ = 0xEC; *p++ = 0x20;
    *p++ = 0x48; *p++ = 0x89; *p++ = 0xCB;
    *p++ = 0xFF; *p++ = 0x15; rel(d + 0x00, 0);
    *p++ = 0x80; *p++ = 0x3D; rel(g_data + kAlive, 1); *p++ = 0;
    *p++ = 0x74; *p++ = 0x17;
    *p++ = 0x48; *p++ = 0x89; *p++ = 0xD9;
    *p++ = 0xFF; *p++ = 0x15; rel(d + 0x08, 0);
    *p++ = 0x48; *p++ = 0x85; *p++ = 0xC0;
    *p++ = 0x74; *p++ = 0x09;
    *p++ = 0x48; *p++ = 0x89; *p++ = 0xC1;
    *p++ = 0xFF; *p++ = 0x15; rel(d + 0x10, 0);
    *p++ = 0x48; *p++ = 0x83; *p++ = 0xC4; *p++ = 0x20;
    *p++ = 0x5B;
    *p++ = 0xC3;
}

bool buildThunks() {
    g_code = static_cast<uint8_t*>(VirtualAlloc(nullptr, 0x2000, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE));
    if (!g_code) return false;
    g_data = g_code + 0x1000;
    const auto freeLib = reinterpret_cast<uint64_t>(GetProcAddress(GetModuleHandleW(L"kernel32.dll"), "FreeLibrary"));
    if (!freeLib) return false;
    const auto body = reinterpret_cast<uint64_t>(perf::hooked<perf::kHookCarrier, &carrierBody>);
    memset(g_code, 0xCC, 0x1000);

    static const uint8_t unwind[] = {0x01, 0x05, 0x02, 0x00, 0x05, 0x32, 0x01, 0x30};
    memcpy(g_data + kUnwind, unwind, sizeof unwind);
    auto* rf = reinterpret_cast<RUNTIME_FUNCTION*>(g_data + kFuncTable);
    for (size_t i = 0; i < 2; ++i) {
        uint8_t* d = g_data + kData * i;
        memcpy(d + 0x08, &body, 8);
        memcpy(d + 0x10, &freeLib, 8);
        emitThunk(g_code + kCode * i, d);
        rf[i].BeginAddress = DWORD(kCode * i);
        rf[i].EndAddress = DWORD(kCode * i + kCodeLen);
        rf[i].UnwindData = DWORD(0x1000 + kUnwind);
    }
    cash()->before = perf::hooked<perf::kHookCashBefore, &cashsum::before>;
    cash()->after = perf::hooked<perf::kHookCashAfter, &cashsum::after>;
    const size_t cashLen = cashsum::emitList(g_code + kCashCode, cash());
    cashsum::emitAmount(g_code + kAmountCode, cash());
    rf[2].BeginAddress = DWORD(kCashCode);
    rf[2].EndAddress = DWORD(kCashCode + cashLen);
    rf[2].UnwindData = DWORD(0x1000 + kUnwind);
    g_data[kAlive] = 1;
    DWORD old = 0;
    if (!VirtualProtect(g_code, 0x1000, PAGE_EXECUTE_READ, &old)) return false;
    if (!RtlAddFunctionTable(rf, 3, reinterpret_cast<DWORD64>(g_code)))
        ws::log("native shop: unwind data for the thunks not registered (stack walks through them may stop there)");
    return true;
}

bool scanOnce() {
    const double t0 = msNow();
    std::unordered_map<uint64_t, uint8_t*> want{{kPlayerPedId, nullptr}, {kDoesEntityExist, nullptr}, {g_cash.id, nullptr},
                                                {g_amount.id, nullptr}, {kFileLoaded, nullptr}, {kFileLoad, nullptr}};
    scanNatives(want);
    g_fileLoaded = want[kFileLoaded], g_fileLoad = want[kFileLoad];
    if (!g_fileLoaded || !g_fileLoad) ws::log("wardrobe view: the natives for the camera file were not found: it is not kept loaded");
    g_cash.fn = want[g_cash.id];
    g_amount.fn = want[g_amount.id];
    for (Carrier& c : g_car) c.fn = want[c.id];
    ws::detail("native shop: native scan %.0f ms: PLAYER_PED_ID %s game+0x%llX, DOES_ENTITY_EXIST %s game+0x%llX "
            "(expected: 0x4504480 / 0x3C07510)", msNow() - t0, g_car[0].fn ? "at" : "NOT FOUND",
            ull(g_car[0].fn ? uint64_t(g_car[0].fn) - g_base : 0), g_car[1].fn ? "at" : "NOT FOUND",
            ull(g_car[1].fn ? uint64_t(g_car[1].fn) - g_base : 0));
    const MH_STATUS st = MH_Initialize();
    if (st != MH_OK && st != MH_ERROR_ALREADY_INITIALIZED) {
        ws::log("native shop: MinHook did not start (%s)", MH_StatusToString(st));
        return false;
    }
    g_mhInit = true;
    if (!buildThunks()) { ws::log("native shop: no memory for the carrier thunks"); return false; }
    g_scanned = true;
    return true;
}

bool makeCarriers() {
    bool any = false;
    for (int top = 0; top < 2 && !any; ++top)
        for (int i = 0; i < 2; ++i)
            any |= overhook::works(g_car[i]) || overhook::make(g_car[i], g_code + kCode * i, g_data + kData * i, top != 0, sayHook);

    if (!g_cash.fn) ws::log("native shop: cash list guard off: its native was not found");
    else if (!overhook::works(g_cash)) overhook::make(g_cash, g_code + kCashCode, &cash()->listOn, true, sayHook);
    if (g_amount.fn && !overhook::works(g_amount)) overhook::make(g_amount, g_code + kAmountCode, &cash()->amountOn, true, sayHook);
    return any;
}

bool createHooks() {
    if (!g_scanned && !scanOnce()) return false;
    return makeCarriers();
}

void sayChanged(const cashsum::Code& c, const uint8_t* at) {
    cashsum::describe(c, at, g_base, [](const char* line) { ws::log("native shop: %s", line); });
}

cashsum::MakeArray arrayMaker(const char*& why, uint32_t& slot) {
    why = getGameVersion() != ws::kGameBuild ? "another game build"
          : uint64_t(g_cash.fn) != g_base + cashsum::kListNative || uint64_t(g_amount.fn) != g_base + cashsum::kAmountNative ? "a native in another place"
          : nullptr;
    if (!why) {
        static bool told = false;
        why = cashsum::differs(g_base, told ? nullptr : &sayChanged, &slot);
        told = true;
    }
    return why ? nullptr : reinterpret_cast<cashsum::MakeArray>(g_base + cashsum::kMakeArray);
}

void cashPageUp() {
    cashsum::Shared* s = cash();
    cashsum::g.s = s;
    cashsum::g.now = &msNow;
    cashsum::g.base = g_base;
    cashsum::g.first = [](uint32_t items, double ms) {
        ws::log("native shop: this save holds its money as %u cash items; adding them up takes %.2f ms", items, ms);
    };
    const char* why = nullptr;
    uint32_t slot = 0;
    if (cfg::manyCash) cashsum::g.make = arrayMaker(why, slot);
    else cashsum::g.make = nullptr, why = "switched off in WardrobeStudio.ini";
    cashsum::reset();
    s->old = s->due = 0;
    s->skipped = 0;
    s->one = overhook::works(g_cash) && overhook::works(g_amount) && cashsum::g.make;
    s->up = 1;
    if (!overhook::works(g_cash)) ws::log("native shop: cash list guard OFF");
    else if (!s->one)
        ws::log("native shop: cash list guard on, the old way (%s)", why ? why : "no hook on the amount");
    else {
        static bool said = false;
        if (!said) ws::log("native shop: cash list guard on, the new way (one entry with the whole sum; %s, slot %u)",
                           slot ? "the loader moved the game's thread block" : "the game's code as in the exe", slot);
        said = true;
    }
}
void cashPageDown() {
    cashsum::Shared* s = cash();
    if (!s || !s->up) return;
    s->up = s->one = s->due = 0;
    const cashsum::State& g = cashsum::g;
    if (g.longest)
        ws::log("native shop: this save holds its money as %u cash items: %u lists answered with one entry, read %u times, added up %u times "
                "(at most %.2f ms), asked from another thread %u times%s", g.longest, g.given, g.read, g.added, g.worst, g.otherThread,
                g.failed ? "; then the old guard took over" : "");
    if (s->old)
        ws::log("native shop: this save holds its money as more than %u cash items: %u cash list requests answered empty while the page was up",
                cashsum::kNormal, s->skipped);
}

int armHooks(bool on, bool withCash = true) {
    bool queued[2] = {}, cashQueued[2] = {};
    if (!on) cashPageDown();
    for (int i = 0; i < 2; ++i) queued[i] = overhook::queue(g_car[i], on, sayHook);
    Carrier* const cashHooks[2] = {&g_cash, &g_amount};
    for (int i = 0; i < 2; ++i)
        if (withCash || !on) cashQueued[i] = overhook::queue(*cashHooks[i], on, sayHook);
    const MH_STATUS st = MH_ApplyQueued();
    for (int i = 0; i < 2; ++i)
        if (cashQueued[i] && st == MH_OK) overhook::queued(*cashHooks[i], on);
    if (on && withCash) cashPageUp();
    if (st != MH_OK) ws::log("native shop: hooks %s: %s", on ? "on" : "off", MH_StatusToString(st));
    int n = 0;
    for (int i = 0; i < 2; ++i) {
        if (queued[i] && st == MH_OK) overhook::queued(g_car[i], on);
        n += overhook::works(g_car[i]) ? 1 : 0;
    }
    ws::detail("native shop: carriers %s (PLAYER_PED_ID %s, DOES_ENTITY_EXIST %s)", on ? "armed" : "disarmed",
            g_car[0].enabled ? "hooked" : "-", g_car[1].enabled ? "hooked" : "-");
    return n;
}

uint64_t g_root = 0;
uint64_t g_th = 0, g_sh = 0, g_sb = 0;
uint64_t g_rW = 0, g_rC = 0, g_rB = 0, g_rList = 0, g_rRun = 0;
uint64_t g_R = 0, g_W = 0;
int32_t g_idx = -1;
bool g_madeMale = true;
int32_t g_stepFrame = -2;
double g_stepAt = 0;
int g_polls = 0, g_makeTries = 0;
uint32_t g_ticks = 0, g_idleRun = 0;
bool g_owed = false;
bool g_pageSeen = false, g_haveSeen = false, g_preloaded = false;
int g_depthSeen = -1;
bool g_depthOk = true;
std::atomic<uint64_t> g_backDownAt{0};
int g_holdSeen = -2;
uint64_t g_lastC = 0;

const char* const kKeepVar = "WARDROBESTUDIO_NATIVESHOP_CTL";
bool g_adopted = false;
void keep(int32_t idx, bool male) {
    g_idx = idx;
    g_madeMale = male;
    g_adopted = false;
    if (idx < 0) SetEnvironmentVariableA(kKeepVar, nullptr);
    else SetEnvironmentVariableA(kKeepVar, ws::fmt("%d %d", idx, male ? 1 : 0).c_str());
}
void adopt() {
    char b[40] = {};
    const DWORD n = GetEnvironmentVariableA(kKeepVar, b, sizeof b);
    int idx = -1, male = 1;
    if (!n || n >= sizeof b || sscanf_s(b, "%d %d", &idx, &male) != 2 || idx < 0) return;
    g_idx = idx;
    g_madeMale = male != 0;
    g_adopted = true;
    ws::log("native shop: a controller from before the plugin reload is noted at list index %d (%s): checking it", idx,
            male ? "Jason" : "Lucia");
}

void styleEnd(const char* why);
void finish(int result, const char* fmt, ...) {
    styleEnd("page closed");
    char m[300];
    va_list a;
    va_start(a, fmt);
    vsnprintf(m, sizeof m, fmt, a);
    va_end(a);
    g_result = result;
    g_state = kFinished;
    ws::log("native shop: END (%s): %s", result == kResOk ? "page was up" : result == kResCancelled ? "cancelled" : "no page", m);
}

struct List { uint64_t list = 0, arr = 0; int32_t count = 0; uint32_t esz = 0; };

const char* readList(uint64_t holder, List& L) {
    if (!isObj(holder, g_rRun)) return "the list holder's header is not type 0x47";
    L.list = q64(holder + 8);
    if (!isObj(L.list, g_rList)) return "holder +0x08 is not a List (type 0x187)";
    L.arr = q64(L.list + 8);
    L.count = static_cast<int32_t>(q32(L.list + 0x10));
    L.esz = q32(L.arr + 0x10);
    if (!L.arr || L.count < 0 || L.count > 65536 || L.esz < 8 || L.esz > 64 || (L.esz & 7)) return "list array / count / element size implausible";
    return nullptr;
}
uint64_t slotOf(const List& L, int32_t i) { return q64(L.arr + 0x28 + uint64_t(L.esz) * uint32_t(i)); }

uint64_t ctl(const char** why) {
    List L;
    if (g_idx < 0) { *why = "no controller made yet"; return 0; }
    if (const char* e = readList(g_R, L)) { *why = e; return 0; }
    if (g_idx >= L.count) { *why = "the list is shorter than our index"; return 0; }
    const uint64_t c = slotOf(L, g_idx);
    if (!isObj(c, g_rC)) { *why = "the list slot no longer holds a type 0x1C4B object"; return 0; }
    return c;
}

DWORD scriptCallTimed(const char* what, uint64_t th, FnRef* fn, uint32_t argc, const uint64_t* args, uint64_t* ret, uint32_t retc, uint8_t* before, uint8_t* after) {
    const auto is = [&](const char* s) { return strstr(what, s) != nullptr; };
    perf::Scope perfScope(is("tick func") ? perf::kPageTick : is("preload func") ? perf::kPagePreload : is("open func") || is("OPEN func") ? perf::kPageOpen : perf::kPageCall);
    return scriptCall(th, fn, argc, args, ret, retc, before, after);
}
bool call(uint64_t th, uint64_t prog, uint32_t off, const char* what, const uint64_t* args, uint32_t argc, uint64_t* ret,
          uint32_t retc, bool quiet = false) {
    FnRef fn{off, 0, prog};
    uint64_t r[4] = {};
    uint8_t before = 0xFF, after = 0xFF;
    if (!quiet && cfg::details) {
        std::string s;
        for (uint32_t k = 0; k < argc; ++k) s += ws::fmt(" %llX", ull(args[k]));
        ws::detail("native shop: call %s = %08X+0x%X, %u cell(s) in, %u out:%s", what, q32(prog + 0x10), off, argc, retc, s.c_str());
    }
    const double t0 = msNow();
    const DWORD x = scriptCallTimed(what, th, &fn, argc, args, r, retc, &before, &after);
    memcpy(ret, r, sizeof r);
    if (!quiet || x)
        (x ? ws::log : ws::detail)("native shop: call %s: %s, ret %llX, thread state %u before / %u after (restored), %.2f ms", what,
                x == 0 ? "returned" : x == kNoResult ? "DID NOT RETURN (VM suspect: every later call refused)"
                        : x == kVmSuspect ? "refused (VM suspect)" : "FAULTED (VM suspect: every later call refused)",
                ull(r[0]), before, after, msNow() - t0);
    if (x && x != kNoResult && x != kVmSuspect) ws::log("native shop:   exception code %08lX", x);
    return x == 0;
}

struct Snap { int32_t ret; uint32_t f20; int32_t f40; int32_t fsm; uint8_t set; };
Snap snap(uint64_t c, int32_t ret) {
    Snap s{};
    s.ret = ret;
    s.f20 = f32(c + 0x20);
    s.f40 = static_cast<int32_t>(f32(c + 0x40));
    const uint64_t fsm = f64(c + 0x18);
    s.fsm = fsm ? f8(fsm + 0x28) : -1;
    const uint32_t offs[6] = {0x68, 0x70, 0x78, 0x140, 0x148, 0x118};
    for (int k = 0; k < 6; ++k)
        if (f64(c + offs[k])) s.set |= uint8_t(1u << k);
    return s;
}
bool differs(const Snap& a, const Snap& b) { return a.ret != b.ret || a.f20 != b.f20 || a.f40 != b.f40 || a.fsm != b.fsm || a.set != b.set; }
void logSnap(const char* tag, uint32_t n, const Snap& s) {
    ws::detail("native shop: %s %u: ret %d | +0x20 %X | +0x40 %d | FSM state %d | UI app %s | tree %s | menu %s | purchase %s | "
            "scene %s | request %s", tag, n, s.ret, s.f20, s.f40, s.fsm, (s.set & 1) ? "SET" : "-", (s.set & 2) ? "SET" : "-",
            (s.set & 4) ? "SET" : "-", (s.set & 8) ? "SET" : "-", (s.set & 16) ? "SET" : "-", (s.set & 32) ? "set" : "0");
}
Snap g_seen{};

const char* threadOk(uint64_t th) {
    const uint64_t root = q64(th + 0x20);
    if (q32(root + 0x10) != kHostRoot) return "not the story000 host thread";
    const uint64_t sh = importOf(root, kShared);
    if (!sh) return "the thread's root program does not import shared 08D17348";
    uint64_t sb = importOf(root, kScriptbase);
    if (!sb) sb = importOf(sh, kScriptbase);
    if (!sb) return "scriptbase E435BF6C not found in the root's or shared's imports";
    if (!importOf(root, kStoryProg) || !importOf(root, kStoryModes)) return "the root program does not import 17CA1D94 and 0E8E47D1";
    if ((g_sh && g_sh != sh) || (g_sb && g_sb != sb)) {
        ws::detail("native shop: programs changed (shared %llX -> %llX, scriptbase %llX -> %llX): records looked up again, a new "
                "controller will be made", ull(g_sh), ull(sh), ull(g_sb), ull(sb));
        g_rW = 0;
        g_idx = -1;
        SetEnvironmentVariableA("WARDROBESTUDIO_NATIVESHOP_CTL", nullptr);
    }
    g_sh = sh;
    g_sb = sb;
    return nullptr;
}

const char* find(uint64_t th) {
    if (const char* e = threadOk(th)) return e;
    g_th = th;
    g_root = q64(th + 0x20);
    if (!g_rW) {
        g_rW = typeRecord(g_sh, kTW); g_rC = typeRecord(g_sh, kTC); g_rB = typeRecord(g_sh, kTB);
        g_rList = typeRecord(g_sb, kTList); g_rRun = typeRecord(g_sb, kTRun);
        if (!g_rW || !g_rC || !g_rB || !g_rList || !g_rRun) { g_rW = 0; return "a type record did not check out (see above)"; }
        ws::detail("native shop: type records confirmed by hash (W %llX, item shop %llX, barber %llX, List %llX, holder %llX)",
                ull(g_rW), ull(g_rC), ull(g_rB), ull(g_rList), ull(g_rRun));
    }
    std::vector<uint64_t> holders;
    int nW = 0, nC = 0, nB = 0;
    const double t0 = msNow();
    scanHeaps([&](uint64_t obj, uint64_t h) {
        if (h == g_rRun) { if (holders.size() < 256 && std::find(holders.begin(), holders.end(), obj) == holders.end()) holders.push_back(obj); }
        else if (h == g_rW) nW++;
        else if (h == g_rC) nC++;
        else if (h == g_rB) nB++;
    });
    struct Cand { uint64_t r; List L; int w, b; uint64_t wObj; };
    std::vector<Cand> cands;
    for (uint64_t r : holders) {
        List L;
        if (readList(r, L)) continue;
        Cand c{r, L, 0, 0, 0};
        std::vector<uint64_t> el(size_t(L.count) * (L.esz / 8));
        if (L.count && !readPtr(L.arr + 0x28, el.data(), size_t(L.count) * L.esz)) continue;
        for (int32_t i = 0; i < L.count; ++i) {
            const uint64_t o = el[size_t(i) * (L.esz / 8)];
            const uint64_t h = q64(o) & kHeaderMask;
            if (h == g_rW) { c.w++; c.wObj = o; }
            else if (h == g_rB) c.b++;
        }
        if (c.w) cands.push_back(c);
    }
    ws::detail("native shop: heap scan %.0f ms: %zu list holder(s), %d wardrobe, %d item shop, %d barber object(s); %zu list(s) "
            "hold a wardrobe controller", msNow() - t0, holders.size(), nW, nC, nB, cands.size());
    if (cands.size() > 1) {
        std::vector<Cand> keep;
        for (auto& c : cands)
            if (c.b) keep.push_back(c);
        cands.swap(keep);
    }
    if (cands.size() != 1) return cands.empty() ? "no runner list holds a wardrobe controller" : "more than one runner list qualifies";
    if (cands[0].w != 1) return "the runner list holds more than one wardrobe controller";
    const uint64_t R = cands[0].r, W = cands[0].wObj;
    for (uint32_t o : {0x98u, 0xA0u, 0xB0u, 0xB8u, 0xC8u, 0xD0u, 0x150u})
        if (!hasType(q64(W + o))) return "a field of W the factory needs is null or not a script object";
    ws::detail("native shop: R %llX (list %llX, %d items), W %llX", ull(R), ull(cands[0].L.list), cands[0].L.count, ull(W));
    g_R = R;
    g_W = W;
    return nullptr;
}

const char* make(uint64_t th, uint64_t gc0, bool male, bool* retry) {
    *retry = false;
    List L;
    const char* e = readList(g_R, L);
    bool wIn = false;
    for (int32_t i = 0; !e && i < L.count && !wIn; ++i) wIn = slotOf(L, i) == g_W;
    if (e || !wIn || !isObj(g_W, g_rW)) return "R / W changed since the find: nothing called";

    if (q8(L.list + 0x10) == 0) return "the runner list count's low byte is 0 (stand-in for p0 unusable now): nothing called";
    const uint64_t W = g_W;
    const uint64_t a[13] = {g_R, q64(W + 0xA0), q64(W + 0xA8), q64(W + 0xB0), q64(W + 0xB8), 0, q64(W + 0xD0), q64(W + 0xC8),
                            q64(W + 0x150), 0, 0, 0, q64(W + 0x98)};
    const uint64_t gc1 = gcCount();
    if (gc1 != gc0) ws::detail("native shop: GC count %llu at the find, %llu before the factory", ull(gc0), ull(gc1));
    uint64_t r[4];
    if (!call(th, g_sh, kFnFactory, "FACTORY func_78AAA7", a, 13, r, 1)) return "factory call failed";
    const uint64_t c = r[0], gc2 = gcCount();
    ws::detail("native shop: factory returned %llX %s; GC count %llu before, %llu after", ull(c), tname(c).c_str(), ull(gc1), ull(gc2));
    if (!isObj(c, g_rC)) return "the factory result is not a type 0x1C4B object: NOT rooted";

    if (gc2 != gc1) { *retry = true; return "a GC ran inside the factory call: NOT rooted (it will be collected)"; }
    struct Want { uint32_t off; uint64_t v; const char* what; };
    const Want want[] = {{0x98, a[1], "p1"}, {0xA0, a[2], "p2"}, {0xA8, a[12], "p12"}, {0xB0, a[3], "p3"}, {0xB8, a[4], "p4"},
                         {0xC0, 0, "p11"}, {0xC8, a[6], "p6"}, {0xD0, a[8], "p8"}, {0xD8, a[9], "p9"}, {0x160, a[7], "p7"}, {0x60, 0, "listener"}};
    std::string bad;
    for (const Want& w : want)
        if (q64(c + w.off) != w.v) bad += ws::fmt(" +0x%X(%s)", w.off, w.what);
    if (!q64(c + 0x88)) bad += " +0x88(PLAYER_ID null)";
    if (!q64(c + 0x10) || !q64(c + 0x18)) bad += " +0x10/+0x18 null";
    if (q32(c + 0x20) != 0) bad += " +0x20 not 0";
    if (static_cast<int32_t>(q32(c + 0x40)) != -1) bad += " +0x40 not -1";
    if (!bad.empty()) { ws::log("native shop: new controller fields differ from the plan:%s", bad.c_str()); return "made, but fields differ from the plan: NOT rooted"; }
    if (gcCount() != gc2) { *retry = true; return "a GC ran after the factory returned: NOT rooted"; }
    if ((e = readList(g_R, L)) != nullptr) return "R's list not readable before the Add: NOT rooted";
    const int32_t n0 = L.count;
    const uint64_t add[2] = {L.list, c};
    if (!call(th, g_sb, kFnListAdd, "ROOT List.Add func_022111", add, 2, r, 1)) return "List.Add call failed";
    const int32_t idx = static_cast<int32_t>(r[0]);
    const uint64_t gc3 = gcCount();
    List L2;
    e = readList(g_R, L2);
    const uint64_t slot = (!e && idx >= 0 && idx < L2.count) ? slotOf(L2, idx) : 0;
    ws::detail("native shop: List.Add returned index %d; count %d -> %d; slot %llX %s", idx, n0, e ? -1 : L2.count, ull(slot),
            slot == c ? "== the new controller" : tname(slot).c_str());
    if (e || idx < 0 || L2.count != n0 + 1 || !isObj(slot, g_rC) || (slot != c && gc3 == gc2))
        return "List.Add did not leave our controller at the returned index";
    keep(idx, male);
    return nullptr;
}

void release(uint64_t th, uint64_t c) {
    const uint64_t a[1] = {c};
    uint64_t r[4];
    call(th, g_sh, kFnRelease, "release func_16C11B", a, 1, r, 0);
    g_preloaded = false;
}

constexpr uint32_t kFnCamPush = 0x3A9A7F;
constexpr uint32_t kFnViewRules = 0x761BA0;
constexpr float kPitchMin = -0.30f, kPitchMaxTop = 0.30f, kFloorGap = 0.20f;
constexpr uint32_t kInputLookLr = 0xA987235Fu;
std::atomic<float> g_rendZ{0.f}, g_rendPitch{0.f}, g_rendHead{0.f};
std::atomic<bool> g_rendOk{false};
std::atomic<uint64_t> g_probeScene{0};
bool g_camHaveOrig = false, g_camOff = false;
uint64_t g_camPushAt = 0;
float g_camPushed[2] = {9.f, 9.f}, g_camWant = kPitchMaxTop, g_camDistWas = 0.f;
bool g_camLost = false;

float g_camIdleDist = 0.f, g_camDistNow = 0.f;
uint32_t g_camZfWas = 0;

constexpr uint64_t kStillMs = 300;
uint64_t g_camMovedAt = 0;
float g_camPitchWas = 0.f, g_camHeadWas = 0.f, g_camDistWas2 = 0.f;
uint64_t g_camZoomAt = 0, g_camOverAt = 0;
bool g_camZoomWas = false;
ZoomNowhere g_zoomNowhere;
uint64_t g_zoomOurs = 0;
std::atomic<bool> g_zoomed{false};
std::atomic<uint64_t> g_zoomReadAt{0};
ZoomWatch g_zoomWatch;
bool writeBytes(uint64_t p, const void* in, size_t n) {
    if (p < 0x10000 || p > 0x7FFFFFFFFFFFull) return false;
    __try { memcpy(reinterpret_cast<void*>(p), in, n); return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
uint64_t zoomFocus(uint64_t scene) { return uint64_t(f32(scene + 0x8C)) << 32 | f32(scene + 0x84); }
float dist20(uint64_t slot) { float d = 0.f; if (slot) fastRead(slot + 0x20, &d, 4); return d; }

ViewAgain g_viewAgain;
SceneFile g_sceneFile;
uint64_t g_sceneFileAt = 0;

uint64_t fileNative(uint8_t* handler) {
    uint64_t arg[4] = {SceneFile::kFile}, ret[4] = {};
    struct { uint64_t *args, *ret; int32_t argc, cells; } ctx{arg, ret, 1, 4};
    reinterpret_cast<void (*)(void*)>(handler)(&ctx);
    return ret[0];
}
int32_t g_homeIdx = -1;
SceneFile::Home homeWardrobe() {
    List L;
    if (readList(g_R, L)) return SceneFile::kUnknown;
    if (g_homeIdx < 0 || g_homeIdx >= L.count || !isObj(slotOf(L, g_homeIdx), g_rW))
        for (g_homeIdx = L.count - 1; g_homeIdx >= 0 && !isObj(slotOf(L, g_homeIdx), g_rW);) --g_homeIdx;
    return g_homeIdx < 0 ? SceneFile::kUnknown : f64(slotOf(L, g_homeIdx) + 0x128) ? SceneFile::kHolds : SceneFile::kFree;
}

void holdSceneFile() {
    if (!cfg::viewAgain || !g_fileLoaded || !g_fileLoad) return;
    const auto home = homeWardrobe();
    const int say = g_sceneFile.step((fileNative(g_fileLoaded) & 0xFF) != 0, home);
    fileNative(g_fileLoad);
    const uint64_t ms = GetTickCount64() - g_sceneFileAt;
    if (say & SceneFile::kHomeLetGo) ws::log("wardrobe view: the wardrobe at home gave the camera file back %llu ms after our preload: kept for our page", ull(ms));
    if (say & SceneFile::kGone && g_sceneFile.losses <= 6)
        ws::log("wardrobe view: the camera file was GONE %llu ms after our preload (the wardrobe at home: %s): asked for again", ull(ms),
                home == SceneFile::kHolds ? "holds it" : home == SceneFile::kFree ? "holds nothing" : "not known");
    if (say & SceneFile::kBack) {
        g_viewAgain = {};
        if (g_sceneFile.losses <= 6) ws::log("wardrobe view: the camera file is back after %llu ms", ull(ms));
    }
}
struct ViewSeen { uint64_t at = 0; uint32_t v[8] = {}; };
constexpr int kViewTrace = 12;
ViewSeen g_viewTrace[kViewTrace];
int g_viewTraceAt = 0, g_viewFaults = 0, g_viewGood = 0;
float real32(uint64_t p) { float v = 0.f; fastRead(p, &v, 4); return v; }

std::string viewRule(uint64_t scene, uint32_t property) {
    const uint64_t list = f64(f64(scene + 0x58) + 0x28), arr = list ? f64(list + 8) : 0;
    const uint32_t n = list ? f32(list + 0x10) : 0;
    if (!arr || n > 256 || f32(arr + 0x10) != 8) return ws::fmt("not readable (%u)", n);
    for (uint32_t i = n; i--;) {
        const uint64_t r = f64(arr + 0x28 + 8ull * i);
        if (f32(r + 0x14) == property) return ws::fmt("rule %d node %d level %d", int(f32(r + 0x10)), int(f32(r + 0x0C)), int(f32(r + 0x08)));
    }
    return ws::fmt("none of %u", n);
}
void viewLog(const char* what, uint64_t scene, uint64_t shot) {
    ws::log("wardrobe view: %s | piece %08X class %08X list %08X / %08X level %u, view %08X sent %08X, scene %X kept %u | shot %.2f / %.2f, aim %.3f, pitch %.3f: %s | pose %08X: %s | ped %X, scene file %X / %X%s",
            what, f32(scene + 0x8C), f32(scene + 0x110), f32(scene + 0x84), f32(scene + 0x88), f32(scene + 0x80), f32(scene + 0x108), f32(scene + 0x250), f32(scene + 0x144),
            f32(scene + 0x25C) & 0xFF, real32(shot + 0x50), real32(shot + 0x64), real32(shot + 0x10), real32(shot + 0x40), viewRule(scene, 0xC9FD9C54u).c_str(),
            f32(f64(scene + 0x160) + 8), viewRule(scene, 0x2325CFA7u).c_str(), f32(f64(scene + 0xF0) + 0x50), f32(scene + 0x50), f32(f64(scene + 0x58) + 8),
            g_sceneFile.missing ? " NOT LOADED" : g_sceneFile.ready ? " loaded" : " not looked at");
}
void viewTrace(uint64_t scene, uint64_t shot, uint32_t open) {
    const float dist = real32(shot + 0x50);
    ViewSeen s{GetTickCount64(), {f32(scene + 0x8C), f32(scene + 0x84), f32(scene + 0x80), f32(scene + 0x144), f32(scene + 0x108), f32(scene + 0x250), uint32_t(dist * 100.f + 0.5f), open}};
    const ViewSeen& last = g_viewTrace[(g_viewTraceAt + kViewTrace - 1) % kViewTrace];
    if (last.at && !memcmp(last.v, s.v, sizeof s.v)) return;
    g_viewTrace[g_viewTraceAt] = s;
    g_viewTraceAt = (g_viewTraceAt + 1) % kViewTrace;
}
void viewTraceOut() {
    const uint64_t now = GetTickCount64();
    for (int i = 0; i < kViewTrace; ++i) {
        const ViewSeen& s = g_viewTrace[(g_viewTraceAt + i) % kViewTrace];
        if (s.at) ws::log("wardrobe view:   %5llu ms ago: piece %08X list %08X level %u scene %X view %08X sent %08X shot %.2f look-ups %u", ull(now - s.at), s.v[0], s.v[1], s.v[2], s.v[3], s.v[4], s.v[5], s.v[6] / 100.f, s.v[7]);
    }
}

int viewStep(uint64_t th, uint64_t scene, uint64_t shot, uint32_t zf) {
    if (pagecall::typeHash(scene) != 0x1037076E8972316Dull) return 0;
    const uint64_t set = f64(scene + 0x58), rules = set ? f64(set + 0x20) : 0, runs = rules ? f64(rules + 0x10) : 0;
    const uint32_t mode = f32(scene + 0x144), view = f32(scene + 0x108), open = runs ? f32(runs + 0x10) : ~0u;
    viewTrace(scene, shot, open);
    const auto shows = ViewAgain::shows((mode & 2) != 0, view, real32(shot + 0x50), real32(shot + 0x64));
    const bool settled = !g_sceneFile.missing && open == 0 && !(mode & 128) && !(zf & (32 | 64 | 128)) && f32(scene + 0x264) == 0;
    const uint64_t focus = (uint64_t(f32(scene + 0x8C)) << 32 | f32(scene + 0x84)) ^ uint64_t(view) << 16;
    const bool fresh = focus != g_viewAgain.key || !g_viewAgain.done;
    const auto what = g_viewAgain.step(focus, shows, settled, GetTickCount64());
    if (what == ViewAgain::kNothing) {
        if (fresh && g_viewAgain.done && g_viewGood < 6) ++g_viewGood, viewLog("came by itself", scene, shot);
        return g_viewAgain.busy(shows) && cfg::viewAgain ? 1 : 0;
    }
    if (what == ViewAgain::kCame) return viewLog(g_viewAgain.tries == 1 ? "CAME after asking again" : "CAME after asking again twice", scene, shot), 0;
    if (what == ViewAgain::kGaveUp) return g_viewFaults <= 12 ? viewLog("did NOT come, asked twice: stays the whole figure", scene, shot) : void(), 0;
    if (g_viewAgain.tries == 1 && ++g_viewFaults <= 12) {
        viewLog("WRONG, the whole figure for a view that has a close shot", scene, shot);
        if (g_viewFaults <= 3) viewTraceOut();
    }
    if (!cfg::viewAgain) return g_viewAgain.done = true, 0;
    const uint32_t none = 0;
    writeBytes(scene + 0x250, &none, 4);
    const uint64_t a[2] = {scene, 0};
    uint64_t r[4];
    return call(th, g_sh, kFnViewRules, "view rules func_761BA0", a, 2, r, 0, true) ? 2 : -1;
}

void zoomFramings(uint64_t scene, uint64_t cam, uint32_t zf) {
    constexpr uint64_t kSceneType = 0x1037076E8972316Dull;
    const uint32_t mode = f32(scene + 0x144);
    if (!(mode & 2)) g_zoomOurs = 0;
    if (!cfg::zoomPresets || pagecall::typeHash(scene) != kSceneType) return;
    const uint64_t set = f64(scene + 0x58), rules = set ? f64(set + 0x20) : 0, open = rules ? f64(rules + 0x10) : 0;

    const bool settled = open && f32(open + 0x10) == 0 && !(mode & 128) && !(zf & (32 | 64 | 128)) && f32(scene + 0x264) == 0;
    if (!g_zoomNowhere.step((mode & 2) != 0, settled, dist20(f64(cam + 0x170)), dist20(f64(cam + 0x158)))) return;
    const uint32_t ours = mode | 2;
    if (writeBytes(scene + 0x144, &ours, 4)) g_zoomOurs = zoomFocus(scene);
}

handframe::HandFrame g_handFrame;
std::atomic<uint32_t> g_handAsk{0};
std::mutex g_handLock;
Ped g_handBody;
float g_handOver = 0.f;
handframe::Seen g_handSeen;
uint64_t g_handSeenAt = 0;
uint32_t g_handSeenFor = 0;
void handFiber() {
    const uint32_t view = g_handAsk.load();
    if (!view) return;
    Ped p;
    {
        std::lock_guard<std::mutex> l(g_handLock);
        p = g_handBody;
    }
    if (!ws::exists(p)) return;
    handframe::Seen s;
    const bool left = handframe::isLeft(view);
    const Vector3 wrist = camkit::bonePos(p, left ? camkit::kBoneLeft : camkit::kBoneRight);
    Vector3 at = wrist;
    if (handframe::isRing(view)) {
        Vector3 a, b;
        if (!camkit::namedBone(p, left ? camkit::joaat("skel_l_finger20") : camkit::joaat("skel_r_finger20"), &a) ||
            !camkit::namedBone(p, left ? camkit::joaat("skel_l_finger21") : camkit::joaat("skel_r_finger21"), &b)) return;
        at = camkit::vec((a.x + b.x) * 0.5f, (a.y + b.y) * 0.5f, (a.z + b.z) * 0.5f);
        if (camkit::apart(at, wrist) > 0.25f) return;
    }
    Vector3 cam, rot;
    float fov = 0.f;
    camkit::drawnCam(&cam, &rot, &fov);
    s.hand = {at.x, at.y, at.z}, s.cam = {cam.x, cam.y, cam.z}, s.pitch = rot.x, s.heading = rot.z;
    const float over = ENTITY::GET_ENTITY_COORDS(p, FALSE).z - g_floor.z;
    std::lock_guard<std::mutex> l(g_handLock);
    g_handOver = over;
    g_handSeen = s, g_handSeenAt = GetTickCount64(), g_handSeenFor = view;
}
bool closeTo(float a, float b, float by) { return std::fabs(a - b) <= by; }

int handRaise(uint64_t th, uint64_t scene, uint64_t cam, uint64_t shot, float raise, const char** why) {
    constexpr uint64_t kShotHash = 0xF46039C0A1F8A7E0ull, kSizeHash = 0x8221CCC72C4174A2ull;
    constexpr uint32_t kBlendTime = 0x74;
    constexpr uint32_t kAt[] = {0x08, 0x0C, 0x10, 0x50, 0x58, 0x5C};
    const uint64_t size = f64(scene + 0x170), zoomTo = f64(cam + 0x158);
    if (pagecall::typeHash(shot) != kShotHash || pagecall::typeHash(size) != kSizeHash) return *why = "another shot object", 0;
    const float by = real32(size + 0x30);
    if (f32(size + 0x34) != 3 || f8(size + 0x38) != 0 || !(by > 0.8f && by < 1.25f)) return *why = "another size rule", 0;
    if (!closeTo(real32(shot + 0x40), real32(cam + 0xC0), 0.01f) || !closeTo(real32(shot + 0x44), real32(cam + 0xC4), 0.01f) ||
        !closeTo(real32(shot + 0x50), real32(cam + 0xD0), 0.08f) || !closeTo(real32(shot + 0x70), real32(cam + 0xF0), 0.5f)) return *why = "the shot is not the one on screen", 0;
    const float zoomZ = real32(zoomTo + 0x10), aimZ = real32(cam + 0x90);
    if (!zoomTo || !closeTo(aimZ, 1.25f, 0.35f) || !closeTo(zoomZ, aimZ, 0.15f)) return *why = "another aim", 0;
    float was[6], ours[6];
    for (int i = 0; i < 6; ++i) was[i] = real32(shot + kAt[i]), ours[i] = (real32(cam + 0x80 + kAt[i]) + (kAt[i] == 0x10 ? raise : 0.f)) / by;
    const uint32_t timeWas = f32(shot + kBlendTime), glide = 250;
    bool ok = writeBytes(shot + kBlendTime, &glide, 4);
    for (int i = 0; i < 6; ++i) ok = writeBytes(shot + kAt[i], &ours[i], 4) && ok;
    const uint64_t a[2] = {cam, shot};
    uint64_t r[4];
    const bool called = ok && call(th, g_sh, kFnCamPush, "camera push func_3A9A7F (hand)", a, 2, r, 0, true);
    for (int i = 0; i < 6; ++i) writeBytes(shot + kAt[i], &was[i], 4);
    writeBytes(shot + kBlendTime, &timeWas, 4);
    if (!ok) return *why = "the shot cannot be written", 0;
    if (!called) return -1;
    const float zoomNew = zoomZ + raise;
    writeBytes(zoomTo + 0x10, &zoomNew, 4);
    return 1;
}
bool handStep(uint64_t th, uint64_t scene, uint64_t cam, uint64_t shot, uint32_t zf) {
    const uint32_t view = f32(scene + 0x108), mode = f32(scene + 0x144);
    const bool ours = handframe::corrects(cfg::leftHandView, g_spot) && handframe::isHand(view) && !(mode & 2) &&
                      pagecall::typeHash(scene) == 0x1037076E8972316Dull && closeTo(real32(shot + 0x40), handframe::kHerPitch, 0.01f);
    g_handAsk = ours ? view : 0;
    if (!ours) return g_handFrame.leave(), true;
    const uint64_t set = f64(scene + 0x58), rules = set ? f64(set + 0x20) : 0, runs = rules ? f64(rules + 0x10) : 0;
    const bool settled = runs && f32(runs + 0x10) == 0 && !(mode & 128) && !(zf & (32 | 64 | 128)) && f32(scene + 0x264) == 0 && f32(scene + 0x250) == view &&
                         f8(cam + 0x10) == 1 && f8(cam + 0x11) == 0 && closeTo(real32(cam + 0xD0), handframe::kHerDist, 0.05f);
    handframe::Seen s;
    bool fresh;
    float over;
    const uint64_t shown = f64(scene + 0xF0);
    Ped body;
    if (!shown || !fastRead(shown + 0x50, &body, sizeof body)) body = Ped{};
    {
        std::lock_guard<std::mutex> l(g_handLock);
        if (g_handBody != body) g_handBody = body, g_handSeenAt = 0;
        over = g_handOver;
        fresh = g_handSeenFor == view && GetTickCount64() - g_handSeenAt < 100;
        s = g_handSeen;
    }
    using H = handframe::HandFrame;
    const auto what = g_handFrame.step(view, settled, fresh ? &s : nullptr, GetTickCount64());
    if (what == H::kNothing) return true;
    const float aim = real32(cam + 0x90), by = real32(f64(scene + 0x170) + 0x30);
    const char* why = "too far off";
    const int done = what == H::kRaise ? handRaise(th, scene, cam, shot, g_handFrame.raise, &why) : 0;
    const auto& p = g_handFrame.place;
    const std::string end = what == H::kFine ? std::string("fine as it is") : done > 0 ? ws::fmt("aim raised by %.1f cm", g_handFrame.raise * 100.f)
                          : done < 0 ? std::string("the call failed") : ws::fmt("left as it is, %s (%.1f cm)", why, g_handFrame.raise * 100.f);
    ws::log("%s hand view: %s, body %.3f over the page's floor, %.2f above the middle (edge 0.41, wanted %.2f), %.2f m away, aim %.3f, size %.3f: %s",
            handframe::isLeft(view) ? "left" : "right", handframe::isRing(view) ? "ring" : "wrist", over, p.up, handframe::wanted(view), p.depth, aim, by, end.c_str());
    return done >= 0;
}
float distAfter(uint64_t cam) { float d = 0.f; fastRead(cam + 0xD0, &d, 4); return d; }
bool camStep(uint64_t th, uint64_t c) {
    if (g_camOff) return true;
    const uint64_t scene = f64(c + 0x148), cam = scene ? f64(scene + 0x248) : 0, shot = scene ? f64(scene + 0x78) : 0;
    g_probeScene = scene;
    if (!cam || !shot || f64(scene + 0x68) != cam) {
        if (!g_camLost) ws::log("native shop: camera: not reachable (scene %llX, cam %llX, shot %llX)", ull(scene), ull(cam), ull(shot));
        g_camLost = true;
        return true;
    }
    g_camLost = false;
    float lim[2] = {}, dist = 0.f;
    fastRead(shot + 0x38, lim, 8);
    fastRead(cam + 0xD0, &dist, 4);
    if (!g_camHaveOrig) {
        if (!(lim[0] < 0.f && lim[0] > -3.2f && lim[1] > 0.f && lim[1] < 3.2f)) {
            ws::log("native shop: camera: the shot's pitchLimits read %.3f %.3f: not what was expected, camera limits off", lim[0], lim[1]);
            g_camOff = true;
            return true;
        }
        g_camHaveOrig = true;
        g_camIdleDist = dist;
        ws::detail("native shop: camera: the game's shot pitchLimits %.3f %.3f, orbit distance %.3f (shot %llX, cam %llX)", lim[0], lim[1], dist, ull(shot), ull(cam));
    }
    const float floorZ = g_floor.z;
    const float z = g_rendZ.load(), pitch = g_rendPitch.load();

    float pivotH = -1.f;
    if (g_rendOk.load() && dist > 0.5f && dist < 6.f) {
        pivotH = z + dist * std::sin(pitch) - floorZ;
        const float sn = std::clamp((pivotH - kFloorGap) / dist, -0.25f, 0.30f);
        const float want = std::clamp(std::asin(sn), -0.20f, kPitchMaxTop);

        if (std::fabs(dist - g_camDistWas) < 0.002f && dist > g_camIdleDist - 0.03f && !(f32(cam + 0x40) & (32 | 64 | 128)))
            g_camWant += std::clamp(want - g_camWant, -0.02f, 0.02f);
    }
    g_camDistWas = dist;
    float wantLim[2] = {kPitchMin, std::max(g_camWant, kPitchMin + 0.10f)};

    const uint32_t zf = f32(cam + 0x40);
    g_zoomed = (zf & 64) != 0;
    g_zoomReadAt = GetTickCount64();
    if ((zf & 64) && !(g_camZfWas & 64)) {
        const uint64_t slot = f64(cam + 0x158);
        float sv[7] = {};
        if (slot) fastRead(slot + 0x08, sv, sizeof sv);
        const float sz = sv[2], sp = sv[4], sd = sv[6];
        const bool safe = !(zf & (32 | 128)) && slot && f64(cam + 0x180) == slot && f8(cam + 0x10) == 1;
        const uint64_t presets = f64(cam + 0x188);
        const uint32_t view = f32(scene + 0x108);
        const char* area = view == ws::joaat("head") || view == 0x01816757u ? "head" : view == ws::joaat("legs") || view == 0x8F375C8Bu ? "legs"
                         : view == ws::joaat("feet") ? "feet" : view == ws::joaat("torso") ? "torso" : view == ws::joaat("shorts") ? "shorts" : view == 0x93147756u ? "whole figure" : "other";
        const bool out = (zf & 512) != 0;
        float shotDist[2] = {};
        fastRead(shot + 0x50, &shotDist[0], 4), fastRead(shot + 0x64, &shotDist[1], 4);
        ws::log("wardrobe zoom: %s, camera distance %.2f -> %.2f (idle %.2f) | piece %08X class %08X list %08X / %08X level %u, view %08X (%s) sent %08X | scene %X%s, framings %s, %u of %u, camera flags %X way %X | shot %.2f / %.2f",
                out ? "out (right button / left trigger)" : "in (left button / right trigger)", dist, out ? dist20(f64(cam + 0x168)) : sd, dist20(f64(cam + 0x170)),
                f32(scene + 0x8C), f32(scene + 0x110), f32(scene + 0x84), f32(scene + 0x88), f32(scene + 0x80), view, area, f32(scene + 0x250), f32(scene + 0x144),
                g_zoomOurs ? " (value 2 by us)" : "", f8(cam + 0x1BD) ? "on" : "off", f32(cam + 0x190), presets ? f32(presets + 0x10) : 0u, zf, f32(cam + 0x14C), shotDist[0], shotDist[1]);
        const bool sane = sd > 0.5f && sd < 6.f && sz > -1.f && sz < 3.f && sp > -1.5f && sp < 1.5f;
        if (safe && sane) {
            float zl[2];
            zl[1] = std::clamp(std::asin(std::clamp((sz - kFloorGap) / sd, -0.9f, 0.9f)), -0.60f, kPitchMaxTop);
            zl[1] = std::max(zl[1], sp + 0.05f);
            zl[0] = std::min(kPitchMin, std::min(sp, zl[1]) - 0.15f);

            const bool other = g_zoomOurs && std::fabs(shotDist[0] - dist20(f64(cam + 0x170))) > 0.01f;
            const bool fits = other || g_camPushed[1] <= zl[1] + 0.03f && g_camPushed[1] >= sp + 0.05f && g_camPushed[0] <= sp - 0.03f;
            ws::detail("native shop: camera: ZOOM START (flags %X): target pivot %.2f m above the floor, pitch %.3f, distance %.2f -> %s pitchLimits %.3f %.3f (in force %.3f %.3f)",
                    zf, sz, sp, sd, fits ? "no push needed, wanted" : "push", zl[0], zl[1], g_camPushed[0], g_camPushed[1]);
            if (!fits) {
                writeBytes(shot + 0x38, zl, 8);
                const uint64_t a[2] = {cam, shot};
                uint64_t r[4];
                if (!call(th, g_sh, kFnCamPush, "camera push func_3A9A7F (zoom start)", a, 2, r, 0, true)) return false;
                g_camPushed[0] = zl[0], g_camPushed[1] = zl[1];
                g_camPushAt = GetTickCount64();
            }
        } else {
            ws::detail("native shop: camera: ZOOM START not pushed (flags %X, slot %llX, [cam+0x180] %llX, target z %.2f pitch %.3f distance %.2f): the idle limit stays",
                    zf, ull(slot), ull(f64(cam + 0x180)), sz, sp, sd);
        }
    }
    g_camZfWas = zf;
    const int viewed = viewStep(th, scene, shot, zf);
    if (viewed < 0) return false;
    if (viewed == 2) return true;
    if (!viewed) zoomFramings(scene, cam, zf);
    if (!handStep(th, scene, cam, shot, zf)) return false;

    const uint64_t t = GetTickCount64();
    const bool zoom = (zf & (32 | 64 | 128)) != 0 || dist < g_camIdleDist - 0.03f || std::fabs(dist - g_camDistNow) > 0.002f;
    g_camDistWas2 = g_camDistNow;
    g_camDistNow = dist;
    if (zoom) g_camZoomAt = t;
    if (zoom != g_camZoomWas) {
        ws::detail("native shop: camera: zoom %s (distance %.2f, idle %.2f, pivot %.2f m above the floor, limit wanted %.3f)",
                zoom ? "ON: no pushes now" : "off", dist, g_camIdleDist, pivotH, wantLim[1]);
        g_camZoomWas = zoom;
    }

    if ((zf & 64) && !(zf & (32 | 128)) && dist < g_camIdleDist - 0.3f && std::fabs(dist - g_camDistWas2) < 0.002f &&
        g_rendOk.load() && (pitch > g_camPushed[1] + 0.03f || z < floorZ + 0.10f) && t - g_camOverAt >= 1000) {
        ws::detail("native shop: camera: IN ZOOM the pitch %.3f is over the pushed limit %.3f or the camera is at the floor (camera z %.2f, floor %.2f, distance %.2f)",
                pitch, g_camPushed[1], z, floorZ, dist);
        g_camOverAt = t;
    }
    const float head = g_rendHead.load();
    if (std::fabs(pitch - g_camPitchWas) > 0.002f || std::fabs(head - g_camHeadWas) > 0.002f) g_camMovedAt = t;
    g_camPitchWas = pitch, g_camHeadWas = head;
    const bool first = g_camPushed[0] > 5.f;

    if (!first && g_rendOk.load() && pitch < wantLim[0] + 0.02f) wantLim[0] = std::max(pitch - 0.02f, -1.3f);
    const bool off = !zoom && t - g_camZoomAt >= 400 && (first || t - g_camMovedAt >= kStillMs) &&
                     (std::fabs(g_camPushed[0] - wantLim[0]) > 0.03f || std::fabs(g_camPushed[1] - wantLim[1]) > 0.03f);
    if (off && f8(cam + 0x10) == 1 && t - g_camPushAt >= 1200) {
        writeBytes(shot + 0x38, wantLim, 8);
        ws::detail("native shop: camera: push pitchLimits %.3f %.3f (shot had %.3f %.3f; pivot %.2f m above the floor, distance %.2f, camera z %.2f pitch %.3f)",
                wantLim[0], wantLim[1], lim[0], lim[1], pivotH, dist, z, pitch);
        const uint64_t a[2] = {cam, shot};
        uint64_t r[4];
        if (!call(th, g_sh, kFnCamPush, "camera push func_3A9A7F", a, 2, r, 0, g_camPushed[0] < 5.f)) return false;
        g_camPushed[0] = wantLim[0], g_camPushed[1] = wantLim[1];
        g_camPushAt = t;
    }
    return true;
}

constexpr uint64_t kNatBodyKits = 0x3E85BC0;
constexpr uint32_t kInventories = 0xA922BD8, kInventoryOf = 0xB44D50, kNoItemId = 0x671A1D0;
constexpr uint8_t kNatStartKits[] = {0x56, 0x57, 0x48, 0x83, 0xEC, 0x28, 0x83, 0x79, 0x10, 0x00};
scriptcode::Patch g_countCode = [] { scriptcode::Patch p{pagecount::kFrom, pagecount::kSize, {}}; memcpy(p.game, pagecount::kGame, pagecount::kSize); return p; }();
scriptcode::Patch g_tabCode = [] { scriptcode::Patch p{pagecount::kTabFrom, pagecount::kTabSize, {}}; memcpy(p.game, pagecount::kTabGame, pagecount::kTabSize); return p; }();
void (*g_kitsGame)(void*) = nullptr;
std::atomic<int> g_kitsHook{0};
double g_countFrameAt = 0;
int g_countLines = 0;
uint64_t storePage(uint64_t c);
bool styleHook(uint64_t rva, const uint8_t* start, size_t n, void* ours, void (**game)(void*), const char* what);
void onBodyKits(void* call) {
    pagecount::g.looked.fetch_add(1, std::memory_order_relaxed);
    perf::game(perf::kHookBodyKits, g_kitsGame, call);
}

uint64_t wardrobeSum(uint32_t inventory) {
    const auto lock = reinterpret_cast<void*>(g_base + cashsum::kLock);
    uint64_t sum = 0;
    reinterpret_cast<void (*)(void*)>(g_base + cashsum::kTake)(lock);
    __try {
        const uint64_t inv = reinterpret_cast<uint64_t (*)(uint64_t, uint32_t)>(g_base + kInventoryOf)(*reinterpret_cast<uint64_t*>(g_base + kInventories), inventory);
        const uint64_t box = inv ? *reinterpret_cast<uint64_t*>(inv + 0x70 + 4 * 8) : 0;
        if (box) {
            const uint32_t n = *reinterpret_cast<uint16_t*>(box + 0x10);
            const auto* child = *reinterpret_cast<uint64_t* const*>(box + 8);
            sum = 0xCBF29CE484222325ull ^ inventory ^ uint64_t(n) << 32;
            const auto add = [&sum](uint64_t v) { sum = (sum ^ v) * 0x9E3779B97F4A7C15ull; sum ^= sum >> 29; };
            for (uint32_t i = 0; i < n; ++i) {
                const uint64_t p = child[i], def = *reinterpret_cast<uint64_t*>(p + 0x38);
                add(*reinterpret_cast<uint64_t*>(p + 0x20) ^ *reinterpret_cast<uint64_t*>(p + 0x28) * 3);
                add(uint64_t(def ? *reinterpret_cast<uint32_t*>(def + 8) : 0) << 32 | *reinterpret_cast<uint32_t*>(p + 0x40));
                add(*reinterpret_cast<uint8_t*>(p + 0x44));
            }
            if (!sum) sum = 1;
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) { sum = 0; }
    reinterpret_cast<void (*)(void*)>(g_base + cashsum::kGive)(lock);
    return sum;
}
void countKitsHook() {
    if (g_kitsHook.load() || !cfg::pageCounts) return;
    g_kitsHook = styleHook(kNatBodyKits, kNatStartKits, sizeof kNatStartKits, reinterpret_cast<void*>(perf::hooked<perf::kHookBodyKits, &onBodyKits>), &g_kitsGame, "the kits of an outfit") ? 1 : 2;
}

void countOn(bool male) {
    if (!cfg::pageCounts || pagecount::g.bad) return;
    const uint64_t program = scriptcode::shared();
    const char* why = g_kitsHook.load() != 1 ? "the kits native is not hooked" : !overhook::works(g_car[1]) || uint64_t(g_car[1].fn) != g_base + 0x3C07510 ? "DOES_ENTITY_EXIST is not hooked"
                      : !program || program != g_sh ? "the script program is not there" : !scriptcode::put(program, g_countCode, pagecount::kOurs) ? "its code is not as expected" : nullptr;
    if (why) { ws::log("page counts: off: %s", why); return; }
    auto& h = pagecount::g.h;
    h.read = &fastRead, h.now = &msNow, h.thread = &curThread, h.signature = &wardrobeSum;
    h.page = [] { const char* w = nullptr; return storePage(ctl(&w)); };
    h.frame = [] { return int32_t(g_frame.load(std::memory_order_relaxed)); };
    g_countLines = 0;
    pagecount::begin(program, q64(program + 0xE8), male ? kTypeMale : kTypeFemale);
    pagecount::g.tabsIn = scriptcode::put(program, g_tabCode, pagecount::kTabOurs);
    if (!pagecount::g.tabsIn) ws::log("page counts: the row of tabs is not as expected: it is worked out at every tab change as the game does");
    static bool told = false;
    if (!told) ws::log("page counts: on: a section is counted once, not at every tab change");
    told = true;
}
void countWhy() {
    for (int i = 1; i < pagecount::kReasons; ++i)
        if (pagecount::g.refused[i]) ws::log("page counts: not kept: %s: %u times, first: %s", pagecount::kReasonText[i], pagecount::g.refused[i], pagecount::g.values[i]);
}
void countOff() {
    pagecount::g.live = false;
    if (g_tabCode.on && !scriptcode::restoreOurs(scriptcode::shared(), g_tabCode)) ws::log("page counts: the game's own code for the tabs was not put back (another mod changed it, or it is gone)");
    if (!g_countCode.on) return;
    if (!scriptcode::restoreOurs(scriptcode::shared(), g_countCode)) ws::log("page counts: the game's own code was not put back (another mod changed it, or it is gone)");
    const pagecount::Frame& f = pagecount::g.sum;
    if (f.asked) ws::log("page counts: this visit: %u asked, %u known (%lld pieces not walked again), %u walked (%lld pieces, %.0f ms), %u of them to compare, wrong %d | ahead %u sections, "
                         "%lld pieces, %.0f ms | forgotten %u times, not kept %u", f.asked, f.known, f.spared, f.walked, f.pieces, f.ms, f.checked, pagecount::g.bad, f.ahead, f.piecesAhead, f.msAhead,
                         pagecount::g.forgot, pagecount::g.notKept);
    if (f.asked || f.tabs) ws::log("page counts: this visit: tabs asked %u, %u known, %u looked through ahead, %.0f ms, changed %u times", f.tabs, f.tabsKnown, f.tabsAhead, f.tabMs, pagecount::g.tabsChanged);
    countWhy();
}
void countFrame() {
    const double t = msNow(), gap = t - g_countFrameAt;
    g_countFrameAt = t;
    pagecount::Frame f;
    static bool said = false;
    if (pagecount::g.bad && !said) said = true, ws::log("page counts: OFF until the game is started again, an answer differed from the game's: %s", pagecount::g.wrong);
    const bool some = pagecount::takeFrame(f);
    static bool why = false;
    if (!why && pagecount::g.sum.asked > 60 && !pagecount::g.sum.known) why = true, ws::log("page counts: nothing remembered after %u sections", pagecount::g.sum.asked), countWhy();
    if (!some || !cfg::perf || f.asked == f.ahead || g_countLines >= 300) return;
    ++g_countLines;
    ws::log("page counts: tab or page change, frame %.0f ms | sections asked %u: %u known (%lld pieces not walked), %u walked (%lld pieces, %.1f ms), %u of them to compare | ahead %u (%.1f ms) | tabs %u: %u known, %.1f ms",
            gap, f.asked - f.ahead, f.known, f.spared, f.walked, f.pieces, f.ms, f.checked, f.ahead, f.msAhead, f.tabs - f.tabsAhead, f.tabsKnown, f.tabMs);
}
bool countAhead(uint64_t th) {
    uint64_t p0 = 0;
    uint32_t place = 0;
    if (const uint32_t tab = pagecount::aheadTab(&p0, &place)) {
        alignas(16) static uint64_t mark[2] = {};
        const uint64_t none = 0x200000000ull, b[6] = {p0, none | place, none | tab, none, none, reinterpret_cast<uint64_t>(mark)};
        uint64_t r[4];
        pagecount::g.aheadCall = true;
        const bool ok = call(th, g_sh, pagecount::kTabFn, "look through a tab func_6D2EB1", b, 6, r, 1, true);
        pagecount::g.aheadCall = false;
        return ok;
    }
    const uint32_t key = pagecount::ahead(&p0);
    if (!key) return true;
    alignas(8) static int32_t count = 0, price = 0;
    alignas(8) static uint8_t flag[5][8] = {};
    const auto at = [](void* p) { return reinterpret_cast<uint64_t>(p); };
    const uint64_t a[9] = {p0, 0x200000000ull | key, at(&count), at(flag[0]), at(flag[1]), at(flag[2]), at(flag[3]), at(flag[4]), at(&price)};
    uint64_t r[4];
    pagecount::g.aheadCall = true;
    const bool ok = call(th, g_sh, pagecount::kFn, "count a section func_78BF8A", a, 9, r, 1, true);
    pagecount::g.aheadCall = false;
    return ok;
}

constexpr uint32_t kFnStoreFocus = 0x90FFBA;
constexpr uint32_t kFnStoreAgain = 0x9124E1;
constexpr uint32_t kFnDropLooks = 0x5E2A81;
constexpr uint32_t kFnUpDownText = 0x29AC12;
constexpr uint64_t kNatKitStyles = 0x3E856A0;
constexpr uint64_t kNatWornStyle = 0x3E86040;
constexpr uint64_t kNatItemInfo = 0x3E8CF10;
constexpr uint64_t kNatText = 0x37589B0;
constexpr uint8_t kNatStart[] = {0x56, 0x57, 0x48, 0x83, 0xEC, 0x28, 0x83, 0x79, 0x10, 0x00};
constexpr uint8_t kNatStart3[] = {0x56, 0x57, 0x53, 0x48, 0x83, 0xEC};
using NativeFn = void (*)(void*);
NativeFn g_listGame = nullptr, g_wornGame = nullptr;
std::atomic<uint32_t> g_ansKit{0}, g_ansItem{0}, g_ansStyle{0};
wearstyle::Piece g_style;
std::atomic<int> g_styleAsked{0};
std::atomic<bool> g_styleRow{false};
Ped g_stylePed{};
std::atomic<bool> g_stylePedOk{false};
bool g_listOn = false;
std::atomic<int> g_styleHooks{0};
bool g_styleOff = false, g_styleLabel = false;
uint32_t g_styleView = 0;
uint64_t g_styleLabelAt = 0, g_styleLabelKey = 0;

void nativeRaw(NativeFn fn, uint64_t* args, int argc, uint64_t* ret) {
    alignas(16) uint64_t context[32] = {reinterpret_cast<uint64_t>(args), reinterpret_cast<uint64_t>(ret), uint64_t(argc)};
    fn(context);
}
NativeFn nativeAt(uint64_t rva) { return reinterpret_cast<NativeFn>(g_base + rva); }
std::atomic<bool> g_styleLive{false};
bool g_styleDrop = false;
uint32_t g_styleWorn = 0;
uint32_t wornStyle(uint32_t kit) {
    return g_stylePedOk.load(std::memory_order_acquire) ? takeoff::wornStyle(g_stylePed, kit) : 0;
}
std::atomic<uint32_t> g_wheelKit{0}, g_wheelLook{0};
std::atomic<int> g_wheelCount{0};
std::atomic<uint32_t> g_wheelSaid{0};
std::atomic<WheelStyle> g_wheelOf{nullptr};
bool wheelAsks() {
    __try { return wheelstyle::wheelDresses(scriptThread()); } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
void onKitStyles(void* call) {
    auto** c = static_cast<uint64_t**>(call);
    const uint32_t kit = g_ansKit.load(std::memory_order_acquire);
    const uint32_t asked = !(c[0][0] & 0xFF) ? uint32_t(c[0][1]) : 0;
    const uint32_t look = asked && asked == g_wheelKit.load(std::memory_order_acquire) && wheelAsks() ? g_wheelLook.load() : 0;
    const WheelStyle of = asked && !look ? g_wheelOf.load(std::memory_order_acquire) : nullptr;
    const uint32_t clothes = of ? of(asked) : 0;
    perf::game(perf::kHookKitStyles, g_listGame, call);
    if (clothes) {
        __try { wheelstyle::first(c[1][0], clothes); } __except (EXCEPTION_EXECUTE_HANDLER) {}
        return;
    }
    if (look) {
        __try { if (wheelstyle::first(c[1][0], look)) g_wheelSaid = look, ++g_wheelCount; } __except (EXCEPTION_EXECUTE_HANDLER) {}
        return;
    }
    if (!asked || !g_styleLive.load(std::memory_order_acquire)) return;
    const uint32_t chosen = kit == asked ? g_ansStyle.load() : 0, worn = chosen ? 0 : wornStyle(asked);
    if (!chosen && !worn) return;
    __try {
        const uint64_t list = c[1][0];
        if (!list) return;
        const int n = *reinterpret_cast<const int32_t*>(list + 8);
        if (n < 2 || n > wearstyle::kMost || *reinterpret_cast<const uint32_t*>(list + 0x10) != 4) return;
        wearstyle::answer(reinterpret_cast<uint32_t*>(list + 0x28), n, chosen, worn);
    } __except (EXCEPTION_EXECUTE_HANDLER) {}
}
void onWornStyle(void* call) {
    auto** c = static_cast<uint64_t**>(call);
    const uint32_t kit = g_ansKit.load(std::memory_order_acquire);
    const bool ours = kit && uint32_t(c[0][2]) == kit;
    perf::game(perf::kHookWornStyle, g_wornGame, call);
    if (ours && uint32_t(c[1][0])) c[1][0] = g_ansStyle.load();
}
bool styleHook(uint64_t rva, const uint8_t* start, size_t n, void* ours, NativeFn* game, const char* what) {
    auto* fn = reinterpret_cast<uint8_t*>(g_base + rva);
    const char* why = !overhook::jumps(fn) && memcmp(fn, start, n) != 0 ? "its code is not as expected" : nullptr;
    if (!why) {
        MH_STATUS st = MH_Initialize();
        if (st == MH_OK || st == MH_ERROR_ALREADY_INITIALIZED) st = MH_CreateHook(fn, ours, reinterpret_cast<void**>(game));
        if (st == MH_OK) st = MH_EnableHook(fn);
        if (st != MH_OK) why = MH_StatusToString(st);
    }
    if (why) ws::log("wear style: %s: NOT on: %s", what, why);
    return !why;
}
bool listHookOn() {
    static int is = 0;
    if (!is) is = styleHook(kNatKitStyles, kNatStart, sizeof kNatStart, reinterpret_cast<void*>(perf::hooked<perf::kHookKitStyles, &onKitStyles>), &g_listGame, "the style list") ? 1 : 2;
    g_listOn = is == 1;
    return g_listOn;
}
void styleAnswer(const wearstyle::Piece* p) {
    g_ansKit.store(0, std::memory_order_release);
    g_ansItem = p ? p->item : 0;
    g_ansStyle = p ? p->names[p->shown] : 0;
    if (p) g_ansKit.store(p->kit, std::memory_order_release);
}

uint64_t storePage(uint64_t c);
uint64_t storePreview(uint64_t* scene = nullptr, uint64_t* body = nullptr) {
    const char* why = nullptr;
    const uint64_t page = storePage(ctl(&why)), s = page ? f64(page + 0xB0) : 0, b = s ? f64(s + 0xF0) : 0;
    const uint64_t preview = pagecall::typeHash(b) == 0x79607531A2CA289Cull ? f64(b + 0x48) : 0;
    if (scene) *scene = s, *body = b;
    return pagecall::typeHash(preview) == 0xFCEB10D8DA21AB24ull ? preview : 0;
}
bool styleDropLooks(uint64_t th, bool keepFocus) {
    uint64_t scene = 0, body = 0;
    const uint64_t preview = storePreview(&scene, &body);
    if (!preview) {
        static bool told = false;
        if (!told) told = true, ws::log("wear style: the page's ready looks were not found (scene %llX body %llX): the preview may not change", ull(scene), ull(body));
        return true;
    }
    const uint64_t a[3] = {preview, keepFocus, 0xFFFFFFFFull};
    uint64_t r[4];
    return call(th, g_sh, kFnDropLooks, "ready looks func_5E2A81", a, 3, r, 0, true);
}
void styleEnd(const char* why) {
    if (g_style.count && g_styleLive.load()) ws::log("wear style: %08X left (%s): on the body in %08X", g_style.item, why, wornStyle(g_style.kit));
    g_styleLive = g_styleDrop = false;
    g_styleWorn = 0;
    if (g_style.ours) ws::log("wear style: %08X: the choice ends (%s)", g_style.item, why);
    styleAnswer(nullptr);
    g_style = wearstyle::Piece{};
    g_styleLabel = false;
    g_styleLabelKey = 0;
    g_styleView = 0;
    g_styleRow = false;
}
void styleHooksOn() {
    if (g_styleHooks.load()) return;
    const auto* text = reinterpret_cast<const uint8_t*>(g_base + kNatText);
    const bool ok = (overhook::jumps(text) || memcmp(text, kNatStart3, sizeof kNatStart3) == 0) &&
                    listHookOn() &&
                    styleHook(kNatWornStyle, kNatStart3, sizeof kNatStart3, reinterpret_cast<void*>(perf::hooked<perf::kHookWornStyle, &onWornStyle>), &g_wornGame, "the style on the body") &&
                    takeoff::hookMarks();
    ws::log("wear style: up / down on the shop page: %s", ok ? "on" : "NOT on, the game is not as expected");
    g_styleHooks = ok ? 1 : 2;
}
void styleRead(uint32_t item) {
    g_style = wearstyle::Piece{};
    g_style.item = item;
    if (!item) return;
    alignas(16) uint32_t info[16] = {};
    uint64_t a[4] = {item, reinterpret_cast<uint64_t>(info), 0}, r[4] = {};
    nativeRaw(nativeAt(kNatItemInfo), a, 3, r);
    if (!(r[0] & 0xFF) || info[2] != ws::joaat("clothing") || !info[6]) return;
    uint64_t b[4] = {0, info[6]}, s[4] = {};
    nativeRaw(g_listGame, b, 2, s);
    if (!s[0]) return;
    const int n = int(f32(s[0] + 8));
    if (n < 2 || n > wearstyle::kMost || f32(s[0] + 0x10) != 4) return;
    uint32_t names[wearstyle::kMost] = {};
    if (!fastRead(s[0] + 0x28, names, size_t(n) * 4) || !wearstyle::choice(names, n)) return;
    memcpy(g_style.names, names, sizeof names);
    g_style.kit = info[6];
    g_style.count = n;
}
uint64_t storePage(uint64_t c) {
    const uint64_t menu = c ? f64(c + 0x78) : 0;
    return menu ? f64(menu + 0x48) : 0;
}
uint64_t styleText(uint32_t label, int one, int two) {

    alignas(16) static uint8_t record[0x90] = {};
    const uint32_t kInt = 0x8000000Bu;
    memcpy(record + 0x1C, &kInt, 4);
    struct Int { const void* type; int64_t value; };
    alignas(16) Int n[2] = {{record, one}, {record, two}};
    alignas(16) uint64_t list[8] = {};
    list[1] = 2;
    list[2] = 8;
    list[5] = reinterpret_cast<uint64_t>(&n[0]);
    list[6] = reinterpret_cast<uint64_t>(&n[1]);
    uint64_t a[4] = {0, label, reinterpret_cast<uint64_t>(list)}, r[4] = {};
    nativeRaw(nativeAt(kNatText), a, 3, r);
    return r[0];
}
bool styleShowText(uint64_t th, uint64_t text, bool quiet) {
    const char* why = nullptr;
    const uint64_t page = storePage(ctl(&why)), ds = page ? f64(page + 0xC8) : 0;
    if (!ds) return true;
    const uint64_t a[2] = {ds, text};
    uint64_t r[4];
    return call(th, g_sh, kFnUpDownText, "up / down prompt func_29AC12", a, 2, r, 0, quiet);
}

wornwatch::Watch g_wornWatch;
bool g_wornDrop = false;
bool showAgain(uint64_t th) {
    const char* why = nullptr;
    const uint64_t now = storePage(ctl(&why));
    if (!now) return true;
    const uint64_t a[4] = {now, 0, 0x200000001ull, 0};
    uint64_t r[4];
    return call(th, g_sh, kFnStoreAgain, "show the piece again func_9124E1", a, 4, r, 0, true);
}
bool wornReadAgain() {
    const uint64_t preview = storePreview();
    if (!preview) return false;
    __try {
        *reinterpret_cast<uint32_t*>(preview + 0x64) &= ~8u;
        return true;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
bool wornStep(uint64_t th, uint64_t c) {
    const uint64_t model = f64(c + 0x70), page = storePage(c), scene = page ? f64(page + 0xB0) : 0;
    if (!model || !scene || f64(page + 0xB8) != model || f64(page + 0x40)) {
        g_wornWatch.reset();
        g_wornDrop = false;
        return true;
    }
    if (!g_stylePedOk.load(std::memory_order_acquire)) return true;
    const uint32_t item = f32(scene + 0x8C);
    const wornwatch::What what = g_wornWatch.step(takeoff::wornSum(g_stylePed), item, (f32(page + 0x48) & 3) != 0, GetTickCount64());
    if (what != wornwatch::kNothing) {
        const bool ok = wornReadAgain();
        static bool told = false;
        if (!ok && !told) told = true, ws::log("worn list: the page's preview was not found: a jacket put on now may be missing on shirts");
        if (!ok || what != wornwatch::kSettled) return true;
        const bool same = item == g_wornWatch.item;
        ws::log("worn list: the clothes changed at %08X: the page reads them again%s", g_wornWatch.item, same ? "" : ", another piece is shown by now");
        g_wornDrop = same;
        if (!styleDropLooks(th, same)) return false;
        return same || showAgain(th);
    }
    if (g_wornDrop && item != g_wornWatch.item) {
        g_wornDrop = false;
        return styleDropLooks(th, true);
    }
    return true;
}

bool styleStep(uint64_t th, uint64_t c) {
    if (!cfg::wearStyle || g_styleOff || g_styleHooks.load() != 1) return true;
    const int asked = g_styleAsked.exchange(0);
    const uint64_t model = f64(c + 0x70), menu = f64(c + 0x78), page = storePage(c), scene = page ? f64(page + 0xB0) : 0, ds = page ? f64(page + 0xC8) : 0;
    if (!model || !scene || !ds || f64(page + 0xB8) != model || f64(page + 0x40)) {
        static bool told = false;
        if (!told) told = true, ws::log("wear style: this page is left alone (page %llX scene %llX menu object %llX partner %llX)", ull(page), ull(scene), ull(ds), ull(page ? f64(page + 0x40) : 0));
        if (g_style.item) styleEnd("not the store page");
        return true;
    }
    const uint32_t view = f32(menu + 0x50);
    if (view != g_styleView) {
        ws::log("wear style: page layout %08X (%s)", view, wearstyle::hasPrompt(view) ? "a row: has the up / down prompt" : view == 0xE7B8062Fu ? "GRID: no up / down prompt" :
                view == 0x8407A6ECu ? "a list" : view == 0x07B46012u ? "points" : "not known");
        g_styleView = view;
    }
    g_styleRow = wearstyle::hasPrompt(view);
    if (f32(page + 0x48) & 3) return true;
    const uint32_t item = f32(scene + 0x8C);
    const bool first = !g_styleLive.exchange(true);
    bool again = false;
    if (g_styleDrop) {
        g_styleDrop = false;
        if (!styleDropLooks(th, true)) return false;
    }
    if (item != g_style.item) {
        if (g_style.count) ws::detail("wear style: %08X left: on the body in %08X%s", g_style.item, wornStyle(g_style.kit), g_style.ours ? ", the choice was not put on" : "");
        g_styleDrop = g_style.ours;
        styleAnswer(nullptr);
        styleRead(item);
        if (g_style.count) {
            const uint32_t worn = wornStyle(g_style.kit);
            g_style.shown = g_style.natural(worn);
            g_styleWorn = worn;
            again = first && g_style.shown;
            ws::detail("wear style: %08X (kit %08X) has %d styles, shown %d%s", item, g_style.kit, g_style.count, g_style.shown + 1, worn ? ", on the body" : "");
        }
    }
    if (g_style.count) {
        const uint32_t worn = wornStyle(g_style.kit);
        const bool was = g_style.ours;
        g_style.settle(worn);
        if (worn != g_styleWorn) {
            ws::log("wear style: %08X on the body: %08X, was %08X", item, worn, g_styleWorn);
            g_styleWorn = worn;
            again = true;
        }
        if (was && !g_style.ours) {
            styleAnswer(nullptr);
            ws::log("wear style: %08X is on in style %d of %d (%08X)", item, g_style.shown + 1, g_style.count, worn);
        }
        if (asked) {
            g_style.press(asked, worn);
            styleAnswer(g_style.ours ? &g_style : nullptr);
            ws::log("wear style: %08X style %d of %d (%08X)%s", item, g_style.shown + 1, g_style.count, g_style.names[g_style.shown], g_style.ours ? "" : ", the game's own");
            if (!g_styleRow) ui::toast(ws::fmt("Wear Style %d of %d", g_style.shown + 1, g_style.count));
            again = true;
        }
    }
    if (again) {
        if (!styleDropLooks(th, false) || !showAgain(th)) return false;
    }
    const char* why = nullptr;
    const uint64_t page2 = storePage(ctl(&why)), ds2 = page2 ? f64(page2 + 0xC8) : 0;
    if (!ds2) return true;
    if (g_style.count && g_styleRow) {
        const uint64_t key = uint64_t(g_style.item) << 32 | uint32_t(g_style.shown) << 8 | uint32_t(g_style.count), now = GetTickCount64();
        const bool gone = !f64(ds2 + 0x58) && now - g_styleLabelAt > 500;
        if (key != g_styleLabelKey || gone) {
            const uint64_t text = styleText(wearstyle::label(g_style.names, g_style.count), g_style.shown + 1, g_style.count);
            if (!text) { ws::log("wear style: the game made no text: prompt off"); g_styleOff = true; styleEnd("no text"); return true; }
            if (!styleShowText(th, text, g_styleLabelKey != 0)) return false;
            const uint64_t p3 = storePage(ctl(&why)), d3 = p3 ? f64(p3 + 0xC8) : 0;
            if (!g_styleLabelKey) ws::log("wear style: prompt set: text %s, shown %u, page state %u / %u", f64(d3 + 0x58) ? "yes" : "NO", f8(d3 + 0x60), f8(d3 + 8), f32(d3 + 0x3C));
            g_styleLabelKey = key, g_styleLabelAt = now, g_styleLabel = true;
        }
    } else if (g_styleLabel) {
        g_styleLabel = false;
        g_styleLabelKey = 1;
        if (!styleShowText(th, 0, true)) return false;
    }
    return true;
}

constexpr uint32_t kWaitWear = 1, kWaitBuy = 2, kWaitShown = 4;
struct Wait { uint64_t since = 0; uint32_t bits = 0, item = 0; } g_wait;
std::atomic<uint32_t> g_buying{0};
std::atomic<uint32_t> g_paid{0};
bool waitStep(uint64_t th, uint64_t c) {
    const uint64_t model = f64(c + 0x70), page = storePage(c);
    if (!page || !model || f64(page + 0xB8) != model) { g_wait = Wait{}; return true; }
    const uint32_t state = f32(page + 0x48), bits = state & (kWaitWear | kWaitBuy);
    const uint64_t now = GetTickCount64(), scene = f64(page + 0xB0), ds = f64(page + 0xC8), grid = ds ? f64(ds + 0xF8) : 0;
    const uint32_t item = scene ? f32(scene + 0x8C) : 0;
    if (!bits) {
        if (g_wait.bits) ws::detail("native shop: %08X: done after %llu ms", g_wait.item, ull(now - g_wait.since));
        if (const uint32_t b = g_buying.exchange(0)) g_paid = b;
        g_wait = Wait{};
        return true;
    }
    if (bits != g_wait.bits) {
        ws::detail("native shop: %08X: waiting for%s%s (state %X, limit %s)", item, bits & kWaitBuy ? " the purchase" : "",
                bits & kWaitWear ? " the put-on" : "", state, f32(page + 0x84) ? "runs" : "none");
        g_wait = {now, bits, item};
        if (bits & kWaitBuy) g_buying = item;
        return true;
    }
    if (f32(page + 0x84) || now - g_wait.since < (bits & kWaitBuy ? 10000u : 5000u)) return true;
    const uint32_t freed = state & ~(kWaitWear | kWaitBuy | kWaitShown);
    if (!writeBytes(page + 0x48, &freed, sizeof freed)) return true;
    g_buying = 0;
    ws::log("native shop: %08X: %s never finished: the page is freed (state %X to %X)", g_wait.item,
            bits & kWaitBuy ? "the purchase" : "the put-on", state, freed);
    g_wait = Wait{};
    const int tile = grid ? int(f32(grid + 0xF0)) - 1 : -1, tiles = grid ? int(f32(grid + 0xF4)) : 0;
    if (tile < 0 || tile >= tiles) return true;
    const uint64_t a[2] = {page, 0x200000000ull | uint32_t(tile)};
    uint64_t r[4];
    return call(th, g_sh, kFnStoreFocus, "show the tile again func_90FFBA", a, 2, r, 0, true);
}

void styleKeys() {
    if (!g_stylePedOk.load()) {
        const Ped p = ws::me();
        if (ws::exists(p)) g_stylePed = p, g_stylePedOk.store(true, std::memory_order_release);
    }
    if (!cfg::wearStyle) return;
    styleHooksOn();
    static bool upWas = true, downWas = true;
    VhPadState pad{};
    const bool havePad = getPadState(&pad);
    const auto action = [](uint32_t a) {
        for (int p : {0, 2}) if (std::fabs(vh::invoke<float>(0xACD84A9C13C36472ull, p, a)) > 0.5f) return true;
        return false;
    };
    const UiKeyDownFn key = uikitKeyDown();
    const bool upAct = action(0x911CB09Eu) || action(0x1C0E57FCu), downAct = action(0x4403F97Fu) || action(0x77E76DE8u);
    const bool upRaw = (key && key(VK_UP)) || (havePad && (pad.buttons & 1)), downRaw = (key && key(VK_DOWN)) || (havePad && (pad.buttons & 2));
    const bool up = upAct || upRaw, down = downAct || downRaw;
    if (g_styleRow.load()) {
        if (up && !upWas) g_styleAsked++;
        if (down && !downWas) g_styleAsked--;
        static int said = 0;
        if (((up && !upWas) || (down && !downWas)) && said < 12) said++, ws::log("wear style: %s pressed (action %s, key or D-pad %s)", up ? "up" : "down",
                (up ? upAct : downAct) ? "yes" : "no", (up ? upRaw : downRaw) ? "yes" : "no");
    }
    upWas = up, downWas = down;
}
void camFiber() {
    const Vector3 rot = vh::invoke<Vector3>(0x7A22D9359FD97A42ull, 2);
    const Vector3 pos = vh::invoke<Vector3>(0x13D4BE90ACAD1FDAull);
    g_rendZ = pos.z;
    g_rendPitch = rot.x;
    g_rendHead = rot.z;
    g_rendOk = true;
}

std::atomic<bool> g_keyA{false}, g_keyD{false};
thread_local bool t_ownRead = false;

void zoomFiber() {
    if (!cfg::mouseZoom) return;
    const bool held = mousezoom::tick(true, true, true);
    const uint64_t now = GetTickCount64();
    const bool known = now - g_zoomReadAt.load() < 500;
    const ZoomWatch::What what = g_zoomWatch.step(held && known, g_zoomed.load(), now);
    if (what == ZoomWatch::kWorks) ws::log("wardrobe zoom: the left mouse button works");
    if (what == ZoomWatch::kDead)
        ws::log("wardrobe zoom: left mouse button held for a second and the page did NOT zoom (the game reads %.2f / %.2f)",
                vh::invoke<float>(0xACD84A9C13C36472ull, 0, 0x8CC9CD42u), vh::invoke<float>(0xACD84A9C13C36472ull, 2, 0x8CC9CD42u));
}

turnkeys::Keys g_turnKeys;
bool truekeysInstalled();
std::string smallFile(const std::wstring& path);
void readTurnKeys() {
    static bool told = false;
    static const bool truekeysThere = cfg::truekeysArrows == 2 || truekeysInstalled();
    bool truekeys = truekeysThere;
    turnkeys::Keys k;
    std::wstring from;
    bool native = false;
    if (const HMODULE m = GetModuleHandleW(L"native_input.dll")) {
        wchar_t dll[MAX_PATH] = {};
        GetModuleFileNameW(m, dll, MAX_PATH - 1);
        std::wstring dir = dll;
        dir = dir.substr(0, dir.find_last_of(L"\\/") + 1) + L"native-input\\";
        if (!turnkeys::phoneOnly(smallFile(dir + L"native-input.ini"))) {
            truekeys = false;
            native = turnkeys::read(smallFile(dir + L"native-bindings.ini"), &k);
        }
    }
    if (!truekeys && !native) {
        wchar_t exe[MAX_PATH] = {};
        GetModuleFileNameW(nullptr, exe, MAX_PATH);
        const std::wstring full = exe, dir = full.substr(0, full.find_last_of(L"\\/") + 1);
        for (const std::wstring& file : {dir + L"bindings.ini", dir + L"..\\controls.ini", dir + L"controls.ini", ws::moduleDir() + L"..\\controls.ini"}) {
            const std::string text = smallFile(file);
            if (text.empty()) continue;
            from = file;
            turnkeys::read(text, &k);
            break;
        }

        const HKL layout = GetKeyboardLayout(GetWindowThreadProcessId(GetForegroundWindow(), nullptr));
        turnkeys::byPlace(&k, int(MapVirtualKeyExW(0x1E, MAPVK_VSC_TO_VK, layout)), int(MapVirtualKeyExW(0x20, MAPVK_VSC_TO_VK, layout)));
    }
    if (told && k == g_turnKeys) return;
    told = true;
    g_turnKeys = k;
    ws::log("native shop: turning: %s / %s (%s)", turnkeys::text(k.left).c_str(), turnkeys::text(k.right).c_str(),
            truekeys ? "TrueKeys has the keys" : native ? "native-bindings.ini" : from.empty() ? "no key settings found" : from.find(L"bindings.ini") != std::wstring::npos ? "bindings.ini" : "controls.ini");
}
void askTurnKeyBlock() {
    static uint64_t last = 0;
    const uint64_t now = GetTickCount64();
    if (!last || now - last > 1000) readTurnKeys();
    last = now;
    if (!cfg::turnKeysBlock) return;
    for (const int k : g_turnKeys.left) if (k) blockGameKey(k);
    for (const int k : g_turnKeys.right) if (k) blockGameKey(k);
}

struct NavAction { uint32_t hash; const char* name; };
constexpr NavAction kNavActions[] = {
    {0xCBBCB0CBu, "SHOP_MENU_LEFT"},       {0x69723D06u, "SHOP_MENU_RIGHT"},
    {0x31DD5833u, "SHOP_MENU_STICK_LEFT"}, {0x3F8D1351u, "SHOP_MENU_STICK_RIGHT"},
    {0x06C089D4u, "GAME_MENU_STICK_LEFT"}, {0x5BDBE841u, "GAME_MENU_STICK_RIGHT"},
    {0xAD7FCC5Bu, "GAME_MENU_LEFT"},       {0x65F9EC5Bu, "GAME_MENU_RIGHT"},
    {0xF431D57Au, "GAME_MENU_LEFT_AXIS_X"}, {0x4D8FB4C1u, "MOVE_LR"},
    {0x4685AA33u, "GAME_MENU_RIGHT_AXIS_X"},
};
constexpr int kNavCount = int(sizeof kNavActions / sizeof kNavActions[0]);

constexpr uint32_t kGuardActions[] = {0x31DD5833u, 0x3F8D1351u, 0x06C089D4u, 0x5BDBE841u, 0xF431D57Au};

using KeyStateFn = SHORT(WINAPI*)(int);
KeyStateFn g_keyState = nullptr;
std::atomic<bool> g_arrowOn{false};
std::atomic<uint64_t> g_arrowAt{0};
std::atomic<int> g_hookBusy{0};
std::atomic<int> g_pulseKey{0};
std::atomic<uint64_t> g_pulseEnd{0};
std::atomic<bool> g_arrowL{false}, g_arrowR{false};

SHORT WINAPI onKeyState(int vk) {
    ++g_hookBusy;
    SHORT r = perf::game(perf::kHookKeyState, g_keyState, vk);
    if ((vk == 'A' || vk == 'D') && !t_ownRead && g_arrowOn.load(std::memory_order_relaxed) &&
        GetTickCount64() - g_arrowAt.load() < 500) {

        if ((g_keyState(vk == 'A' ? VK_LEFT : VK_RIGHT) & 0x8000) ||
            (g_pulseKey.load() == vk && GetTickCount64() < g_pulseEnd.load()))
            r = SHORT(r | 0x8000);
    }
    --g_hookBusy;
    return r;
}
std::string smallFile(const std::wstring& path) {
    FILE* f = _wfopen(path.c_str(), L"rb");
    if (!f) return {};
    std::string s(65536, '\0');
    s.resize(fread(s.data(), 1, s.size(), f));
    fclose(f);
    if (s.rfind("\xEF\xBB\xBF", 0) == 0) s.erase(0, 3);
    return s;
}

bool truekeysInstalled() {
    const auto has = [](std::wstring d) { return GetFileAttributesW((d + L"\\truekeys.ini").c_str()) != INVALID_FILE_ATTRIBUTES; };
    const auto hasIn = [&](std::string d) {
        while (!d.empty() && strchr("\r\n \\/\"", d.back())) d.pop_back();
        if (!d.empty() && d[0] == '"') d.erase(0, 1);
        wchar_t w[MAX_PATH] = {};
        return !d.empty() && MultiByteToWideChar(CP_UTF8, 0, d.c_str(), -1, w, MAX_PATH) && has(w);
    };
    const auto env = [](const wchar_t* name) {
        wchar_t w[MAX_PATH] = {};
        return GetEnvironmentVariableW(name, w, MAX_PATH) < MAX_PATH ? std::wstring(w) : std::wstring();
    };

    HMODULE mods[1024];
    DWORD bytes = 0;
    if (K32EnumProcessModules(GetCurrentProcess(), mods, sizeof mods, &bytes)) {
        std::wstring last;
        for (DWORD i = 0; i < (std::min)(bytes, DWORD(sizeof mods)) / sizeof(HMODULE); ++i) {
            wchar_t w[MAX_PATH] = {};
            GetModuleFileNameW(mods[i], w, MAX_PATH - 1);
            std::wstring d(w);
            const size_t cut = d.find_last_of(L"\\/");
            if (cut == std::wstring::npos) continue;
            d.resize(cut);
            if (d == last) continue;
            last = d;
            if (has(d)) return true;
        }
    }
    wchar_t exe[MAX_PATH] = {};
    GetModuleFileNameW(nullptr, exe, MAX_PATH - 1);
    std::wstring dir(exe);
    dir.resize(dir.find_last_of(L"\\/") + 1);
    if (has(dir) || hasIn(smallFile(dir + L"..\\game-dir.txt")) || hasIn(smallFile(ws::moduleDir() + L"..\\game-dir.txt"))) return true;
    for (const std::wstring& file : {env(L"APPDATA") + L"\\app.skuza.vodka\\launcher-config.json", dir + L"launcher-config.json",
                                     env(L"LOCALAPPDATA") + L"\\AmericasLauncher\\config.json"}) {
        const auto j = nlohmann::json::parse(smallFile(file), nullptr, false);
        if (!j.is_object()) continue;
        const auto paths = j.find("paths");
        const auto& at = paths != j.end() && paths->is_object() ? *paths : j;
        for (const char* key : {"gameDir", "GameFolder"}) {
            const auto v = at.find(key);
            if (v != at.end() && v->is_string() && hasIn(v->get<std::string>())) return true;
        }
    }
    return false;
}
bool hookKeyState() {
    if (g_keyState) return true;
    void* fn = reinterpret_cast<void*>(GetProcAddress(GetModuleHandleW(L"user32.dll"), "GetAsyncKeyState"));
    void* tramp = nullptr;
    MH_STATUS st = fn ? MH_CreateHook(fn, reinterpret_cast<void*>(perf::hooked<perf::kHookKeyState, &onKeyState>), &tramp) : MH_ERROR_FUNCTION_NOT_FOUND;
    if (st == MH_OK) {
        g_keyState = reinterpret_cast<KeyStateFn>(tramp);
        st = MH_EnableHook(fn);
        if (st != MH_OK) {
            MH_RemoveHook(fn);
            g_keyState = nullptr;
        }
    }
    if (st != MH_OK) ws::log("native shop: arrows: GetAsyncKeyState not hooked (%s)", MH_StatusToString(st));
    return st == MH_OK;
}
void arrowFiber() {
    static bool needed = false, refused = false;
    static int was = 0, frames = 0;
    static bool seen = false;
    static uint64_t since = 0;
    if (!cfg::truekeysArrows || refused) return;
    if (needed) {
        g_arrowAt = GetTickCount64();
        g_arrowOn = true;
        return;
    }
    const int held = g_arrowL.load() == g_arrowR.load() ? 0 : g_arrowL.load() ? VK_LEFT : VK_RIGHT;
    const uint64_t now = GetTickCount64();
    if (held != was) {

        const bool tapMissed = was && !held && !seen && frames >= 3 && now - since >= 30;
        const int key = was;
        was = held;
        seen = false;
        frames = 0;
        since = now;
        if (!tapMissed) return;
        was = 0;
        frames = -1;
        g_pulseKey = key == VK_LEFT ? 'A' : 'D';
    } else {
        if (!held) return;
        if (!(GetAsyncKeyState(held) & 0x8000)) return;
        ++frames;
        const uint32_t action = held == VK_LEFT ? 0xCBBCB0CBu : 0x69723D06u;
        for (int pad : {0, 2})
            if (std::fabs(vh::invoke<float>(0xACD84A9C13C36472ull, pad, action)) > 0.3f) seen = true;
        if (seen || frames < 4 || now - since < 60) return;
        g_pulseKey = held == VK_LEFT ? 'A' : 'D';
    }
    if (cfg::truekeysArrows == 1 && !truekeysInstalled()) {
        refused = true;
        ws::log("native shop: arrows: the game did not see the arrow as a grid step, but no truekeys.ini was found in the "
                "game folder: nothing changed ([Shop] truekeys_arrows = 2 turns the stand-in on anyway)");
        return;
    }
    if (!hookKeyState()) {
        refused = true;
        return;
    }
    g_pulseEnd = now + 80;
    g_arrowAt = now;
    needed = true;
    g_arrowOn = true;
    ws::log("native shop: arrows: TrueKeys keeps the arrows off the grid: from now on Left / Right reach the game as A / D "
            "on this page (A / D themselves only turn)");
}
void arrowHookOff() {
    g_arrowOn = false;
    if (!g_keyState) return;
    MH_DisableHook(reinterpret_cast<void*>(GetProcAddress(GetModuleHandleW(L"user32.dll"), "GetAsyncKeyState")));
    for (int i = 0; i < 100 && g_hookBusy.load(); i++) Sleep(1);
}

void readKeys() {
    const UiKeyDownFn down = uikitKeyDown();
    if (!down) return;
    t_ownRead = true;
    const auto any = [&](const int (&set)[turnkeys::kMost]) {
        for (const int k : set) if (k && down(k)) return true;
        return false;
    };
    g_keyA = any(g_turnKeys.left);
    g_keyD = any(g_turnKeys.right);
    g_arrowL = down(VK_LEFT) != 0;
    g_arrowR = down(VK_RIGHT) != 0;
    t_ownRead = false;
}

void turnFiber() {
    static int turnWas = 0;

    const int turn = (g_keyD.load() ? 1 : 0) - (g_keyA.load() ? 1 : 0);
    static uint64_t turnSince = 0;
    static int frames = 0, seen0 = 0, seen2 = 0, frameWas = 0;
    static double msWas = 0;
    static std::string pat;
    static float navMax[kNavCount] = {};
    static int guard = 0;
    static uint64_t focusWas = 0;
    static int focusMoves = 0, focusFrames = 0;
    const uint64_t tNow = GetTickCount64();
    const int frameNow = turn ? vh::invoke<int>(kGetFrameCount) : 0;
    const uint64_t scene = g_probeScene.load();
    const uint64_t focus = scene ? f64(scene + 0x250) : 0;
    if (turn != turnWas) {
        if (turnWas) {
            ws::detail("native shop: camera: A / D turn %d released after %llu ms: %d frames fed, read back on the next frame as set: pad 0 %d, pad 2 %d",
                    turnWas, ull(tNow - turnSince), frames, seen0, seen2);
            std::string nav;
            for (int i = 0; i < kNavCount; i++)
                if (navMax[i] > 0.05f) nav += ws::fmt(" %s %.2f", kNavActions[i].name, navMax[i]);
            ws::detail("native shop: A / D %s from the game, grid guard %s; the game saw while held (before the guard):%s; "
                    "focused item [scene+0x250] changed %d time(s) in %d frame(s)%s",
                    cfg::turnKeysBlock ? "kept" : "NOT kept (turn_keys_block = 0)", cfg::turnKeysGuard ? "on" : "off",
                    nav.empty() ? " none" : nav.c_str(), focusMoves, focusFrames, scene ? "" : " (no scene: not read)");
        }
        focusWas = focus;
        focusMoves = focusFrames = 0;

        if (turnWas && frames >= 30) ws::detail("native shop: camera: A / D pattern: %s", pat.c_str());
        pat.clear();
        turnSince = tNow;
        frames = seen0 = seen2 = 0;
        for (float& m : navMax) m = 0.f;
    }
    if (turn || guard > 0) {
        if (focus != focusWas) ++focusMoves;
        focusWas = focus;
        ++focusFrames;
    }
    if (turn) {
        for (int i = 0; i < kNavCount; i++)
            for (int pad : {0, 2})
                navMax[i] = std::max(navMax[i], std::fabs(vh::invoke<float>(0xACD84A9C13C36472ull, pad, kNavActions[i].hash)));
        guard = 1;
    }

    const bool arrow = g_arrowOn.load() && (g_arrowL.load() || g_arrowR.load());
    if (guard > 0 || arrow) {
        if (cfg::turnKeysGuard)
            for (uint32_t a : kGuardActions)
                for (int pad : {0, 2}) PAD::DISABLE_CONTROL_ACTION(pad, a, FALSE);
        if (!turn && guard > 0) --guard;
    }
    if (turn) {
        const float val = float(turn) * (tNow - turnSince >= 1000 ? 1.0f : 0.6f);
        if (frames) {
            const bool s0 = std::fabs(vh::invoke<float>(0xACD84A9C13C36472ull, 0, kInputLookLr)) > 0.3f;
            if (s0) ++seen0;
            if (pat.size() < 700) {
                const int d = frameNow - frameWas;
                if (d != 1) pat += ws::fmt("(%d)", d);
                if (msNow() - msWas > 30.0) pat += '~';
                pat += s0 ? '1' : '0';
            }
            if (std::fabs(vh::invoke<float>(0xACD84A9C13C36472ull, 2, kInputLookLr)) > 0.3f) ++seen2;
        }
        vh::invoke<int>(0x045C4FA1175DA798ull, 0, kInputLookLr, val);
        vh::invoke<int>(0x045C4FA1175DA798ull, 2, kInputLookLr, val);
        ++frames;
        frameWas = frameNow;
        msWas = msNow();
    }
    turnWas = turn;
}

void step(uint64_t th) {
    int st = g_state.load();
    bool male;
    float pos[3], head;
    floorrule::Floor floor;
    bool posOk;
    {
        std::lock_guard<std::mutex> l(g_posLock);
        male = g_male;
        memcpy(pos, g_pos, sizeof pos);
        floor = g_floor;
        head = g_head;
        posOk = g_posOk;
    }
    if (g_vmSuspect) return finish(kResFailBeforePage, "an earlier script call failed: refused until the plugin is reloaded");
    if (st == kTick) {
        if (g_cancel.exchange(false)) ws::log("native shop: stop asked while the page is up: it ends when you back out of it");
    } else if (g_cancel.load()) {
        const char* why = nullptr;
        const uint64_t c = g_preloaded ? ctl(&why) : 0;
        if (c) release(th, c);
        return finish(kResCancelled, "stopped before the page was up%s", c ? " (preload released)" : "");
    } else if (st <= kPreload && GetTickCount64() - g_openAt > kStartTimeoutMs) {
        return finish(kResFailBeforePage, "not started within 15 s of the request (game paused?)");
    }
    if (st == kArmed) {
        int expect = kArmed;
        if (!g_state.compare_exchange_strong(expect, kFind)) return;
        st = kFind;
    }
    switch (st) {
    case kFind: {
        const uint64_t gc0 = gcCount();
        if (const char* e = find(th)) return finish(kResFailBeforePage, "find: %s", e);
        if (g_idx < 0) adopt();
        if (g_idx >= 0) {
            const char* why = nullptr;
            uint64_t c = ctl(&why);
            if (c && g_adopted) {
                const Snap s = snap(c, 0);
                if (s.f40 != -1 || (s.fsm != 0 && s.fsm != 255) || (s.set & (1 | 32))) {
                    logSnap("the controller from before the reload is not idle", 0, s);
                    why = "it is not idle";
                    c = 0;
                }
            }
            if (c && q64(c + 0x98) == q64(g_W + 0xA0) && q64(c + 0x60) == 0 && male == g_madeMale) {
                ws::detail("native shop: reusing our controller at list index %d (%llX)%s", g_idx, ull(c),
                        g_adopted ? " (taken over from before the plugin reload)" : "");
                g_adopted = false;
                g_state = kPreload;
                return;
            }
            ws::log("native shop: our controller at index %d is not usable (%s): making a new one%s", g_idx,
                    why ? why : male != g_madeMale ? "the character changed" : "the slot holds another 0x1C4B object",
                    c ? " (the old one stays in the list)" : "");
            keep(-1, true);
        }
        g_owed = false;
        bool retry = false;
        if (const char* e = make(th, gc0, male, &retry)) {
            if (retry && ++g_makeTries < kMakeTries) {
                ws::log("native shop: make: %s; trying again next frame (%d of %d)", e, g_makeTries + 1, kMakeTries);
                g_state = kFind;
                return;
            }
            return finish(kResFailBeforePage, "make: %s", e);
        }
        ws::detail("native shop: made + rooted at index %d (%s)", g_idx, male ? "Jason" : "Lucia");
        g_state = kPreload;
        return;
    }
    case kPreload: {
        const char* why = nullptr;
        const uint64_t c = ctl(&why);
        if (!c) return finish(kResFailBeforePage, "controller not found (%s)", why);
        g_lastC = c;
        if (g_owed) {
            g_owed = false;
            release(th, c);
            ws::log("native shop: the preload of the open that stalled is released");
        }
        const Snap s = snap(c, 0);
        logSnap("before the open", 0, s);
        if (s.f40 != -1 || (s.fsm != 0 && s.fsm != 255) || (s.set & (1 | 32))) {
            keep(-1, true);
            return finish(kResFailBeforePage, "our controller is not idle (see the line above): nothing called");
        }
        const uint64_t a[1] = {c};
        uint64_t r[4];
        if (!call(th, g_sh, kFnPreload, "preload func_65F0D0", a, 1, r, 1)) return finish(kResFailBeforePage, "preload call failed");
        g_preloaded = true;
        g_sceneFile = {}, g_sceneFileAt = GetTickCount64();
        holdSceneFile();
        g_polls = 0;
        g_state = kPoll;
        return;
    }
    case kPoll: {
        const char* why = nullptr;
        const uint64_t c = ctl(&why);
        if (!c) return finish(kResFailBeforePage, "controller lost while waiting for the preload (%s)", why);
        const uint64_t a[1] = {c};
        uint64_t r[4];
        ++g_polls;
        holdSceneFile();
        if (!call(th, g_sh, kFnLoaded, "loaded? func_16C142", a, 1, r, 1, g_polls > 1)) return finish(kResFailBeforePage, "loaded? call failed");
        if ((r[0] & 0xFF) == 1) {
            ws::detail("native shop: preload ready after %d frame(s)", g_polls);
            g_state = kOpen;
        } else if (g_polls >= kPollFrames) {
            release(th, c);
            finish(kResFailBeforePage, "preload not ready after %d frames: open NOT called, preload released", kPollFrames);
        }
        return;
    }
    case kOpen: {
        const char* why = nullptr;
        const uint64_t c = ctl(&why);
        if (!c) return finish(kResFailBeforePage, "controller lost before the open (%s)", why);
        if (male != g_madeMale || !posOk || (pos[0] == 0.f && pos[1] == 0.f && pos[2] == 0.f)) {
            release(th, c);
            return finish(kResFailBeforePage, "%s: open NOT called, preload released",
                          male != g_madeMale ? "the character changed" : "no player position");
        }
        uint32_t lr[8] = {male ? g_goods.storeMale : g_goods.storeFemale, g_goods.node, g_goods.label, g_goods.typeMale, g_goods.typeFemale, 0, 0, kArea};
        uint32_t ls[12] = {};
        const float z = floor.z;
        memcpy(&ls[0], &pos[0], 4);
        memcpy(&ls[1], &pos[1], 4);
        memcpy(&ls[2], &z, 4);
        memcpy(&ls[4], &head, 4);
        ls[5] = kSceneFlags;
        ls[6] = male ? ws::kJason : ws::kLucia;
        uint64_t a[11];
        a[0] = c;
        memcpy(a + 1, lr, 32);
        memcpy(a + 5, ls, 48);
        ws::log("native shop: open at %.3f %.3f %.3f (floor: %s; ped centre z %.3f, %.3f over it), heading %.4f, %s", double(pos[0]), double(pos[1]),
                double(z), floorrule::nameOf(floor.by), double(pos[2]), double(pos[2] - z), double(head), male ? "Jason" : "Lucia");
        uint64_t r[4];
        if (!g_spot) countOn(male);
        if (!call(th, g_sh, kFnOpen, "OPEN func_16C08E", a, 11, r, 1)) return finish(kResFailBeforePage, "open call failed");
        const Snap s = snap(c, 0);
        logSnap("after the open", 0, s);
        if ((s.f20 & 1) || s.f40 == -2) ws::detail("native shop: open started the controller: ticking from the next frame");
        else ws::log("native shop: the open did NOT start the controller (pause menu or map still open?): ticking it to idle, then release");
        g_ticks = g_idleRun = 0;
        g_holdSeen = -2;
        g_camHaveOrig = g_camOff = false;
        g_camLost = false;
        g_camPushed[0] = g_camPushed[1] = 9.f;
        g_camWant = kPitchMaxTop;
        g_camZoomWas = false;
        g_zoomNowhere = {}, g_zoomOurs = 0;
        g_handFrame.leave(), g_handAsk = 0;
        g_viewAgain = {}, g_viewGood = 0, g_viewTraceAt = 0;
        for (ViewSeen& v : g_viewTrace) v = {};
        g_camZfWas = 0;
        g_camZoomAt = g_camOverAt = 0;
        g_rendOk = false;
        g_depthSeen = -1;
        g_depthOk = true;
        g_pageSeen = g_haveSeen = false;
        g_state = kTick;
        return;
    }
    case kTick: {
        const char* why = nullptr;
        const uint64_t c = ctl(&why);
        if (!c) return finish(g_pageSeen ? kResOk : kResFailBeforePage, "controller lost from the list slot (%s): ticking stopped", why);
        if (c != g_lastC) {
            ws::detail("native shop: controller moved %llX -> %llX (the list slot followed)", ull(g_lastC), ull(c));
            g_lastC = c;
        }
        const uint64_t a[1] = {c};
        uint64_t r[4];
        if (!g_pageSeen || (g_haveSeen && g_seen.ret == -2 && g_seen.fsm == 3)) holdSceneFile();
        if (!call(th, g_sh, kFnTick, "tick func_05B0F7", a, 1, r, 1, g_ticks > 0))
            return finish(g_pageSeen ? kResOk : kResFailBeforePage, "tick call failed: ticking stopped");
        g_ticks++;
        const Snap s = snap(c, static_cast<int32_t>(r[0]));
        if (!g_haveSeen || differs(s, g_seen)) {
            logSnap("tick", g_ticks, s);
            g_seen = s;
            g_haveSeen = true;
        }
        if (!g_pageSeen && ((s.fsm >= 2 && s.fsm != 255) || (s.set & 1))) {
            g_pageSeen = true;
            g_upFlag = true;
            ws::log("native shop: PAGE UP at tick %u", g_ticks);
        }
        if (g_pageSeen && s.ret == -2 && s.fsm == 3) {
            const char* w2 = nullptr;
            const uint64_t c2 = ctl(&w2);
            const uint64_t model = c2 ? f64(c2 + 0x70) : 0, menu = c2 ? f64(c2 + 0x78) : 0;
            const uint64_t page = menu ? f64(menu + 0x48) : 0;
            const uint64_t ds = page ? f64(page + 0xC8) : 0;
            const uint64_t hist = model ? f64(model + 0x28) : 0;
            const int depth = hist ? int(f32(hist + 0x10)) : -1;
            const uint64_t downAt = g_backDownAt.load();
            const uint64_t heldMs = downAt ? GetTickCount64() - downAt : 0;
            const uint64_t kOne = 0x200000001ull;
            int now = -1;
            uint64_t hr[4];
            if (ds && model && f64(page + 0xB8) == model) {
                const bool quiet = g_holdSeen != -2;

                if (depth != g_depthSeen || !g_depthOk || depth <= 0) {
                    const uint64_t h[4] = {ds, model, kOne, kOne};
                    if (!call(th, g_sh, kFnBackMode, "hold-to-close func_68D984", h, 4, hr, 0, quiet))
                        return finish(kResOk, "hold-to-close call failed: ticking stopped");
                    const bool lower = (f8(ds + 0x31) & 1) != 0;
                    if (lower != (depth > 0) && g_depthOk) {
                        g_depthOk = false;
                        ws::log("native shop: hold to close: depth %d disagrees with the game's helper (single Back %s): depth not used, "
                                "hold Exit at the top level only", depth, lower ? "ON" : "off");
                    }
                }
                if (g_depthOk && depth > 0) {
                    const uint64_t e[2] = {ds, kOne};
                    if (!call(th, g_sh, kFnShowExit, "show hold Exit func_29A99B", e, 2, hr, 0, quiet))
                        return finish(kResOk, "show-exit call failed: ticking stopped");
                }
                now = int(f8(ds + 0x31) & 1) | int(f8(ds + 0x38) & 1) << 1;

                if (g_depthOk && g_depthSeen > 0 && depth >= 0 && depth < g_depthSeen) {
                    ws::detail("native shop: level %d -> %d with back held %llu ms", g_depthSeen, depth, ull(heldMs));
                    if (heldMs >= kHoldCloseMs) {
                        const uint64_t x[2] = {page, kOne};
                        ws::log("native shop: hold completed below the top level: closing the page (store page func_6D3673)");
                        if (!call(th, g_sh, kFnPageClose, "page close func_6D3673", x, 2, hr, 0))
                            return finish(kResOk, "page close call failed: ticking stopped");
                    }
                }
                g_depthSeen = depth;
            }
            if (now != g_holdSeen) {
                if (now < 0) ws::log("native shop: hold to close: page / data source not reachable (menu %llX page %llX ds %llX)", ull(menu), ull(page), ull(ds));
                else ws::detail("native shop: hold to close at tick %u: level %d, single Back %s, hold Exit %s (ds %llX)", g_ticks, depth, (now & 1) ? "ON" : "off", (now & 2) ? "ON" : "off", ull(ds));
                g_holdSeen = now;
            }
        }
        g_oddFor = g_pageSeen && !(s.ret == -2 && s.fsm == 3) ? g_oddFor + 1 : 0;
        if (g_pageSeen && s.ret == -2 && s.fsm == 3) {
            const char* w3 = nullptr;
            if (const uint64_t c3 = ctl(&w3))
                if (!camStep(th, c3)) return finish(kResOk, "camera push call failed: ticking stopped");
            if (const uint64_t c6 = ctl(&w3))
                if (!wornStep(th, c6)) return finish(kResOk, "worn list call failed: ticking stopped");
            if (const uint64_t c4 = ctl(&w3))
                if (!styleStep(th, c4)) return finish(kResOk, "wear style call failed: ticking stopped");
            if (!g_spot && ctl(&w3) && !takeoffall::step(th, [] { const char* w = nullptr; return storePage(ctl(&w)); }))
                return finish(kResOk, "take off all call failed: ticking stopped");
            if (ctl(&w3) && !savedoutfits::step(th, [] { const char* w = nullptr; return storePage(ctl(&w)); }))
                return finish(kResOk, "saved outfits call failed: ticking stopped");
            if (const uint64_t c5 = ctl(&w3))
                if (!waitStep(th, c5)) return finish(kResOk, "page wait call failed: ticking stopped");
            if (!countAhead(th)) return finish(kResOk, "section count call failed: ticking stopped");
        } else {
            if (!g_spot && !takeoffall::leave(th, [] { const char* w = nullptr; return storePage(ctl(&w)); }))
                return finish(g_pageSeen ? kResOk : kResFailBeforePage, "take off all call failed: ticking stopped");
            if (!savedoutfits::leave(th, [] { const char* w = nullptr; return storePage(ctl(&w)); }))
                return finish(g_pageSeen ? kResOk : kResFailBeforePage, "saved outfits call failed: ticking stopped");
            g_wornWatch.reset();
            g_wornDrop = false;
            if (g_style.item) styleEnd("page closing");
        }
        g_idleRun = (s.ret == -1 && s.fsm == 0) ? g_idleRun + 1 : 0;
        if (cfg::nativeShopTeleport && !g_spot && g_pageSeen && g_idleRun == 1) ui::blackNow();
        if (g_pageSeen && g_idleRun > 0) g_closingFlag = true;
        if (g_idleRun < uint32_t(kIdleFrames)) return;
        release(th, c);
        return finish(g_pageSeen ? kResOk : kResFailBeforePage, "page %s, idle %d frames, released after %u ticks",
                      g_pageSeen ? "closed" : "NEVER seen", kIdleFrames, g_ticks);
    }
    default: return;
    }
}

void stepGuarded(uint64_t th) {
    __try {
        step(th);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        g_result = g_pageSeen ? kResOk : kResFailBeforePage;
        g_state = kFinished;
        ws::log("native shop: FAULT %08lX inside the step: stopped (carriers are disarmed next frame)", GetExceptionCode());
    }
}

bool ownThreadStack() {
    const uint64_t teb = __readgsqword(0x30), top = __readgsqword(0x08);
    uint16_t flags = 0;
    if (fastRead(teb + 0x17EE, &flags, 2) && !(flags & 4)) return true;

    static const uint64_t start[2] = {
        reinterpret_cast<uint64_t>(GetProcAddress(GetModuleHandleW(L"kernel32.dll"), "BaseThreadInitThunk")),
        reinterpret_cast<uint64_t>(GetProcAddress(GetModuleHandleW(L"ntdll.dll"), "RtlUserThreadStart"))};
    const uint64_t here = reinterpret_cast<uint64_t>(_AddressOfReturnAddress());
    if (here >= top) return false;
    for (uint64_t a = (std::max)(here & ~7ull, top - 0x1800); a + 8 <= top; a += 8) {
        uint64_t v = 0;
        if (!fastRead(a, &v, 8)) return false;
        for (const uint64_t f : start)
            if (f && v > f && v < f + 0x60) return true;
    }
    return false;
}
using stackbase::Kind;
uint64_t* storedBase() {
    uint8_t* blk = g_slot >= 0 ? blockAt(g_slot, false) : nullptr;
    return blk ? reinterpret_cast<uint64_t*>(blk + 0xF68) : nullptr;
}
Kind stackKind() {
    static stackbase::NotOwn notOwn;
    uint64_t base = 0;
    if (!fastRead(reinterpret_cast<uint64_t>(storedBase()), &base, 8)) return stackbase::kUnknown;
    const uint64_t top = __readgsqword(0x08);
    const Kind k = stackbase::kindOf(base, top, [&] {
        const uint64_t now = GetTickCount64();
        if (notOwn.known(top, now)) return false;
        const bool own = ownThreadStack();
        if (!own) notOwn.add(top, now);
        return own;
    });
    if (!base) {
        const bool own = k == stackbase::kGame;
        static bool told[2] = {};
        if (!told[own]) ws::log("native shop: the game has no stack base for this thread yet: %s", own ? "its own stack, going on" : "a fiber, no step there");
        told[own] = true;
    }
    return k;
}
bool ownStack(Kind k) { return k == stackbase::kGame || k == stackbase::kLend; }

void lendBase(stackbase::Lend& lend) {
    if (stackKind() != stackbase::kLend) return;
    ULONG_PTR low = 0, high = 0;
    GetCurrentThreadStackLimits(&low, &high);
    uint64_t* cells = storedBase();
    if (!g_lentN++) {
        g_baseGame = cells[0], g_baseHere = high;
        static bool told = false;
        if (!told) ws::log("native shop: the game stored another stack's base for this thread (%llX, real %llX): the right one is lent to it for each step", ull(cells[0]), ull(high));
        told = true;
    }
    lend.begin(cells, {high, low});
}

threadfollow::Watch g_follow;
std::atomic<uint32_t> g_followN{0}, g_foreignN{0};
bool ours(uint64_t th, uint64_t root, int32_t frame, double now) {
    const auto a = threadfollow::ask(g_follow, {g_th, g_root}, g_state.load() == kTick, th, root, frame, now, g_stepAt,
        [](uint64_t r) { return importOf(r, kShared) == g_sh; },
        [] { return ownStack(stackKind()); });
    if (a == threadfollow::kStep) return true;
    g_otherTh = th;
    g_otherN++;
    if (a == threadfollow::kForeign) g_foreignN++;
    if (a != threadfollow::kFollow) return false;
    if (++g_followN <= 5)
        ws::log("native shop: no step on thread %llX for %.0f ms, the story runs on %llX: the page goes on there (tick %u)", ull(g_th), now - g_stepAt, ull(th), g_ticks);
    g_th = th;
    g_follow.clear();
    return true;
}

pagecall::Step g_guest = nullptr;
uint64_t g_guestTh = 0;
bool g_guestDead = false;
pagecall::Look g_look = nullptr;
uint64_t gate() {
    const int32_t fr = g_frame.load(std::memory_order_relaxed);
    const double t = msNow();
    if (fr == g_stepFrame && t - g_stepAt < 100) return 0;
    const uint64_t th = curThread();
    if (!th) return 0;
    uint64_t root = 0;
    uint32_t name = 0;
    if (!fastRead(th + 0x20, &root, 8) || !fastRead(root + 0x10, &name, 4) || name != kHostRoot) return 0;
    const int st = g_state.load();
    if (st == kIdle) {
        if (g_guestTh && th != g_guestTh) return 0;
    } else if (st != kArmed && st != kFind && !ours(th, root, fr, t)) {
        return 0;
    }
    if (const Kind k = stackKind(); !ownStack(k)) {
        static bool told[3] = {};
        if (!told[k]) ws::log(k == stackbase::kFiber ? "native shop: a carrier call came from a mod's fiber: no step there (the next one on the game's stack does it)"
                                               : "native shop: the game's thread block is not readable: no step there");
        told[k] = true;
        ++(k == stackbase::kFiber ? g_fiberN : g_unknownN);
        return 0;
    }
    g_stepFrame = fr;
    g_stepAt = t;
    return th;
}
uint64_t gateGuarded() {
    __try { return gate(); } __except (EXCEPTION_EXECUTE_HANDLER) { return 0; }
}

bool lookGuarded();
bool lookTimed() {
    perf::Scope perfScope(perf::kPageLook);
    return lookGuarded();
}
bool lookGuarded() {
    __try {
        const uint64_t th = curThread();
        return th && g_look && g_look(th);
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}

void guestStep(uint64_t th) {
    __try {
        if (g_guest && !g_guestDead) g_guest(th);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        g_guestDead = true;
        ws::log("page call: FAULT %08lX inside a page's step: no more steps for this page", GetExceptionCode());
    }
}

bool answerCount(void* call) {
    __try {
        return pagecount::answer(call);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        pagecount::g.bad = true, pagecount::g.live = false;
        pagecount::g_busy.clear();
        snprintf(pagecount::g.wrong, sizeof pagecount::g.wrong, "a fault in our code");
        return true;
    }
}

HMODULE carrierBody(void* call) {
    if (answerCount(call)) return nullptr;
    const int st = g_state.load(std::memory_order_relaxed);
    if ((st == kIdle && !g_guest) || st == kFinished) return nullptr;
    const void* f = GetCurrentFiber();
    if (f == g_fiber[0] || f == g_fiber[1]) return nullptr;
    bool expected = false;
    if (!g_inStep.compare_exchange_strong(expected, true)) return nullptr;
    if (st == kIdle && g_look && !lookTimed()) {
        g_inStep = false;
        return nullptr;
    }
    HMODULE held = nullptr;
    keptanswer::Kept answer;
    g_callN++;
    const bool kept = keptanswer::keep(call, &answer);
    if (!kept) g_keepN++;
    if (const uint64_t th = kept ? gateGuarded() : 0) {
        stackbase::Lend lend;
        lendBase(lend);
        GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS, reinterpret_cast<LPCWSTR>(&carrierBody), &held);
        perf::Scope perfScope(st == kIdle ? perf::kGuestStep : perf::kPageStep);
        if (st == kIdle) guestStep(th);
        else stepGuarded(th);
        if (keptanswer::giveBack(answer)) {
            static uint32_t times = 0;
            if (++times == 1) ws::log("native shop: a step of ours wrote over the answer a game script was waiting for (%d cell(s)): put back, from now on without a line", answer.n);
        }
    }
    g_inStep = false;
    return held;
}

void readPlayer() {
    const Ped p = ws::me();
    if (!ws::exists(p)) return;
    const Vector3 c = ENTITY::GET_ENTITY_COORDS(p, FALSE);
    const float h = ENTITY::GET_ENTITY_HEADING(p);
    const std::string w = ws::who(p);
    const floorrule::Floor floor = floorhere::under(p, c, !g_spot && room::inside(), g_spot ? g_place.floor : NAN);
    std::lock_guard<std::mutex> l(g_posLock);
    g_floor = floor;
    g_pos[0] = c.x;
    g_pos[1] = c.y;
    g_pos[2] = c.z;
    g_head = h;
    if (g_spot) g_pos[0] = g_place.x, g_pos[1] = g_place.y, g_head = g_place.heading;
    if (w != "Other") g_male = w == "Jason";
    g_posOk = true;
}

void watchStall() {
    const int st = g_state.load();

    if (const bool up = st == kTick && g_upFlag.load() && !g_closingFlag.load(); g_quiet.tick(GetTickCount64(), up, g_stepAt) && !g_quietTold) {
        g_quietTold = true;
        ws::log("native shop: PAGE UP BUT NO STEP for %llu ms after %u tick(s): refused on a mod's fiber %u, thread block not readable %u, host calls on another thread %u (ours %llX, last %llX)",
                ull(g_quiet.waited), g_ticks, g_fiberN.load(), g_unknownN.load(), g_otherN.load(), ull(g_th), ull(g_otherTh.load()));
        ws::log("native shop:   carrier calls %u (hooks work: PLAYER_PED_ID %s, DOES_ENTITY_EXIST %s), answer not to be kept %u, steps with a lent stack base %u (the game has %llX, real %llX), threads followed %u, calls with another program %u",
                g_callN.load(), overhook::works(g_car[0]) ? "yes" : "no", overhook::works(g_car[1]) ? "yes" : "no", g_keepN.load(), g_lentN.load(), ull(g_baseGame.load()), ull(g_baseHere.load()), g_followN.load(), g_foreignN.load());
    }

    if (const bool up = st == kTick && g_upFlag.load() && !g_closingFlag.load(); g_odd.tick(GetTickCount64(), up && g_oddFor.load() != 0, 0) && !g_oddTold) {
        g_oddTold = true;
        const Snap s = g_seen;
        ws::log("native shop: PAGE UP BUT NOT ANSWERING for %llu ms: %u step(s) in a row with ret %d, FSM state %d, +0x20 %X, +0x40 %d, parts %02X",
                ull(g_odd.waited), g_oddFor.load(), s.ret, s.fsm, s.f20, s.f40, s.set);
    }
    const bool watched = st >= kFind && st <= kTick && !(st == kTick && g_upFlag.load() && !g_closingFlag.load());
    if (!g_stall.tick(GetTickCount64(), watched, g_stepAt)) return;
    bool expected = false;
    if (!g_inStep.compare_exchange_strong(expected, true)) return;
    if (g_state.load() == st && g_stepAt == g_stall.step) {
        ws::log("native shop: STALLED in state %d after %d poll(s), %u tick(s): no step on thread %llX for %llu ms; host calls on another thread: %u (last %llX)",
                st, g_polls, g_ticks, ull(g_th), ull(g_stall.waited), g_otherN.load(), ull(g_otherTh.load()));
        if (st == kTick) keep(-1, true);
        else if (g_preloaded) g_owed = true;
        g_preloaded = false;
        finish(g_pageSeen && st == kTick ? kResOk : kResFailBeforePage, "stalled: given up");
    }
    g_inStep = false;
}
}

void noteFiber() {
    void* f = GetCurrentFiber();
    if (!g_fiber[0]) g_fiber[0] = f;
    else if (!g_fiber[1] && f != g_fiber[0]) g_fiber[1] = f;
}

uint32_t paid() { return g_paid.exchange(0); }
bool busy() { return g_state.load() != kIdle; }

bool openOn(const Goods& goods, const Place* at) {
    auto no = [](const char* why) {
        ws::log("native shop: open refused: %s", why);
        return false;
    };
    if (busy()) return no("already running");
    if (g_guest) return no("another page of ours is at work");
    if (g_vmSuspect) return no("an earlier script call failed (reload the plugin with Insert)");
    if (!g_base) {
        g_base = reinterpret_cast<uint64_t>(getGameBase());
        if (!g_base) return no("no game image");
    }
    auto nt = reinterpret_cast<IMAGE_NT_HEADERS64*>(g_base + reinterpret_cast<IMAGE_DOS_HEADER*>(g_base)->e_lfanew);
    if (getGameVersion() != ws::kGameBuild || nt->OptionalHeader.SizeOfImage < kImageSize) return no("not game build 1.0.2.1");
    const Ped p = ws::me();
    if (!ws::exists(p) || ENTITY::IS_ENTITY_DEAD(p)) return no("no live player ped");
    const std::string w = ws::who(p);
    if (w == "Other") return no("the player is not Jason or Lucia");
    if (PED::IS_PED_IN_ANY_VEHICLE(p, FALSE, FALSE, FALSE)) return no("the player is in a vehicle");
    if (!createHooks()) return no("no carrier native could be hooked (see above)");
    g_frame = vh::invoke<int>(kGetFrameCount);
    g_spot = at != nullptr;
    if (at) g_place = *at;
    readPlayer();
    g_cancel = false;
    g_fallback = false;
    g_stall = {};
    g_quiet = {};
    g_quietTold = false;
    g_odd = {};
    g_oddTold = false;
    g_oddFor = 0;
    g_fiberN = g_unknownN = g_callN = g_keepN = g_lentN = 0;
    g_baseGame = g_baseHere = 0;
    g_otherTh = 0;
    g_otherN = 0;
    g_follow.clear();
    g_followN = g_foreignN = 0;
    g_upFlag = false;
    g_closingFlag = false;
    g_zoomed = false;
    g_zoomReadAt = 0;
    g_zoomWatch = {};
    g_preloaded = false;
    g_styleOff = false;
    g_styleAsked = 0;
    g_makeTries = 0;
    g_stepFrame = -2;
    g_stepAt = 0;
    g_openAt = GetTickCount64();
    g_goods = goods;
    g_state = kArmed;
    if (armHooks(true) == 0) {
        g_state = kIdle;
        return no("no carrier armed");
    }
    pagemarks::on();
    takeoff::pageOpens();
    goalOn();
    ws::detail("native shop: open requested (%s); the chain runs on the story000 host thread from here", w.c_str());
    if (!g_spot) autoadd::checkPage();
    return true;
}

bool open() { return openOn(kWardrobe, nullptr); }
bool open(const Goods& goods, const Place& at) { return openOn(goods, &at); }

void stop() {
    if (!busy()) return;
    ws::log("native shop: stop asked");
    g_cancel = true;
}

bool takeFallback() { return g_fallback.exchange(false); }

void onTurnKey(DWORD vk, bool down) {
    if (uikitKeyDown()) return;
    if (turnkeys::holds(g_turnKeys.left, int(vk))) g_keyA = down;
    else if (turnkeys::holds(g_turnKeys.right, int(vk))) g_keyD = down;
    else if (vk == VK_LEFT) g_arrowL = down;
    else if (vk == VK_RIGHT) g_arrowR = down;
}
bool pageUp() { return g_upFlag.load(); }
bool styleChosen() { return g_ansKit.load(std::memory_order_acquire) != 0; }
bool readsUnworn(uint32_t item) {
    const uint32_t kit = g_ansKit.load(std::memory_order_acquire);
    return kit && item && item == g_ansItem.load() && wornStyle(kit) != g_ansStyle.load();
}
bool closing() { return g_closingFlag.load(); }

void tick() {
    if (g_state.load() == kIdle) {
        if (g_guest && !g_inStep.load()) g_frame = vh::invoke<int>(kGetFrameCount);
        return;
    }
    if (g_inStep.load()) {

        if (g_state.load() == kTick && g_upFlag.load() && !g_closingFlag.load()) {
            askTurnKeyBlock();
            readKeys();
            arrowFiber();
            turnFiber();
            zoomFiber();
        }
        return;
    }
    g_frame = vh::invoke<int>(kGetFrameCount);
    {
        VhPadState pad{};
        bool down = (GetAsyncKeyState(VK_BACK) & 0x8000) || (getPadState(&pad) && (pad.buttons & 0x2000  ));

        if (!down && g_state.load() == kTick && g_upFlag.load())
            for (int p : {0, 2})
                for (uint32_t action : {0x156F7119u, 0x308588E6u})
                    if (std::fabs(vh::invoke<float>(0xACD84A9C13C36472ull, p, action)) > 0.3f) down = true;

        if (!down && cfg::truekeysArrows && (GetAsyncKeyState(VK_LCONTROL) & 0x8000)) down = true;
        if (!down) g_backDownAt = 0;
        else if (!g_backDownAt.load()) g_backDownAt = GetTickCount64();
    }
    if (g_state.load() == kTick && g_upFlag.load() && !g_closingFlag.load()) {
        askTurnKeyBlock();
        camFiber();
        handFiber();
        takeoffall::tick(!g_spot, ws::me());
        savedoutfits::tick(true, ws::me());
        styleKeys();
        countFrame();
        readKeys();
        arrowFiber();
        turnFiber();
        zoomFiber();
    } else {
        takeoffall::tick(false, ws::me());
        savedoutfits::tick(false, ws::me());
        if (cfg::mouseZoom) mousezoom::tick(false);
        g_arrowOn = false;
    }
    if (g_state.load() < kTick) readPlayer(), countKitsHook();
    watchStall();
    int expect = kArmed;
    if (GetTickCount64() - g_openAt > kStartTimeoutMs && g_state.compare_exchange_strong(expect, kFinished)) {
        g_result = kResFailBeforePage;
        ws::log("native shop: END (no page): no story000 host thread call within 15 s (game paused?)");
    }
    if (g_state.load() != kFinished) return;
    countOff();
    armHooks(false);
    g_stylePedOk = false;
    styleEnd("page ended");
    goalOff();
    if (g_result.load() == kResFailBeforePage) g_fallback = true;
    g_state = kIdle;
}

uint64_t scriptThread() {
    if (!g_base) {
        const uint64_t base = reinterpret_cast<uint64_t>(getGameBase());
        if (!base || getGameVersion() != ws::kGameBuild) return 0;
        g_base = base;
    }
    return curThread();
}

void wheelStyle(uint32_t kit, uint32_t style) {
    if (kit == g_wheelKit.load() && style == g_wheelLook.load()) return;
    if (kit && style && (!scriptThread() || !listHookOn())) return;
    g_wheelKit = 0;
    g_wheelLook = style;
    g_wheelKit.store(style ? kit : 0, std::memory_order_release);
}
int wheelStyled() { return g_wheelCount.load(); }
unsigned wheelSaid() { return g_wheelSaid.load(); }
bool wheelStyles(WheelStyle of) {
    const bool on = of && scriptThread() && listHookOn();
    g_wheelOf.store(on ? of : nullptr, std::memory_order_release);
    return on;
}

uint64_t programOf(uint32_t name) {
    perf::Scope perfScope(perf::kScanScripts);
    const uint64_t thread = scriptThread();
    const uint64_t root = thread ? q64(thread + 0x20) : 0;
    if (!root) return 0;
    return q32(root + 0x10) == name ? root : importOf(root, name);
}

void onUnload(bool processExit) {
    if (processExit) return;
    g_wheelKit = 0;
    if (g_listOn) MH_DisableHook(reinterpret_cast<uint8_t*>(g_base + kNatKitStyles));
    if (!g_mhInit) return;
    styleAnswer(nullptr);
    countOff();
    const int st = g_state.load();
    if (st == kTick && g_pageSeen)
        ws::log("native shop: unloaded with the page up: nothing ticks it now (the page and its preview character stay "
                "until the game drops them)");
    if (g_goalId)
        ws::log("native shop: unloaded holding goal context id %d: phone calls stay held", g_goalId);
    g_state = kFinished;
    if (g_data) g_data[kAlive] = 0;
    cashPageDown();
    arrowHookOff();
    overhook::g_keep = overhook::g_keep   || overhook::covered(g_car[0]) || overhook::covered(g_car[1]) || overhook::covered(g_cash) || overhook::covered(g_amount);
    if (overhook::g_keep) {
        for (uint64_t at : {kNatKitStyles, kNatWornStyle}) if (g_styleHooks.load()) MH_DisableHook(reinterpret_cast<uint8_t*>(g_base + at));
        if (g_kitsHook.load() == 1) MH_DisableHook(reinterpret_cast<uint8_t*>(g_base + kNatBodyKits));
    }
    if (overhook::g_keep) {
        armHooks(false);
        g_mhInit = false;
        ws::log("native shop: unload: another mod is hooked on top: our thunks stay and only pass calls on");
        return;
    }
    const MH_STATUS s = MH_Uninitialize();
    g_mhInit = false;
    ws::log("native shop: unload: hooks removed (%s)", MH_StatusToString(s));
}
}

namespace pagecall {
using namespace nativeshop;

const char* refused() {
    if (nativeshop::busy()) return "the wardrobe page is at work";
    if (g_guest) return "another page of ours is at work";
    if (g_vmSuspect) return "an earlier script call failed";
    if (!g_base) g_base = reinterpret_cast<uint64_t>(getGameBase());
    if (!g_base) return "the game is still starting";
    const auto nt = reinterpret_cast<IMAGE_NT_HEADERS64*>(g_base + reinterpret_cast<IMAGE_DOS_HEADER*>(g_base)->e_lfanew);
    if (getGameVersion() != ws::kGameBuild || nt->OptionalHeader.SizeOfImage < kImageSize) return "not game build 1.0.2.1";
    return nullptr;
}
bool arm(Step step, uint64_t onlyThread, Look look) {
    if (const char* why = refused()) return ws::log("page call: not now: %s", why), false;
    if (!createHooks()) return false;
    g_frame = vh::invoke<int>(kGetFrameCount);
    g_stepFrame = -2;
    g_stepAt = 0;
    g_guestTh = onlyThread;
    g_guestDead = false;
    g_look = look;
    g_guest = step;
    if (armHooks(true, false) > 0) return true;
    disarm();
    return false;
}
void disarm() {
    if (!g_guest) return;
    g_guest = nullptr;
    g_look = nullptr;
    g_guestTh = 0;
    armHooks(false);
}
int frame() { return g_frame.load(); }
int frames(uint64_t th, Frame* out, int most) {
    return !ownStack(stackKind()) ? -1 : scriptframes::walk(th, out, most, [](uint64_t p, void* to, size_t n) { return fastRead(p, to, n); });
}
bool inStep() { return g_inStep.load(); }

const char* prepare(uint64_t thread) {
    if (const char* why = threadOk(thread)) return why;
    if (!g_rW) {
        g_rW = typeRecord(g_sh, kTW); g_rC = typeRecord(g_sh, kTC); g_rB = typeRecord(g_sh, kTB);
        g_rList = typeRecord(g_sb, kTList); g_rRun = typeRecord(g_sb, kTRun);
        if (!g_rW || !g_rC || !g_rB || !g_rList || !g_rRun) { g_rW = 0; return "a type record did not check out"; }
    }
    g_guestTh = thread;
    return nullptr;
}
uint64_t shared() { return g_sh; }
uint64_t scriptbase() { return g_sb; }
uint64_t gcCount() { return nativeshop::gcCount(); }
bool call(uint64_t thread, uint64_t program, uint32_t offset, const char* what, const uint64_t* args, uint32_t argc, uint64_t ret[4],
          uint32_t retc, bool quiet) {
    return nativeshop::call(thread, program, offset, what, args, argc, ret, retc, quiet);
}
const char* find(const TypeId& type, Found* out) {
    *out = Found{};
    out->record = typeRecord(g_sh, nativeshop::TypeId{type.index, type.hash, type.name});
    if (!out->record) return "the page's type did not check out";
    std::vector<uint64_t> holders;
    const double t0 = msNow();
    scanHeaps([&](uint64_t obj, uint64_t h) {
        if (h == g_rRun && holders.size() < 256 && std::find(holders.begin(), holders.end(), obj) == holders.end()) holders.push_back(obj);
    });
    int found = 0, others = 0;
    for (const uint64_t r : holders) {
        List L;
        if (readList(r, L)) continue;
        for (int32_t i = 0; i < L.count; ++i) {
            const uint64_t o = f64(L.arr + 0x28 + uint64_t(L.esz) * uint32_t(i)), h = f64(o) & kHeaderMask;
            const bool ours = h == out->record;
            if (!ours && h != g_rW && h != g_rC && h != g_rB) continue;
            const bool runs = static_cast<int32_t>(f32(o + 0x40)) == -2;
            if (runs && !ours) ++others;
            if (!ours || found++) continue;
            out->holder = r;
            out->index = i;
            out->running = runs;
        }
    }
    ws::detail("page call: search %.0f ms: %zu list(s), %d of %s, place %d%s", msNow() - t0, holders.size(), found, type.name, out->index,
            out->running ? ", its page is open" : "");
    if (!found) return "the game has not made this page's controller";
    if (found > 1) return "more than one controller of this kind";
    if (others || out->running) return "a wardrobe, shop or salon page is already open";
    return nullptr;
}
bool moved(const Found& f) { return f.direct && gcCount() != f.gc; }
uint64_t object(const Found& f) {
    if (f.direct) return !moved(f) && nativeshop::f64((nativeshop::f64(f.direct) & kHeaderMask) + 0x10) == f.record ? f.direct : 0;
    if (f.index < 0 || (nativeshop::f64(f.holder) & kHeaderMask) != g_rRun) return 0;
    const uint64_t list = nativeshop::f64(f.holder + 8);
    if ((nativeshop::f64(list) & kHeaderMask) != g_rList) return 0;
    const uint64_t arr = nativeshop::f64(list + 8);
    const uint32_t esz = nativeshop::f32(arr + 0x10);
    if (uint32_t(f.index) >= nativeshop::f32(list + 0x10) || esz < 8 || esz > 64 || (esz & 7)) return 0;
    const uint64_t o = nativeshop::f64(arr + 0x28 + uint64_t(esz) * uint32_t(f.index));
    return o && (nativeshop::f64(o) & kHeaderMask) == f.record ? o : 0;
}
uint64_t f64(uint64_t p) { return nativeshop::f64(p); }
uint32_t f32(uint64_t p) { return nativeshop::f32(p); }
uint8_t f8(uint64_t p) { return nativeshop::f8(p); }
uint64_t typeHash(uint64_t object) { return object ? nativeshop::f64((nativeshop::f64(object) & kHeaderMask) + 0x10) : 0; }

Keys keys() {
    askTurnKeyBlock();
    readKeys();
    arrowFiber();
    return {(g_keyD.load() ? 1 : 0) - (g_keyA.load() ? 1 : 0), g_arrowL.load(), g_arrowR.load(), g_arrowOn.load()};
}
void keysOff() { g_arrowOn = false; }
}
