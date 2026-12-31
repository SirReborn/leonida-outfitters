// WardrobeStudioArchives.dll: Wardrobe Studio's archive part, loaded by the layer from the mods folder at start (larp
// and VIctory load every .dll there), so it needs no particular ViceHook.dll. Moved unchanged in method from the
// Wardrobe Studio fork of ViceHook (src\archives.cpp, MIT, (c) 2026 Ethan Aldrich; see ..\NOTICE.md):
//
// 1. Rebuilt game archives: mods\rpf\<path below the game folder> is opened in place of the game's own file
//    (mods\rpf\data.rpf for <game>\data.rpf). Hooked at ntdll's NtCreateFile / NtOpenFile, so the opens of any layer
//    reach it whatever API the layer serves the title's file calls with. Read-only opens only.
// 2. The game's archive signature check is switched off in memory (a rebuilt archive can't carry Rockstar's
//    signature). Method from vicerpf's mod loader (tools/modloader, MIT, (c) 2026 Ethan Aldrich): the byte pattern and
//    the patch.
// 3. The add-on pack wardrobe000 gets GROUP_STARTUP and GROUP_DEFAULT right before story000's GROUP_DEFAULT, so its
//    item-database files are read in place of story000's (Xbox 1.0.2.1: the group runner at game+0x2756D90).
// 4. Once a wardrobe000 item-database catalog is active, story000's copy of it can't replace it (the game's
//    set-active function at game+0x58A5DF0).
// Nothing happens without files in mods\rpf.
//
// Log: WardrobeStudioArchives.log beside the DLL (new each start). Paths are written relative to the mods folder or
// to the game folder, never in full.
//
// Beside the Wardrobe Studio fork of ViceHook (which does all three itself): serving twice is harmless (the second
// hook sees a path in mods\rpf, not in the game folder), the signature switch is found already off, and the pack
// groups run once: whichever of the two hooks the group runner first finds the other's jump there and stays off.

// 1. Rebuilt game archives: mods\rpf\<path below the game folder> is opened in place of the game's own file
//    (mods\rpf\data.rpf for <game>\data.rpf). Hooked at ntdll's NtCreateFile / NtOpenFile, so the opens of any layer
//    reach it whatever API the layer serves the title's file calls with. Read-only opens only.
// 2. The game's archive signature check is switched off in memory (a rebuilt archive can't carry Rockstar's
//    signature). Method from vicerpf's mod loader (tools/modloader, MIT, (c) 2026 Ethan Aldrich): the byte pattern and
//    the patch.
// 3. The add-on pack wardrobe000 gets GROUP_STARTUP and GROUP_DEFAULT right before story000's GROUP_DEFAULT, so its
//    item-database files are read in place of story000's (Xbox 1.0.2.1: the group runner at game+0x2756D90).
// 4. Once a wardrobe000 item-database catalog is active, story000's copy of it can't replace it (the game's
//    set-active function at game+0x58A5DF0).
// 5. Payouts stay the game's own with two copies of the item files (the award binder at game+0x1EB6880).
// 6. Every unlock gets into the save, also with more than 60,000 entries (the unlock save writer at game+0x2B26290).
// Nothing happens without files in mods\rpf.

#include <windows.h>
#include <winternl.h>
#include <psapi.h>

#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <mutex>
#include <string>
#include <unordered_set>
#include <utility>
#include <vector>

#include "MinHook.h"

#define WSA_VERSION_STRING "1.0.1"

namespace {

std::wstring g_mods;
FILE* g_log;
std::mutex g_logLock;

void logf(const char* fmt, ...) {
    if (!g_log) return;
    char line[1024];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(line, sizeof line, fmt, ap);
    va_end(ap);
    SYSTEMTIME t;
    GetLocalTime(&t);
    std::lock_guard<std::mutex> lock(g_logLock);
    fprintf(g_log, "[%02d:%02d:%02d.%03d] %s\n", t.wHour, t.wMinute, t.wSecond, t.wMilliseconds, line);
    fflush(g_log);
}

std::string utf8(const std::wstring& s) {
    int n = WideCharToMultiByte(CP_UTF8, 0, s.c_str(), -1, nullptr, 0, nullptr, nullptr);
    std::string out(n > 0 ? n - 1 : 0, '\0');
    if (n > 1) WideCharToMultiByte(CP_UTF8, 0, s.c_str(), -1, out.data(), n, nullptr, nullptr);
    return out;
}

std::vector<std::pair<std::wstring, std::wstring>> g_files;
std::vector<std::wstring> g_roots, g_notRoots;
std::unordered_set<std::wstring> g_seen;
std::mutex g_lock;
thread_local bool t_inHook = false;

std::wstring lower(std::wstring s) {
    for (auto& c : s) c = static_cast<wchar_t>(towlower(c));
    return s;
}

void listFiles(const std::wstring& dir, const std::wstring& rel) {
    WIN32_FIND_DATAW fd;
    HANDLE h = FindFirstFileW((dir + rel + L"\\*").c_str(), &fd);
    if (h == INVALID_HANDLE_VALUE) return;
    do {
        std::wstring n = fd.cFileName;
        if (n == L"." || n == L"..") continue;
        std::wstring r = rel + L"\\" + n;
        if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) listFiles(dir, r);
        else g_files.push_back({lower(r), dir + r});
    } while (FindNextFileW(h, &fd));
    FindClose(h);
}

constexpr uint8_t kSigCheck[] = {0x8A, 0x42, 0x08, 0xA8, 0x01, 0x0F, 0x94, 0xC2, 0xE9};
constexpr uint8_t kSigCheckOff[] = {0x8A, 0x42, 0x08, 0xA8, 0x01, 0x30, 0xD2, 0x90, 0xE9};
bool g_patched = false;
uint8_t* g_sigBase = nullptr;

void patchSignatureCheck(uint8_t* base, const char* name) {
    if (g_patched) return;
    __try {
        auto dos = reinterpret_cast<IMAGE_DOS_HEADER*>(base);
        auto nt = reinterpret_cast<IMAGE_NT_HEADERS64*>(base + dos->e_lfanew);
        if (dos->e_magic != IMAGE_DOS_SIGNATURE || nt->Signature != IMAGE_NT_SIGNATURE) return;
        uint8_t* hit = nullptr;
        int hits = 0, off = 0;
        auto sec = IMAGE_FIRST_SECTION(nt);
        for (WORD i = 0; i < nt->FileHeader.NumberOfSections; i++, sec++) {
            if (!(sec->Characteristics & IMAGE_SCN_MEM_EXECUTE)) continue;
            uint8_t* p = base + sec->VirtualAddress;
            size_t n = sec->Misc.VirtualSize;
            for (size_t j = 0; j + sizeof kSigCheck <= n; j++) {
                if (p[j] != 0x8A) continue;
                if (memcmp(p + j, kSigCheck, sizeof kSigCheck) == 0) { hit = p + j; hits++; }
                else if (memcmp(p + j, kSigCheckOff, sizeof kSigCheckOff) == 0) off++;
            }
        }
        if (hits == 0 && off == 1) {
            g_patched = true;
            g_sigBase = base;
            logf("archives: signature check already off in %s (another module switched it off)", name);
            return;
        }
        if (hits != 1) {
            logf("archives: signature switch %s in %s: rebuilt archives will be refused",
                 hits ? "found more than once" : "not found", name);
            return;
        }
        DWORD old;
        if (!VirtualProtect(hit + 5, 3, PAGE_EXECUTE_READWRITE, &old)) {
            logf("archives: signature switch at +0x%llX can't be written (%lu)",
                 static_cast<unsigned long long>(hit - base), GetLastError());
            return;
        }
        static const uint8_t kXorDl[3] = {0x30, 0xD2, 0x90};
        memcpy(hit + 5, kXorDl, 3);
        VirtualProtect(hit + 5, 3, old, &old);
        FlushInstructionCache(GetCurrentProcess(), hit + 5, 3);
        g_patched = true;
        g_sigBase = base;
        logf("archives: signature check off in %s (game+0x%llX)", name, static_cast<unsigned long long>(hit - base));
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        logf("archives: fault while looking for the signature switch in %s", name);
    }
}

using RunGroupFn = bool (*)(uint64_t, uint32_t, uint32_t*);
RunGroupFn g_runGroup;
int g_groupLogs;
bool g_addonRan;
constexpr uint8_t kRunGroupHead[] = {0x56, 0x57, 0x53, 0x48, 0x83, 0xEC, 0x20, 0x48, 0x8B, 0x05};

bool runGroupGuarded(uint64_t mgr, uint32_t pack, uint32_t* group, bool* ok) {
    __try { *ok = g_runGroup(mgr, pack, group); return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}

void logPackState(uint64_t mgr, const char* when) {
    __try {
        uint32_t cnt = *reinterpret_cast<uint32_t*>(mgr + 0xC);
        uint64_t arr = *reinterpret_cast<uint64_t*>(mgr + 0x10);
        for (uint32_t i = 0; i < cnt && i < 64; i++) {
            uint64_t e = arr + i * 0x200ull;
            if (*reinterpret_cast<uint32_t*>(e + 0x140) != 0xCCFC931Au) continue;
            logf("packs: wardrobe000 %s: flags %02X state %u applied %u", when, *reinterpret_cast<uint8_t*>(e + 0x1F8),
                 *reinterpret_cast<uint32_t*>(e + 0x1E0), *reinterpret_cast<uint16_t*>(e + 0x1F0));
            return;
        }
        logf("packs: wardrobe000 %s: not in the pack list", when);
    } __except (EXCEPTION_EXECUTE_HANDLER) { logf("packs: wardrobe000 %s: pack list not readable", when); }
}

bool hkRunGroup(uint64_t mgr, uint32_t pack, uint32_t* group) {
    uint32_t g = group ? *group : 0;
    if (!g_addonRan && pack == 0x5B5EEFFEu && g == 0x22AD50C6u) {
        g_addonRan = true;
        logPackState(mgr, "before");
        uint32_t startup = 0x5BF6578Fu, def = 0x22AD50C6u;
        bool ok = false;
        bool clean = runGroupGuarded(mgr, 0xCCFC931Au, &startup, &ok);
        logf("packs: before story000 GROUP_DEFAULT: ran GROUP_STARTUP on wardrobe000 = %s",
             clean ? (ok ? "pack found" : "pack not found") : "FAULT");
        logPackState(mgr, "after STARTUP");
        ok = false;
        clean = runGroupGuarded(mgr, 0xCCFC931Au, &def, &ok);
        logf("packs: before story000 GROUP_DEFAULT: ran GROUP_DEFAULT on wardrobe000 = %s",
             clean ? (ok ? "pack found" : "pack not found") : "FAULT");
        logPackState(mgr, "after DEFAULT");
    }
    bool r = g_runGroup(mgr, pack, group);
    bool ours = pack == 0xCCFC931Au || pack == 0x5B5EEFFEu;
    if (g_groupLogs < 80 || (ours && g_groupLogs < 400)) {
        g_groupLogs++;
        logf("packs: run group %08X on pack %08X = %d", g, pack, r ? 1 : 0);
    }
    return r;
}

bool g_groupHooked;
void hookRunGroup(uint8_t* base) {
    if (g_groupHooked) return;

    uint8_t* t = base + 0x2756D90;
    __try {
        if (memcmp(t, kRunGroupHead, sizeof kRunGroupHead) != 0) {
            if (base != g_sigBase) return;
            g_groupHooked = true;

            logf(t[0] == 0xE9 ? "packs: group runner already hooked by another module: not hooked"
                              : "packs: group runner bytes differ (another game build?): not hooked");
            return;
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) { return; }
    g_groupHooked = true;
    MH_STATUS st = MH_Initialize();
    if (st != MH_OK && st != MH_ERROR_ALREADY_INITIALIZED) { logf("packs: MinHook did not start"); return; }
    st = MH_CreateHook(t, reinterpret_cast<void*>(&hkRunGroup), reinterpret_cast<void**>(&g_runGroup));
    if (st == MH_OK) st = MH_EnableHook(t);
    logf("packs: group runner hook %s", st == MH_OK ? "on" : MH_StatusToString(st));
}

const uint8_t* jumpGoal(const uint8_t* p) {
    __try {
        if (p[0] == 0xE9) return p + 5 + *reinterpret_cast<const int32_t*>(p + 1);
        if (p[0] == 0xFF && p[1] == 0x25) return *reinterpret_cast<const uint8_t* const*>(p + 6 + *reinterpret_cast<const int32_t*>(p + 2));
        if (p[0] == 0x48 && p[1] == 0xB8 && p[10] == 0xFF && p[11] == 0xE0) return *reinterpret_cast<const uint8_t* const*>(p + 2);
        if (p[0] == 0x49 && p[1] == 0xBB && p[10] == 0x41 && p[11] == 0xFF && p[12] == 0xE3) return *reinterpret_cast<const uint8_t* const*>(p + 2);
    } __except (EXCEPTION_EXECUTE_HANDLER) {}
    return nullptr;
}

std::string moduleAt(const uint8_t* p) {
    HMODULE m = nullptr;
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                            reinterpret_cast<LPCWSTR>(p), &m)) return "memory of no module";
    wchar_t w[MAX_PATH] = L"?";
    GetModuleFileNameW(m, w, MAX_PATH);
    std::wstring n = w;
    const size_t cut = n.find_last_of(L"\\/");
    return utf8(cut == std::wstring::npos ? n : n.substr(cut + 1));
}

void hexOf(const uint8_t* t, char* bytes) {
    __try { for (int i = 0; i < 16; i++) snprintf(bytes + i * 3, 4, "%02X ", t[i]); } __except (EXCEPTION_EXECUTE_HANDLER) {}
}

void sayChanged(const char* what, const uint8_t* t) {
    char bytes[64] = "?";
    hexOf(t, bytes);
    logf("%s: changed by something else, now: %s", what, bytes);
    const uint8_t* to = jumpGoal(t);
    for (int i = 0; to && i < 5; i++) {
        logf("%s:   the jump goes to %s", what, moduleAt(to).c_str());
        to = jumpGoal(to);
    }
}

using SetCatalogFn = bool (*)(uint8_t* slot, uint8_t* load);
SetCatalogFn g_setCatalog;
constexpr uint8_t kSetCatalogHead[] = {0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xEC, 0x20, 0x48, 0x8B, 0x02};

bool hkSetCatalog(uint8_t* slot, uint8_t* load) {
    static constexpr char kOurs[] = "wardrobe000:/data/itemdatabase/", kGame[] = "story000:/data/itemdatabase/";
    const char* active = reinterpret_cast<const char*>(slot + 0x42);
    const char* next = reinterpret_cast<const char*>(load + 0x22);
    bool takeAway = (load[0xC24] & 1) || load[0xC25];
    if (!takeAway && *reinterpret_cast<uint64_t*>(slot + 0xC50) && *reinterpret_cast<uint64_t*>(load) &&
        strncmp(active, kOurs, sizeof kOurs - 1) == 0 && strncmp(next, kGame, sizeof kGame - 1) == 0 &&
        strcmp(active + sizeof kOurs - 1, next + sizeof kGame - 1) == 0) {
        logf("catalogs: kept %s, refused %s", active, next);
        return true;
    }
    return g_setCatalog(slot, load);
}

bool g_catalogHooked;
void hookSetCatalog(uint8_t* base) {
    if (g_catalogHooked) return;
    uint8_t* t = base + 0x58A5DF0;
    __try {
        if (memcmp(t, kSetCatalogHead, sizeof kSetCatalogHead) != 0) {
            if (base != g_sigBase) return;
            g_catalogHooked = true;
            sayChanged("catalogs: set-active", t);
            if (!jumpGoal(t)) { logf("catalogs: set-active: no jump of a known form: not hooked"); return; }
            logf("catalogs: set-active: hooking on top of it");
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) { return; }
    g_catalogHooked = true;
    MH_STATUS st = MH_Initialize();
    if (st != MH_OK && st != MH_ERROR_ALREADY_INITIALIZED) { logf("catalogs: MinHook did not start"); return; }
    st = MH_CreateHook(t, reinterpret_cast<void*>(&hkSetCatalog), reinterpret_cast<void**>(&g_setCatalog));
    if (st == MH_OK) st = MH_EnableHook(t);
    logf("catalogs: set-active hook %s", st == MH_OK ? "on" : MH_StatusToString(st));
}

using BindAwardsFn = void (*)(uint8_t* root);
BindAwardsFn g_bindAwards;
constexpr uint8_t kBindAwardsHead[] = {0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57,
                                       0x55, 0x53, 0x48, 0x81, 0xEC, 0xA8, 0x00, 0x00, 0x00};

int emptyAwardLinks(uint8_t* root) {
    int emptied = 0;
    __try {
        uint8_t* awards = *reinterpret_cast<uint8_t**>(root + 0x18);
        const uint16_t count = *reinterpret_cast<uint16_t*>(root + 0x20);
        for (uint32_t a = 0; awards && a < count; a++) {
            uint8_t* award = awards + a * 0x70;
            uint8_t* rows = *reinterpret_cast<uint8_t**>(award + 0x20);
            const uint16_t n = *reinterpret_cast<uint16_t*>(award + 0x28);
            for (uint32_t i = 0; rows && i < n; i++) {
                uint32_t& links = *reinterpret_cast<uint32_t*>(rows + i * 0x30 + 0x24);
                if (links) { links = 0; emptied++; }
            }
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) { return -1; }
    return emptied;
}

void hkBindAwards(uint8_t* root) {
    const int emptied = root ? emptyAwardLinks(root) : 0;
    g_bindAwards(root);
    if (emptied < 0) logf("payouts: the award lists could not be read");
    else logf("payouts: modifiers linked, %d list(s) emptied first", emptied);
}

bool g_bindHooked;
void hookBindAwards(uint8_t* base) {
    if (g_bindHooked) return;
    uint8_t* t = base + 0x1EB6880;
    __try {
        if (memcmp(t, kBindAwardsHead, sizeof kBindAwardsHead) != 0) {
            if (base != g_sigBase) return;
            g_bindHooked = true;
            logf("payouts: binder bytes differ (another game build or another hook?): not hooked");
            return;
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) { return; }
    g_bindHooked = true;
    MH_STATUS st = MH_Initialize();
    if (st != MH_OK && st != MH_ERROR_ALREADY_INITIALIZED) { logf("payouts: MinHook did not start"); return; }
    st = MH_CreateHook(t, reinterpret_cast<void*>(&hkBindAwards), reinterpret_cast<void**>(&g_bindAwards));
    if (st == MH_OK) st = MH_EnableHook(t);
    logf("payouts: binder hook %s", st == MH_OK ? "on" : MH_StatusToString(st));
}

using SaveUnlocksFn = void (*)(uint8_t* table, uint8_t page, uint8_t* ids, uint8_t* flags);
SaveUnlocksFn g_saveUnlocks;
constexpr uint32_t kUnlockPage = 15000, kUnlockPages = 4;
constexpr uint8_t kSaveUnlocksHead[] = {0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53, 0x31, 0xF6};

int fillUnlockPage(uint8_t* table, uint8_t page, uint8_t* ids, uint8_t* flags) {
    __try {
        const uint32_t size = *reinterpret_cast<uint32_t*>(table);
        uint8_t* e = *reinterpret_cast<uint8_t**>(table + 8);
        const uint32_t from = page * kUnlockPage;
        uint32_t saved = 0, n = 0;
        for (uint32_t i = 0; e && i < size; i++, e += 0x10) {
            const uint32_t id = *reinterpret_cast<uint32_t*>(e);
            if (!id) continue;
            const uint8_t flag = **reinterpret_cast<uint8_t**>(e + 8);
            if (flag & 0x80) continue;
            if (saved >= from && n < kUnlockPage) {
                reinterpret_cast<uint32_t*>(ids)[n] = id;
                flags[n++] = flag;
            }
            saved++;
        }
        *reinterpret_cast<uint32_t*>(ids + kUnlockPage * 4) = n;
        *reinterpret_cast<uint32_t*>(flags + kUnlockPage) = n;
        return static_cast<int>(saved);
    } __except (EXCEPTION_EXECUTE_HANDLER) { return -1; }
}

void hkSaveUnlocks(uint8_t* table, uint8_t page, uint8_t* ids, uint8_t* flags) {
    const int saved = table && ids && flags ? fillUnlockPage(table, page, ids, flags) : -1;
    if (saved < 0) {
        g_saveUnlocks(table, page, ids, flags);
        logf("unlocks: page %u: the table could not be read, saved the game's way", page);
        return;
    }
    static int logs;
    if (page == 0 && logs < 20) {
        logs++;
        logf("unlocks: %d to save, room for %u%s", saved, kUnlockPage * kUnlockPages,
             static_cast<uint32_t>(saved) > kUnlockPage * kUnlockPages ? ": TOO MANY" : "");
    }
}

bool g_unlocksHooked;
void hookSaveUnlocks(uint8_t* base) {
    if (g_unlocksHooked) return;
    uint8_t* t = base + 0x2B26290;
    __try {
        if (memcmp(t, kSaveUnlocksHead, sizeof kSaveUnlocksHead) != 0) {
            if (base != g_sigBase) return;
            g_unlocksHooked = true;
            logf("unlocks: save writer bytes differ (another game build or another hook?): not hooked");
            return;
        }
    } __except (EXCEPTION_EXECUTE_HANDLER) { return; }
    g_unlocksHooked = true;
    MH_STATUS st = MH_Initialize();
    if (st != MH_OK && st != MH_ERROR_ALREADY_INITIALIZED) { logf("unlocks: MinHook did not start"); return; }
    st = MH_CreateHook(t, reinterpret_cast<void*>(&hkSaveUnlocks), reinterpret_cast<void**>(&g_saveUnlocks));
    if (st == MH_OK) st = MH_EnableHook(t);
    logf("unlocks: save writer hook %s", st == MH_OK ? "on" : MH_StatusToString(st));
}

constexpr ULONG kGameImageMin = 64u << 20;

struct LdrNotifyData { ULONG flags; PCUNICODE_STRING fullName; PCUNICODE_STRING baseName; PVOID base; ULONG size; };
using LdrNotify = VOID(CALLBACK*)(ULONG reason, const LdrNotifyData* data, PVOID ctx);
using LdrRegister = NTSTATUS(NTAPI*)(ULONG flags, LdrNotify fn, PVOID ctx, PVOID* cookie);

VOID CALLBACK onDll(ULONG reason, const LdrNotifyData* d, PVOID) {
    if (reason != 1 || !d || d->size < kGameImageMin) return;
    std::string name = utf8(std::wstring(d->baseName->Buffer, d->baseName->Length / sizeof(wchar_t)));
    patchSignatureCheck(static_cast<uint8_t*>(d->base), name.c_str());
    hookRunGroup(static_cast<uint8_t*>(d->base));
    hookSetCatalog(static_cast<uint8_t*>(d->base));
    hookBindAwards(static_cast<uint8_t*>(d->base));
    hookSaveUnlocks(static_cast<uint8_t*>(d->base));
}

void patchLoadedImages() {
    HMODULE mods[1024];
    DWORD need = 0;
    if (!EnumProcessModules(GetCurrentProcess(), mods, sizeof mods, &need)) return;
    for (DWORD i = 0; i < need / sizeof(HMODULE) && i < 1024; i++) {
        MODULEINFO mi{};
        if (!GetModuleInformation(GetCurrentProcess(), mods[i], &mi, sizeof mi) || mi.SizeOfImage < kGameImageMin) continue;
        wchar_t name[MAX_PATH] = L"?";
        GetModuleBaseNameW(GetCurrentProcess(), mods[i], name, MAX_PATH);
        patchSignatureCheck(static_cast<uint8_t*>(mi.lpBaseOfDll), utf8(name).c_str());
        hookRunGroup(static_cast<uint8_t*>(mi.lpBaseOfDll));
        hookSetCatalog(static_cast<uint8_t*>(mi.lpBaseOfDll));
        hookBindAwards(static_cast<uint8_t*>(mi.lpBaseOfDll));
        hookSaveUnlocks(static_cast<uint8_t*>(mi.lpBaseOfDll));
    }
}

using NtCreateFileFn = NTSTATUS(NTAPI*)(PHANDLE, ACCESS_MASK, POBJECT_ATTRIBUTES, PIO_STATUS_BLOCK, PLARGE_INTEGER,
                                        ULONG, ULONG, ULONG, ULONG, PVOID, ULONG);
using NtOpenFileFn = NTSTATUS(NTAPI*)(PHANDLE, ACCESS_MASK, POBJECT_ATTRIBUTES, PIO_STATUS_BLOCK, ULONG, ULONG);
NtCreateFileFn g_ntCreate;
NtOpenFileFn g_ntOpen;

constexpr ACCESS_MASK kWriteish = FILE_WRITE_DATA | FILE_APPEND_DATA | FILE_WRITE_EA | FILE_WRITE_ATTRIBUTES |
                                  DELETE | WRITE_DAC | WRITE_OWNER | GENERIC_WRITE | GENERIC_ALL;

bool isGameRoot(const std::wstring& ntRoot) {
    for (auto& r : g_roots) if (r == ntRoot) return true;
    for (auto& r : g_notRoots) if (r == ntRoot) return false;
    std::wstring w = ntRoot;
    if (w.rfind(L"\\??\\", 0) == 0) w = L"\\\\?\\" + w.substr(4);
    else return false;
    bool yes = GetFileAttributesW((w + L"\\game_scarlett_master.exe").c_str()) != INVALID_FILE_ATTRIBUTES;
    (yes ? g_roots : g_notRoots).push_back(ntRoot);
    if (yes) logf("archives: game folder found (%zu so far)", g_roots.size());
    return yes;
}

std::string shown(const std::wstring& p) {
    for (auto& r : g_roots)
        if (p.size() > r.size() && p.compare(0, r.size(), r) == 0) return "<game>" + utf8(p.substr(r.size()));
    size_t cut = p.find_last_of(L"\\/");
    return utf8(cut == std::wstring::npos ? p : p.substr(cut + 1));
}

const std::wstring* replacementFor(POBJECT_ATTRIBUTES oa, ACCESS_MASK access) {
    if (!oa || !oa->ObjectName || !oa->ObjectName->Buffer || oa->RootDirectory) return nullptr;
    size_t len = oa->ObjectName->Length / sizeof(wchar_t);
    if (len < 5) return nullptr;
    const wchar_t* b = oa->ObjectName->Buffer;
    std::wstring p = lower(std::wstring(b, len));
    bool rpf = p.size() > 4 && p.compare(p.size() - 4, 4, L".rpf") == 0;
    const std::wstring* found = nullptr;
    const std::wstring* foundKey = nullptr;
    std::lock_guard<std::mutex> lock(g_lock);
    if (!(access & kWriteish)) {
        for (auto& f : g_files) {
            const std::wstring& k = f.first;
            if (p.size() > k.size() && p.compare(p.size() - k.size(), k.size(), k) == 0 &&
                isGameRoot(p.substr(0, p.size() - k.size()))) { found = &f.second; foundKey = &f.first; break; }
        }
    }
    if ((rpf || found) && g_seen.size() < 200 && g_seen.insert(p).second) {
        if (found) logf("archives: open %s -> rpf%s (rebuilt copy in the mods folder)", shown(p).c_str(), utf8(*foundKey).c_str());
        else logf("archives: open %s", shown(p).c_str());
    }
    return found;
}

NTSTATUS NTAPI hkNtCreateFile(PHANDLE h, ACCESS_MASK access, POBJECT_ATTRIBUTES oa, PIO_STATUS_BLOCK io,
                              PLARGE_INTEGER alloc, ULONG attrs, ULONG share, ULONG disp, ULONG opts, PVOID ea,
                              ULONG eaLen) {
    if (t_inHook || disp != FILE_OPEN) return g_ntCreate(h, access, oa, io, alloc, attrs, share, disp, opts, ea, eaLen);
    t_inHook = true;
    const std::wstring* mod = replacementFor(oa, access);
    NTSTATUS st;
    if (mod) {
        std::wstring nt = L"\\??\\" + *mod;
        UNICODE_STRING us{static_cast<USHORT>(nt.size() * 2), static_cast<USHORT>(nt.size() * 2), nt.data()};
        OBJECT_ATTRIBUTES o2 = *oa;
        o2.ObjectName = &us;
        st = g_ntCreate(h, access, &o2, io, alloc, attrs, share, disp, opts, ea, eaLen);
        if (st < 0) {
            logf("archives: rebuilt copy did not open (0x%08lX): the game's own file is used", st);
            st = g_ntCreate(h, access, oa, io, alloc, attrs, share, disp, opts, ea, eaLen);
        }
    } else {
        st = g_ntCreate(h, access, oa, io, alloc, attrs, share, disp, opts, ea, eaLen);
    }
    t_inHook = false;
    return st;
}

NTSTATUS NTAPI hkNtOpenFile(PHANDLE h, ACCESS_MASK access, POBJECT_ATTRIBUTES oa, PIO_STATUS_BLOCK io, ULONG share,
                            ULONG opts) {
    if (t_inHook) return g_ntOpen(h, access, oa, io, share, opts);
    t_inHook = true;
    const std::wstring* mod = replacementFor(oa, access);
    NTSTATUS st;
    if (mod) {
        std::wstring nt = L"\\??\\" + *mod;
        UNICODE_STRING us{static_cast<USHORT>(nt.size() * 2), static_cast<USHORT>(nt.size() * 2), nt.data()};
        OBJECT_ATTRIBUTES o2 = *oa;
        o2.ObjectName = &us;
        st = g_ntOpen(h, access, &o2, io, share, opts);
        if (st < 0) {
            logf("archives: rebuilt copy did not open (0x%08lX): the game's own file is used", st);
            st = g_ntOpen(h, access, oa, io, share, opts);
        }
    } else {
        st = g_ntOpen(h, access, oa, io, share, opts);
    }
    t_inHook = false;
    return st;
}

void archivesStart() {
    listFiles(g_mods + L"\\rpf", L"");
    if (g_files.empty()) {
        logf("archives: nothing in rpf, nothing done");
        return;
    }
    for (auto& f : g_files) logf("archives: rebuilt rpf%s", utf8(f.first).c_str());

    if (auto reg = reinterpret_cast<LdrRegister>(GetProcAddress(GetModuleHandleW(L"ntdll.dll"), "LdrRegisterDllNotification"))) {
        static PVOID cookie;
        reg(0, onDll, nullptr, &cookie);
    }
    patchLoadedImages();

    MH_STATUS st = MH_Initialize();
    if (st != MH_OK && st != MH_ERROR_ALREADY_INITIALIZED) { logf("archives: MinHook did not start (%s)", MH_StatusToString(st)); return; }
    HMODULE ntdll = GetModuleHandleW(L"ntdll.dll");
    void* c = GetProcAddress(ntdll, "NtCreateFile");
    void* o = GetProcAddress(ntdll, "NtOpenFile");
    if (!c || !o || MH_CreateHook(c, reinterpret_cast<void*>(&hkNtCreateFile), reinterpret_cast<void**>(&g_ntCreate)) != MH_OK ||
        MH_CreateHook(o, reinterpret_cast<void*>(&hkNtOpenFile), reinterpret_cast<void**>(&g_ntOpen)) != MH_OK ||
        MH_EnableHook(c) != MH_OK || MH_EnableHook(o) != MH_OK) {
        logf("archives: hooking the file opens failed: the game's own archives are used");
        return;
    }
    logf("archives: %zu rebuilt file(s) served from rpf", g_files.size());
}

}

extern "C" __declspec(dllexport) int wsArchivesServing() { return g_ntCreate != nullptr; }

BOOL APIENTRY DllMain(HMODULE module, DWORD reason, LPVOID) {
    if (reason != DLL_PROCESS_ATTACH) return TRUE;
    DisableThreadLibraryCalls(module);

    HMODULE pinned = nullptr;
    GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_PIN | GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,
                       reinterpret_cast<LPCWSTR>(&DllMain), &pinned);
    wchar_t path[MAX_PATH];
    DWORD n = GetModuleFileNameW(module, path, MAX_PATH);
    g_mods.assign(path, n);
    size_t cut = g_mods.find_last_of(L"\\/");
    g_mods.resize(cut == std::wstring::npos ? 0 : cut);
    g_log = _wfsopen((g_mods + L"\\WardrobeStudioArchives.log").c_str(), L"w", _SH_DENYNO);
    logf("WardrobeStudioArchives " WSA_VERSION_STRING);
    archivesStart();
    return TRUE;
}
