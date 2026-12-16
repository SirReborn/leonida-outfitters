// Wardrobe Studio: the "Wardrobe" row of the pause menu on VISE (0-WardrobeStudioRow.asi, VISE's plugins folder).
// VISE makes the rows of its plugins at run time, one under the other after Settings, but only in the game's own list
// of 7 rows. So on VISE the setup leaves the game's pause-menu layout alone and puts this file in instead; our row then
// stands beside the rows of other VISE mods. WardrobeStudio.asi itself is loaded through VISE's ViceHook bridge, which
// has no call for a row with an action of its own; that is all this file is for.
// A pick: on_select passes the click on to the game, which follows the row's own link. In our copy that link is the one
// of Back, so the menu closes. The next ticks wait until the game runs again and signal WardrobeStudio.asi (pauseentry.cpp), which opens the wardrobe.
// VISE's rows are copies of the Settings row, with its icon and its name. Two rows of one name leave the highlight
// standing on one of them, so our copy gets its own name and icon in the layout tree before the game reads it.
// How a copied row has to be treated was learned from ExtendedShops by iMex6K; the code here is our own.
// All rights reserved. VISE SDK header: MIT, vise\.
#include <windows.h>

#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>

#include "minhook/include/MinHook.h"
#include "vise/vise.h"

namespace {
constexpr uint32_t kGameBuild = 1794606036u;        // PE timestamp of GTA VI 1.0.2.1
constexpr uint64_t kPauseWrapper = 0x74F5BB0;       // -> the pause menu's app wrapper
constexpr uint64_t kWrapperVtable = 0x61BC450, kAppVtable = 0x61B2670;
constexpr uint64_t kAppOffset = 0x18;               // the app inside the wrapper
constexpr uint64_t kAppState = 0x22;
constexpr uint8_t kClosed = 1, kOpen = 2;           // 3: closing

const vise_host_api_v1* g_host = nullptr;
std::atomic<bool> g_live{false};     // false after shutdown: the host table is not used any more
std::atomic<uint64_t> g_pickedAt{0};  // time of the pick being served, 0: none
uint64_t g_base = 0;
vise_handle_t g_row{}, g_tick{};

void log(vise_log_level_t level, const char* text) {
    if (!g_live.load()) return;
    char line[256];
    const int n = snprintf(line, sizeof line, "WardrobeStudio row: %s", text);
    if (n > 0) g_host->log(g_host->ctx, level, {line, size_t(n < int(sizeof line) ? n : int(sizeof line) - 1)});
}

// The pause menu's app, null when it is not what this file knows.
uint8_t* pauseApp() {
    __try {
        auto* wrapper = *reinterpret_cast<uint8_t**>(g_base + kPauseWrapper);
        if (!wrapper || *reinterpret_cast<uint64_t*>(wrapper) != g_base + kWrapperVtable) return nullptr;
        auto* app = wrapper + kAppOffset;
        return *reinterpret_cast<uint64_t*>(app) == g_base + kAppVtable ? app : nullptr;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return nullptr; }
}

int appState(const uint8_t* app) {
    __try { return *reinterpret_cast<const volatile uint8_t*>(app + kAppState); }
    __except (EXCEPTION_EXECUTE_HANDLER) { return -1; }
}

HANDLE openSignal() {  // made by WardrobeStudio.asi (pauseentry.cpp) once it runs
    wchar_t name[64];
    swprintf(name, 64, L"Local\\WardrobeStudioPausePick.%lu", GetCurrentProcessId());
    return OpenEventW(EVENT_MODIFY_STATE, FALSE, name);
}

// ---- our copied row in the layout tree ----
// The game turns the parts of a layout into widgets in one function, which calls itself for the lists inside a list.
// VISE hooks it and puts the copies in during the call for the pause list. So at the first call for something inside that
// list the copies are there and the game has not read them yet.
constexpr uint64_t kParse = 0x4062610;  // (parser, element, destination)
using Parse = void (*)(void* parser, void* element, void* destination);
Parse g_parse = nullptr;
// No waiting time here: the hook goes in at the first plugin tick, when the save is already running. The game builds the
// pause menu ONCE, the first time it is opened; a menu built while we wait keeps the Settings icon and name all session.
constexpr uint32_t kTextLeaf = 0x200000;
constexpr int kSettingsAt = 5;        // sixth row; VISE copies it and puts the copies after it, ours first

struct Element {  // 0x60 bytes of a layout element
    const char* name; uint8_t a[0x10]; uint32_t flags, b; uint8_t c[8];
    uint8_t* parent; uint8_t* next; uint8_t d[0x10];
    uint8_t* child; char* text; uint32_t len, room;
};
static_assert(sizeof(Element) == 0x60 && offsetof(Element, flags) == 0x18 && offsetof(Element, parent) == 0x28 &&
              offsetof(Element, child) == 0x48 && offsetof(Element, len) == 0x58);

bool get(const void* from, void* to, size_t n) {  // a wrong address gives false, not a fault
    SIZE_T done = 0;
    return from && ReadProcessMemory(GetCurrentProcess(), from, to, n, &done) && done == n;
}
bool get(const void* at, Element& e) { return get(at, &e, sizeof e); }
bool named(const Element& e, const char* name) {
    char t[32];
    const size_t n = strlen(name) + 1;
    return n <= sizeof t && get(e.name, t, n) && memcmp(t, name, n) == 0;
}
bool says(const Element& e, const char* text) {
    char t[64];
    const size_t n = strlen(text);  // the length may count closing zeros
    if (!(e.flags & kTextLeaf) || e.len < n || e.len >= sizeof t || !get(e.text, t, e.len)) return false;
    return memcmp(t, text, n) == 0 && (e.len == n || t[n] == 0);
}
// The new text must not be longer than the old one: it goes into the same place.
bool rewrite(uint8_t* at, const Element& e, const char* was, const char* now) {
    const size_t o = strlen(was), n = strlen(now);
    if (n > o || !says(e, was)) return false;
    char t[64] = {};
    memcpy(t, now, n);
    const uint32_t len[2] = {uint32_t(n + (e.len - o)), uint32_t(n + (e.len - o))};
    SIZE_T done = 0;
    return WriteProcessMemory(GetCurrentProcess(), e.text, t, e.len, &done) && done == e.len &&
           WriteProcessMemory(GetCurrentProcess(), at + offsetof(Element, len), len, sizeof len, &done) && done == sizeof len;
}
// The copied row's click follows the flow link to_settings. exit_to_game is the pause layout's own link for Back: it closes
// the menu and the game runs on. It is one letter longer, so the game's own code makes the room (the text belongs to it).
constexpr uint64_t kGrowText = 0x5F02860;  // (text pointer + length + room, new room, bytes to keep)
constexpr uint8_t kGrowTextBytes[] = {0x41, 0x56, 0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xEC, 0x20, 0x48, 0x8B, 0x19, 0x44, 0x89, 0xC5,
                                      0x89, 0xD7, 0x48, 0x89, 0xCE, 0x85, 0xD2, 0x74, 0x27, 0x48, 0x63, 0xD7, 0xB9, 0x10, 0x00, 0x00};
using GrowText = void (*)(void* text, uint32_t room, uint32_t keep);
constexpr char kSettingsLink[] = "to_settings", kCloseLink[] = "exit_to_game";

bool relink(uint8_t* at, const Element& e) {
    if (!says(e, kSettingsLink)) return false;
    const uint32_t len = uint32_t(sizeof kCloseLink - 1 + (e.len - (sizeof kSettingsLink - 1)));
    char t[64] = {};
    if (len > sizeof t) return false;
    memcpy(t, kCloseLink, sizeof kCloseLink - 1);
    __try {
        auto* own = reinterpret_cast<Element*>(at);
        if (own->room < len) {
            const auto fn = g_base + kGrowText;
            if (memcmp(reinterpret_cast<const void*>(fn), kGrowTextBytes, sizeof kGrowTextBytes) != 0) return false;
            reinterpret_cast<GrowText>(fn)(&own->text, len, own->len);
            if (!own->text || own->room < len) return false;
        }
        memcpy(own->text, t, len);
        own->len = len;
        return true;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
void setLink(uint8_t* at, int depth, int& budget, int& changed) {
    Element e;
    for (int n = 0; at && n < 64 && --budget > 0 && get(at, e); at = e.next, n++) {
        if (e.flags & kTextLeaf) {
            if (named(e, "Link")) changed += relink(at, e);
        } else if (depth < 10) {
            setLink(e.child, depth + 1, budget, changed);
        }
    }
}
std::atomic<int> g_closes{0};  // 1: a click on our row closes the menu by itself. -1: one copy did not take the link

uint8_t* nameOf(const Element& row, Element& out) {
    int n = 0;
    for (uint8_t* c = row.child; c && n < 32 && get(c, out); c = out.next, n++)
        if ((out.flags & kTextLeaf) && named(out, "Name")) return c;
    return nullptr;
}
void setIcons(uint8_t* at, int depth, int& budget, int& changed) {
    Element e;
    for (int n = 0; at && n < 64 && --budget > 0 && get(at, e); at = e.next, n++) {
        if (e.flags & kTextLeaf) {
            if (named(e, "Texture")) changed += rewrite(at, e, "index_settings", "index_retail") || rewrite(at, e, "index_settings_focus", "index_retail_focus");
        } else if (depth < 10) {
            setIcons(e.child, depth + 1, budget, changed);
        }
    }
}
constexpr char kSettingsName[] = "PREFAB_List_Item_Settings", kOurName[] = "PREFAB_List_Item_Wardrobe";

void dress(uint8_t* at) {
    Element e;
    for (int up = 0; up < 10 && get(at, e); at = e.parent, up++) {
        if (!named(e, "Children")) continue;
        uint8_t* row = e.child;
        Element r, name;
        int i = 0;
        for (; row && i < kSettingsAt && get(row, r); i++) row = r.next;
        if (!row || i != kSettingsAt || !get(row, r) || !nameOf(r, name) || !says(name, kSettingsName)) continue;
        // A second row of that name right after it is VISE's first copy: ours. Once it has our name nothing is done.
        Element ours;
        uint8_t* leaf = nullptr;
        if (!r.next || !get(r.next, ours) || !(leaf = nameOf(ours, name)) || !says(name, kSettingsName)) return;
        const bool renamed = rewrite(leaf, name, kSettingsName, kOurName);
        int budget = 1500, icons = 0;
        setIcons(ours.child, 0, budget, icons);
        int links = 0;
        budget = 1500;
        setLink(ours.child, 0, budget, links);
        if (links != 1) g_closes = -1;
        else if (!g_closes.load()) g_closes = 1;
        static std::atomic<int> told{0};
        if (told++ < 10) {
            char t[96];
            snprintf(t, sizeof t, "own name %s, %d icons set, click %s", renamed ? "given" : "NOT given", icons,
                     links == 1 ? "closes the menu" : "does NOT close the menu");
            log(renamed && icons && links == 1 ? VISE_LOG_INFO : VISE_LOG_WARN, t);
        }
        return;
    }
}

void onParse(void* parser, void* element, void* destination) {
    if (element && g_live.load(std::memory_order_relaxed)) dress(static_cast<uint8_t*>(element));
    g_parse(parser, element, destination);
}

// VISE only takes the function while nobody else has, so we wait for its jump and go on top.
void hookParser() {
    static bool tried = false;
    if (tried) return;
    auto* fn = reinterpret_cast<uint8_t*>(g_base + kParse);
    if (fn[0] != 0xE9 && !(fn[0] == 0xFF && fn[1] == 0x25)) return;
    tried = true;
    HMODULE self = nullptr;  // the hook stays until the game ends, so this file does too
    GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN, reinterpret_cast<LPCWSTR>(&onParse), &self);
    MH_STATUS st = self ? MH_Initialize() : MH_UNKNOWN;
    if (st == MH_OK) st = MH_CreateHook(fn, reinterpret_cast<void*>(&onParse), reinterpret_cast<void**>(&g_parse));
    if (st == MH_OK) st = MH_EnableHook(fn);
    log(st == MH_OK ? VISE_LOG_INFO : VISE_LOG_WARN, st == MH_OK ? "own icon and name: on" : "own icon and name: NOT on, it looks like Settings");
}

// ---- a pick ----
constexpr uint64_t kPauseFlags = 0x720E1FEEB8C2F549;      // MISC::_GET_PAUSE_STATE_FLAGS() -> int, above 0 while paused

bool native(uint64_t hash, int32_t* result = nullptr) {
    vise_native_ctx_v1 c{};
    c.size = sizeof c;
    if (g_host->invoke_native(g_host->ctx, hash, &c) != VISE_OK) return false;
    if (result) *result = int32_t(c.returns[0]);
    return true;
}

// On the thread VISE runs plugin ticks on, where natives work. These ticks STAND STILL while the pause menu is open, so
// nothing here can close it; the row's own link does that (relink). Here we only wait for the game to run again.
void VISE_CALL tick(void*, double) {
    if (!g_live.load()) return;
    hookParser();
    const uint64_t at = g_pickedAt.load();
    if (!at) return;
    const uint64_t waited = GetTickCount64() - at;
    char t[128];
    int32_t paused = 1;
    if (native(kPauseFlags, &paused) && paused <= 0) {
        if (HANDLE signal = openSignal()) {
            SetEvent(signal);
            CloseHandle(signal);
            snprintf(t, sizeof t, "picked: pause menu closed after %llu ms, wardrobe asked for", static_cast<unsigned long long>(waited));
            log(VISE_LOG_INFO, t);
        }
        g_pickedAt = 0;
    } else if (waited > 30000) {
        log(VISE_LOG_WARN, "the pause menu did not close: pick dropped");
        g_pickedAt = 0;
    }
}

int32_t VISE_CALL onSelect(void*, vise_handle_t) {
    // VISE can report an Accept in a shop's menu as a pick of a pause row: with the pause menu closed it is not ours.
    const uint8_t* app = pauseApp();
    if (app && appState(app) == kClosed) {
        log(VISE_LOG_INFO, "a pick while the pause menu is closed: not ours");
        return 0;
    }
    // 0 lets the game follow the row's link, which closes the menu. Without that link it would open Settings: then 1.
    const int32_t answer = g_closes.load() == 1 ? 0 : 1;
    if (g_pickedAt.load()) return answer;  // a pick is being served
    HANDLE signal = openSignal();
    if (!signal) {
        log(VISE_LOG_WARN, "picked, but WardrobeStudio.asi is not running or is an older version: nothing opened");
        return 1;
    }
    CloseHandle(signal);
    if (answer) log(VISE_LOG_WARN, "picked: the wardrobe opens when you close the pause menu");
    g_pickedAt = GetTickCount64();
    return answer;
}

bool isFile(const std::wstring& path) {
    const DWORD a = GetFileAttributesW(path.c_str());
    return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY);
}
std::wstring up(const std::wstring& path) {
    const size_t i = path.find_last_of(L"\\/");
    return i == std::wstring::npos ? L"" : path.substr(0, i);
}

// True when WardrobeStudio.asi is there for VISE to load: beside this file, or in the mods folder that goes with it
// (VODKA: <layer>\plugins + <layer>\mods; LarpCity: <layer>\bin\plugins + <layer>\mods or <layer>\bin\mods).
bool pluginThere() {
    HMODULE self = nullptr;
    GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                       reinterpret_cast<LPCWSTR>(&onSelect), &self);
    std::wstring path(32768, L'\0');
    path.resize(GetModuleFileNameW(self, path.data(), DWORD(path.size())));
    std::wstring dir = up(path);
    const std::wstring hot = L"\\.vise-hot";  // VISE runs a copy from plugins\.vise-hot
    if (dir.size() > hot.size() && _wcsicmp(dir.c_str() + dir.size() - hot.size(), hot.c_str()) == 0) dir = up(dir);
    const std::wstring one = up(dir), two = up(one);
    return isFile(dir + L"\\WardrobeStudio.asi") || isFile(one + L"\\mods\\WardrobeStudio.asi") ||
           isFile(two + L"\\mods\\WardrobeStudio.asi");
}

constexpr vise_str_view_t view(const char* s, size_t n) { return {s, n}; }
#define VIEW(s) view(s, sizeof(s) - 1)
}  // namespace

VISE_PLUGIN_ENTRY(const vise_host_api_v1* host, vise_plugin_info_v1* info) {
    if (!host || !info) return VISE_ERR_INVALID_ARG;
    // ABI 1.6 = VISE 0.5.2, the first one without the start crash of registered rows. Only the calls up to the row ones
    // are used, so the table of any later 1.x is fine too.
    if (host->abi_major != VISE_ABI_MAJOR || host->abi_minor < 6 || host->size < offsetof(vise_host_api_v1, set_pause_page_active))
        return VISE_ERR_ABI_MISMATCH;
    *info = {};
    info->size = sizeof *info;
    info->abi_major = VISE_ABI_MAJOR;
    info->abi_minor = 6;
    info->name = VIEW("Wardrobe Studio pause row");
    info->version = VIEW("2.2");
    info->author = VIEW("the Wardrobe Studio authors");
    g_host = host;
    g_live = true;

    vise_target_image_info_v1 image{};
    image.size = sizeof image;
    int32_t there = 0;
    if (host->target_image(host->ctx, &image) != VISE_OK || image.coff_timestamp != kGameBuild || !image.base_address) {
        log(VISE_LOG_WARN, "not GTA VI 1.0.2.1: no Wardrobe row");
    } else if (host->query_capability(host->ctx, VIEW("pause_menu"), &there) != VISE_OK || !there) {
        log(VISE_LOG_WARN, "this VISE cannot add pause-menu rows here: no Wardrobe row");
    } else if (!pluginThere()) {
        log(VISE_LOG_WARN, "WardrobeStudio.asi not found: no Wardrobe row");
    } else {
        g_base = image.base_address;
        vise_pause_entry_desc_v1 row{};
        row.size = sizeof row;
        row.label = VIEW("Wardrobe");
        row.on_select = onSelect;
        const vise_status_t s = host->register_pause_entry(host->ctx, &row, &g_row);
        if (s == VISE_OK && host->register_tick(host->ctx, tick, nullptr, &g_tick) != VISE_OK) {
            host->unregister_pause_entry(host->ctx, g_row);  // without the tick a pick could not be served
            g_row = {};
            log(VISE_LOG_WARN, "VISE gave no tick: no Wardrobe row");
        } else if (s == VISE_OK) log(VISE_LOG_INFO, "asked for");
        else { char t[96]; snprintf(t, sizeof t, "VISE refused the row (%s)", vise_status_name(s)); log(VISE_LOG_WARN, t); }
    }
    return VISE_OK;
}

VISE_PLUGIN_SHUTDOWN(const vise_host_api_v1* host) {
    g_live = false;  // the parser hook stays (another mod may be on top of it) and only passes calls on
    if (g_tick.id) host->unregister_tick(host->ctx, g_tick);
    if (g_row.id) host->unregister_pause_entry(host->ctx, g_row);
    g_tick = g_row = {};
    g_pickedAt = 0;
}
