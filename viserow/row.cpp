// Wardrobe Studio: the "Wardrobe" row of the pause menu on VISE (0-WardrobeStudioRow.asi, VISE's plugins folder).
// VISE makes the rows of its plugins at run time, one under the other after Settings, but only in the game's own list
// of 7 rows. So on VISE the setup leaves the game's pause-menu layout alone and puts this file in instead; our row then
// stands beside the rows of other VISE mods. WardrobeStudio.asi itself is loaded through VISE's ViceHook bridge, which
// has no call for a row with an action of its own; that is all this file is for.
// A pick: on_select passes the click on to the game, which follows the row's own link. In our copy that link is the one
// of Back, so the menu closes. The next ticks wait until the game runs again and signal WardrobeStudio.asi (pauseentry.cpp), which opens the wardrobe.
// VISE's rows are copies of the Settings row, with its icon and its name. Two rows of one name leave the highlight
// standing on one of them, so our copy gets its own name and icon in the layout tree before the game reads it.
// When another mod holds a game function VISE needs, VISE makes no pause rows at all, for nobody. Then this file puts the
// row in by itself (insertOwn): no other VISE mod has a row then, so there is nothing to stand in the way of.
// VISE from ABI 1.9 on (0.9.0, 0.9.1) does not let a click on a plugin's row reach the game: 0.9.0 loses it, 0.9.1 tells
// us and then drops it, whatever we answer. There our copy also gets the click event of the own row, so the row opens the
// wardrobe by itself, and we run the game's click code for it after VISE is done (onRoute). Older VISE: nothing changed.
// VISE from 0.9.8 on puts the rows of its plugins in a list of their own behind one row, "VISE Plugins", unless a plugin asks
// for the top level. We ask: the steps above need a row of our own. Older VISE refuses the flag and gets the row without it.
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

// Any new text, also a longer one.
bool setText(uint8_t* at, const Element& e, const char* was, const char* now) {
    if (!says(e, was)) return false;
    const uint32_t len = uint32_t(strlen(now) + (e.len - strlen(was)));
    char t[64] = {};
    if (len >= sizeof t) return false;
    memcpy(t, now, strlen(now));
    __try {
        auto* own = reinterpret_cast<Element*>(at);
        if (own->room < len + 1) {  // one more for a closing zero the length may not count
            const auto fn = g_base + kGrowText;
            if (memcmp(reinterpret_cast<const void*>(fn), kGrowTextBytes, sizeof kGrowTextBytes) != 0) return false;
            reinterpret_cast<GrowText>(fn)(&own->text, len + 1, own->len);
            if (!own->text || own->room < len + 1) return false;
        }
        memcpy(own->text, t, len + 1);
        own->len = len;
        return true;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
bool relink(uint8_t* at, const Element& e) { return setText(at, e, kSettingsLink, kCloseLink); }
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

// The name of VISE's copy into was: the Settings name, or (from 0.9.1 on) that name with the row's number, 8 hex digits,
// written over its first letters.
bool copyName(const Element& e, char (&was)[sizeof kSettingsName]) {
    memcpy(was, kSettingsName, sizeof was);
    if (says(e, was)) return true;
    if (!(e.flags & kTextLeaf) || e.len < sizeof was - 1 || !get(e.text, was, sizeof was - 1)) return false;
    was[sizeof was - 1] = 0;
    for (int i = 0; i < 8; i++)
        if (!(was[i] >= '0' && was[i] <= '9') && !(was[i] >= 'A' && was[i] <= 'F')) return false;
    return memcmp(was + 8, kSettingsName + 8, sizeof was - 9) == 0 && says(e, was);
}
bool g_eatsClicks = false;          // VISE with ABI 1.9 or newer, see the top
std::atomic<int> g_event{0};        // 1: our row has its own click event. -1: one copy did not take it
const char* addEvent(uint8_t* parts);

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
        char was[sizeof kSettingsName];
        if (!r.next || !get(r.next, ours) || !(leaf = nameOf(ours, name)) || !copyName(name, was)) return;
        const bool renamed = rewrite(leaf, name, was, kOurName);
        int budget = 1500, icons = 0;
        setIcons(ours.child, 0, budget, icons);
        const char* noEvent = g_eatsClicks ? addEvent(ours.child) : nullptr;  // before the link: it finds the click by the old one
        if (noEvent) g_event = -1;
        else if (g_eatsClicks && !g_event.load()) g_event = 1;
        int links = 0;
        budget = 1500;
        setLink(ours.child, 0, budget, links);
        if (links != 1) g_closes = -1;
        else if (!g_closes.load()) g_closes = 1;
        static std::atomic<int> told{0};
        if (told++ < 10) {
            char t[160];
            snprintf(t, sizeof t, "own name %s, %d icons set, click %s%s%s%s", renamed ? "given" : "NOT given", icons,
                     links == 1 ? "closes the menu" : "does NOT close the menu", !g_eatsClicks ? "" : noEvent ? ", own event NOT in (" : ", own event in",
                     noEvent ? noEvent : "", noEvent ? ")" : "");
            log(renamed && icons && links == 1 && !noEvent ? VISE_LOG_INFO : VISE_LOG_WARN, t);
        }
        return;
    }
}

// ---- the row without VISE's help ----
// The same steps VISE takes (copy the Settings row, put the copy after it, when the game is about to read the list), with
// the game's own functions. Nobody calls us for a click on it, so the row says it itself: a script event on channel
// WARDROBE, which WardrobeStudio.asi listens to (pauseentry.cpp). It ends up as the row of setup\tools\psinw\pause_rows.py.
constexpr uint64_t kCopy = 0x40786E0;       // (element) -> copy with everything inside it
constexpr uint64_t kInsertAfter = 0x4FB59E0;  // (element, the one before it)
constexpr uint64_t kSetName = 0x4FB5B70;    // (element, name, true: the element keeps a copy of the name)
constexpr uint8_t kCopyBytes[] = {0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x83, 0xEC, 0x20, 0x48, 0x89, 0xCF, 0xB9, 0x68, 0x00, 0x00, 0x00};
constexpr uint8_t kInsertBytes[] = {0x56, 0x57, 0x48, 0x83, 0xEC, 0x28, 0x48, 0x39, 0xCA, 0x74, 0x38, 0x48, 0x89, 0xD6, 0x48, 0x89, 0xCF};
constexpr uint8_t kSetNameBytes[] = {0x56, 0x57, 0x53, 0x48, 0x83, 0xEC, 0x20, 0xF6, 0x41, 0x1A, 0x02, 0x48, 0x89, 0xD7, 0x48, 0x89, 0xCE, 0x75, 0x4B};
constexpr uint8_t kParseBytes[] = {0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xEC, 0xA8, 0x00, 0x00, 0x00};
bool g_own = false;                 // set once at the start: VISE makes no rows here
std::atomic<bool> g_ownOff{false};  // it did not work once: not tried again

template <size_t N> bool isCode(uint64_t rva, const uint8_t (&want)[N]) {
    uint8_t is[N];
    return get(reinterpret_cast<const void*>(g_base + rva), is, N) && memcmp(is, want, N) == 0;
}
uint8_t* childNamed(const Element& e, const char* name, Element& out) {
    if (e.flags & kTextLeaf) return nullptr;
    int n = 0;
    for (uint8_t* c = e.child; c && n < 32 && get(c, out); c = out.next, n++)
        if (named(out, name)) return c;
    return nullptr;
}
// The part of the row that opens Settings on a click. The row has a second, switched off one for Back: not that.
uint8_t* findClick(uint8_t* at, int depth, int& budget, Element& out) {
    Element flow, link;
    for (int n = 0; at && n < 64 && --budget > 0 && get(at, out); n++) {
        uint8_t* const next = out.next;
        uint8_t* const child = out.flags & kTextLeaf ? nullptr : out.child;
        if (childNamed(out, "FlowOp", flow) && childNamed(flow, "Link", link) && says(link, kSettingsLink)) return at;
        if (child && depth < 10)
            if (uint8_t* hit = findClick(child, depth + 1, budget, out)) return hit;
        at = next;
    }
    return nullptr;
}
uint8_t* findLabel(uint8_t* at, int depth, int& budget, Element& out) {
    for (int n = 0; at && n < 64 && --budget > 0 && get(at, out); n++) {
        uint8_t* const next = out.next;
        if (out.flags & kTextLeaf) {
            if (named(out, "Text") && says(out, "PM_INDX_SET")) return at;
        } else if (depth < 10) {
            if (uint8_t* hit = findLabel(out.child, depth + 1, budget, out)) return hit;
        }
        at = next;
    }
    return nullptr;
}
bool knownCode() { return isCode(kCopy, kCopyBytes) && isCode(kInsertAfter, kInsertBytes) && isCode(kSetName, kSetNameBytes); }
uint8_t* copy(uint8_t* e) { return reinterpret_cast<uint8_t* (*)(void*)>(g_base + kCopy)(e); }
void insertAfter(uint8_t* e, uint8_t* before) { reinterpret_cast<void (*)(void*, void*)>(g_base + kInsertAfter)(e, before); }
void setName(uint8_t* e, const char* name) { reinterpret_cast<void (*)(void*, const char*, bool)>(g_base + kSetName)(e, name, true); }

// A click on the row (parts: its first child) sends OPEN on channel WARDROBE. Null when that is in, else what went wrong.
// The channel's name comes last: until then the click sends nothing.
const char* makeEvent(uint8_t* parts) {
    int budget = 1500;
    Element e, op, click, param;
    if (!findClick(parts, 0, budget, click) || !childNamed(click, "ScriptEventOp", op) || childNamed(op, "HashParameter", e)) return "event";
    uint8_t* const channel = childNamed(op, "EventChannel", e);
    if (!channel || !says(e, "0")) return "channel";
    uint8_t* const open = copy(channel);
    if (!open || !get(open, param) || !setText(open, param, "0", "OPEN")) return "parameter";
    setName(open, "HashParameter");
    insertAfter(open, channel);
    return setText(channel, e, "0", "WARDROBE") ? nullptr : "channel text";
}
const char* addEvent(uint8_t* parts) {
    if (!knownCode()) return "game functions changed";
    __try { return makeEvent(parts); } __except (EXCEPTION_EXECUTE_HANDLER) { return "fault"; }
}

// Null when the row is in, else what went wrong. The copy joins the list last, so a half-made one is never seen.
const char* makeOwn(uint8_t* settings) {
    __try {
        uint8_t* const row = copy(settings);
        Element r, e;
        if (!row || !get(row, r)) return "no copy";
        uint8_t* at = nameOf(r, e);
        if (!at || !setText(at, e, kSettingsName, kOurName)) return "name";
        int budget = 1500, icons = 0;
        setIcons(r.child, 0, budget, icons);
        if (icons != 2) return "icon";
        budget = 1500;
        at = findLabel(r.child, 0, budget, e);
        if (!at || !setText(at, e, "PM_INDX_SET", "Wardrobe Studio")) return "label";
        setName(at, "RawText");  // the words themselves, not the name of a game text
        if (const char* bad = makeEvent(r.child)) return bad;
        int links = 0;
        budget = 1500;
        setLink(r.child, 0, budget, links);
        if (links != 1) return "link";
        insertAfter(row, settings);
        return nullptr;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return "fault"; }
}
void insertOwn(uint8_t* at) {
    Element list, r, name;
    if (g_ownOff.load() || !get(at, list) || (list.flags & kTextLeaf) || !named(list, "Children")) return;
    uint8_t *settings = nullptr, *row = list.child;
    int i = 0;
    for (; row && i < 40 && get(row, r); row = r.next, i++) {
        if (!nameOf(r, name)) continue;
        if (says(name, kOurName)) return;  // there already: ours, or the one in the layout file of an older setup
        if (i == kSettingsAt && says(name, kSettingsName)) settings = row;
        if (i == kSettingsAt && !settings) return;
    }
    if (!settings || i < kSettingsAt + 2) return;  // the game's list has its hidden panel after Settings
    const char* bad = knownCode() ? makeOwn(settings) : "game functions changed";
    if (bad) g_ownOff = true;
    char t[128];
    if (bad) snprintf(t, sizeof t, "own row NOT made (%s): no Wardrobe row", bad);
    else snprintf(t, sizeof t, "own row made, %d entries in the list before it", i);
    static std::atomic<int> told{0};
    if (bad || told++ < 10) log(bad ? VISE_LOG_WARN : VISE_LOG_INFO, t);
}

void onParse(void* parser, void* element, void* destination) {
    if (element && g_live.load(std::memory_order_relaxed)) {
        if (g_own) insertOwn(static_cast<uint8_t*>(element));
        else dress(static_cast<uint8_t*>(element));
    }
    g_parse(parser, element, destination);
}

// VISE only takes the function while nobody else has, so we wait for its jump and go on top.
void hookParser() {
    static bool tried = false;
    if (tried) return;
    auto* fn = reinterpret_cast<uint8_t*>(g_base + kParse);
    const bool jumped = fn[0] == 0xE9 || (fn[0] == 0xFF && fn[1] == 0x25);
    if (!jumped && !g_own) return;
    tried = true;
    if (!jumped && !isCode(kParse, kParseBytes)) {
        log(VISE_LOG_WARN, "the game's layout function is not the one we know: no Wardrobe row");
        return;
    }
    HMODULE self = nullptr;  // the hook stays until the game ends, so this file does too
    GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN, reinterpret_cast<LPCWSTR>(&onParse), &self);
    MH_STATUS st = self ? MH_Initialize() : MH_UNKNOWN;
    if (st == MH_OK) st = MH_CreateHook(fn, reinterpret_cast<void*>(&onParse), reinterpret_cast<void**>(&g_parse));
    if (st == MH_OK) st = MH_EnableHook(fn);
    if (g_own) log(st == MH_OK ? VISE_LOG_INFO : VISE_LOG_WARN, st == MH_OK ? "own row: waiting for the pause menu" : "own row: no hook, no Wardrobe row");
    else log(st == MH_OK ? VISE_LOG_INFO : VISE_LOG_WARN, st == MH_OK ? "own icon and name: on" : "own icon and name: NOT on, it looks like Settings");
}

// ---- the click on a VISE that drops it ----
// The game gives an input event to the screen part it is for in one function; VISE hooks it and answers for a plugin's row
// instead of the game. We go on top of VISE's jump. When onSelect has said that the click is ours and VISE is done with it,
// we run the game's own function, past VISE: it follows the link and sends the event of the row, as for any other row.
constexpr uint64_t kRoute = 0x22BEE30;  // (router, event) -> int, 1: used up
constexpr uint8_t kRouteStart[] = {0x56, 0x57, 0x53, 0x48, 0x83, 0xEC, 0x30};  // VISE's jump stands on these
constexpr uint8_t kRouteRest[] = {0x48, 0x89, 0xCF, 0x48, 0x89, 0xD6, 0x8B, 0x49, 0x1C, 0x48, 0x8B, 0x57, 0x20, 0x49, 0x89, 0xF0, 0xE8};
using Route = int (*)(void* router, void* event);
Route g_route = nullptr, g_gameRoute = nullptr;
std::atomic<bool> g_routeOn{false};
std::atomic<DWORD> g_clickOn{0};  // the thread onSelect took our click on, 0: none

int onRoute(void* router, void* event) {
    const DWORD here = GetCurrentThreadId();
    if (g_clickOn.load() == here) g_clickOn = 0;  // nothing left over from before
    const int used = g_route(router, event);
    if (g_clickOn.load() != here) return used;
    g_clickOn = 0;
    return g_gameRoute(router, event);
}
void hookRoute() {
    static bool tried = false;
    if (tried || !g_eatsClicks || !g_parse) return;  // after the parser's hook: MinHook is up and this file is pinned
    auto* fn = reinterpret_cast<uint8_t*>(g_base + kRoute);
    if (fn[0] != 0xE9 && !(fn[0] == 0xFF && fn[1] == 0x25)) return;  // VISE is not there yet
    tried = true;
    bool ok = isCode(kRoute + sizeof kRouteStart, kRouteRest);
    if (ok) {  // the game's function without VISE's jump: its first instructions, then on into the rest of it
        auto* p = static_cast<uint8_t*>(VirtualAlloc(nullptr, 64, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE));
        DWORD old = 0;
        if (p) {
            const uint8_t go[6] = {0xFF, 0x25};
            const uint8_t* const rest = fn + sizeof kRouteStart;
            memcpy(p, kRouteStart, sizeof kRouteStart);
            memcpy(p + sizeof kRouteStart, go, sizeof go);
            memcpy(p + sizeof kRouteStart + sizeof go, &rest, sizeof rest);
        }
        ok = p && VirtualProtect(p, 64, PAGE_EXECUTE_READ, &old) && FlushInstructionCache(GetCurrentProcess(), p, 64);
        g_gameRoute = reinterpret_cast<Route>(p);
    }
    ok = ok && MH_CreateHook(fn, reinterpret_cast<void*>(&onRoute), reinterpret_cast<void**>(&g_route)) == MH_OK && MH_EnableHook(fn) == MH_OK;
    g_routeOn = ok;
    log(ok ? VISE_LOG_INFO : VISE_LOG_WARN, ok ? "click: on" : "click: NOT on, the wardrobe may open only when you close the pause menu");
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
    hookRoute();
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
    // From ABI 1.9 on the answer does not count: onRoute runs the click. With its own event in, the row needs no signal.
    const bool weRun = g_routeOn.load() && g_closes.load() == 1;
    if (weRun) g_clickOn = GetCurrentThreadId();
    if (weRun && g_event.load() == 1) {
        log(VISE_LOG_INFO, "picked: the row's own click closes the menu and asks for the wardrobe");
        return 1;
    }
    // 0 lets the game follow the row's link, which closes the menu. Without that link it would open Settings: then 1.
    const int32_t answer = !weRun && g_closes.load() == 1 ? 0 : 1;
    if (g_pickedAt.load()) return answer;  // a pick is being served
    HANDLE signal = openSignal();
    if (!signal) {
        log(VISE_LOG_WARN, "picked, but WardrobeStudio.asi is not running or is an older version: nothing opened");
        return 1;
    }
    CloseHandle(signal);
    if (answer && !weRun) log(VISE_LOG_WARN, "picked: the wardrobe opens when you close the pause menu");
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

constexpr uint32_t kTopLevel = 1u << 0;  // VISE_PAUSE_ENTRY_FLAG_TOP_LEVEL, not in our copy of vise.h (VISE 0.9.8)

constexpr vise_str_view_t view(const char* s, size_t n) { return {s, n}; }
#define VIEW(s) view(s, sizeof(s) - 1)

bool viseMakesRows(const vise_host_api_v1* host) {
    int32_t there = 0;
    if (host->query_capability(host->ctx, VIEW("pause_menu"), &there) != VISE_OK) there = 0;
#ifdef WARDROBE_FORCE_OWN_ROW  // test build, for a PC where VISE can make rows
    there = 0;
#endif
    return there != 0;
}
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
    info->version = VIEW("2.7");
    info->author = VIEW("the Wardrobe Studio authors");
    g_host = host;
    g_live = true;

    vise_target_image_info_v1 image{};
    image.size = sizeof image;
    if (host->target_image(host->ctx, &image) != VISE_OK || image.coff_timestamp != kGameBuild || !image.base_address) {
        log(VISE_LOG_WARN, "not GTA VI 1.0.2.1: no Wardrobe row");
    } else if (!pluginThere()) {
        log(VISE_LOG_WARN, "WardrobeStudio.asi not found: no Wardrobe row");
    } else if (!viseMakesRows(host)) {
        g_base = image.base_address;
        g_own = true;
        if (host->register_tick(host->ctx, tick, nullptr, &g_tick) == VISE_OK)
            log(VISE_LOG_INFO, "VISE makes no pause-menu rows here (another mod holds a function it needs): making our own");
        else log(VISE_LOG_WARN, "VISE gave no tick: no Wardrobe row");
    } else {
        g_base = image.base_address;
        g_eatsClicks = host->abi_minor >= 9;
        vise_pause_entry_desc_v1 row{};
        row.size = sizeof row;
        row.label = VIEW("Wardrobe Studio");
        row.on_select = onSelect;
        row.flags = kTopLevel;
        vise_status_t s = host->register_pause_entry(host->ctx, &row, &g_row);
        if (s == VISE_ERR_INVALID_ARG) {  // before 0.9.8: no flags, every row is at the top level
            row.flags = 0;
            s = host->register_pause_entry(host->ctx, &row, &g_row);
        }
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
