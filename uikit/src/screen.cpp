// UiKit 1.1.0 (one-menu-keys-1): "who has the screen" for our four mods, and the one table of default open keys per
// layer. See ..\..\shared\uikit.h, sections "one menu at a time" and "keys per layer".
#define UIKIT_BUILDING
#include <windows.h>
#include <intrin.h>

#include <algorithm>
#include <cstdio>
#include <cstring>
#include <mutex>
#include <string>
#include <vector>

#include "internal.h"
#include "../../shared/uikit.h"

namespace {

// ---- one menu at a time ------------------------------------------------------------------------------------------
struct Menu {
    std::string name;
    HMODULE owner = nullptr;
    uint32_t flags = 0;
    std::string notice;  // a refusal to show, taken by uiMenuNotice
};
std::mutex g_lock;
std::vector<Menu> g_menus;   // id = index + 1, never reused
std::vector<int> g_open;     // open menus, oldest first; the last one has the screen
ULONGLONG g_resumeAt = 0;    // the menu that came back to the top shows from this time on

constexpr ULONGLONG kResumeMs = 400;  // the closed menu's Esc reaches the game's pause menu before the one under it shows

Menu* menuOf(int id) { return id >= 1 && id <= int(g_menus.size()) ? &g_menus[size_t(id - 1)] : nullptr; }
bool isOpen(int id) { return std::find(g_open.begin(), g_open.end(), id) != g_open.end(); }
std::string nameOf(int id) {
    const Menu* m = menuOf(id);
    return m ? m->name : std::string("?");
}
std::string waitingList() {
    std::string s;
    for (size_t i = 0; i + 1 < g_open.size(); ++i) s += (s.empty() ? "" : ", ") + nameOf(g_open[i]);
    return s.empty() ? std::string("none") : s;
}
void copyOut(const std::string& s, char* buf, int size) {
    if (!buf || size <= 0) return;
    const size_t n = std::min(s.size(), size_t(size - 1));
    memcpy(buf, s.data(), n);
    buf[n] = 0;
}

// ---- keys per layer ----------------------------------------------------------------------------------------------
// A key a layer itself uses. hard: pressing it does the layer's thing too, so none of our mods may use it (a key the
// player picked is refused). soft: the layer uses it in some of its builds, or documents it while
// players have used it with our mods without a clash (larp's F5 / F8): never one of our defaults, but
// a key the player picked themselves is kept.
struct LayerKey { int vk; bool hard; const char* who; };
const LayerKey kVictoryKeys[] = {
    {VK_F1, false, "VIctory's own overlay"},  // VIper's mod guide (refs\_incoming\viper, writing-a-mod.md), 2026-11
    {0, false, nullptr}};
const LayerKey kDarnerKeys[] = {  // darner keys, as other mods list them
    {VK_F1, true, "the darner settings"}, {VK_F2, true, "the darner FPS limit line"},
    {VK_F3, true, "the darner statistics"}, {VK_F7, true, "the darner GPU flush (hard)"},
    {VK_F8, true, "the darner GPU flush (soft)"}, {0, false, nullptr}};
const LayerKey kLarpKeys[] = {  // larp and LarpCity (larpcity commits eca5641, 4494143)
    {VK_F2, false, "freeing the mouse in some larp builds"}, {VK_F5, false, "on-foot mode in larp"},
    {VK_F6, true, "freeing the mouse in larp"}, {VK_F7, true, "first person in larp"},
    {VK_F8, false, "the vehicle camera setting in larp"}, {VK_F9, true, "the performance display in larp"},
    {VK_F10, true, "the larp settings"}, {0, false, nullptr}};
const LayerKey kVodkaKeys[] = {  // VODKA's README and source
    {VK_F5, true, "Vodka's Force On-Foot toggle"}, {VK_F6, true, "Vodka's cursor lock"},
    {VK_F7, true, "Vodka's first-person view"}, {VK_F8, true, "Vodka's vehicle camera auto-center"},
    {VK_F9, true, "Vodka's performance HUD"}, {VK_F10, true, "Vodka's settings menu"},
    {VK_OEM_4, true, "Vodka's aim sensitivity"}, {VK_OEM_6, true, "Vodka's aim sensitivity"}, {0, false, nullptr}};
const LayerKey kCnfKeys[] = {  // CNF 2's README.txt (cnf.exe, 2027-01-01)
    {VK_F10, true, "CNF's performance overlay"}, {VK_F11, true, "CNF's options menu"}, {0, false, nullptr}};
constexpr int kCnf = 4;  // inside this file only: to the mods CNF 2 is UI_LAYER_LARP, older ones know no fifth number
const LayerKey* layerKeys(int layer) {
    switch (layer) {
    case kCnf: return kCnfKeys;
    case UI_LAYER_DARNER: return kDarnerKeys;
    case UI_LAYER_LARP: return kLarpKeys;
    case UI_LAYER_VODKA: return kVodkaKeys;
    default: return kVictoryKeys;
    }
}

// The default keys, one row per layer, in UI_KEY_* order:
//   World Builder, Animation menu, five reserved keys,
//   Wardrobe Studio menu, Wardrobe Studio re-apply outfit.
// F2 World Builder and F3 Animation menu on every layer where the layer leaves them free; else the nearest free key
// for that mod on that layer only (darner). Home and End are World Builder's and Wardrobe Studio's keys INSIDE their menus; a mod that is not on
// the screen does not act on its own keys while another of our menus is (uiScreenOwner), so they do not clash there.
// To change the third mod's key on larp, change the UI_LAYER_LARP row's third value to VK_F5 (F5 is larp's force on-foot
// toggle in LarpCity builds since 2026-12-06: soft, see kLarpKeys).
const int kDefaults[5][UI_KEY_COUNT] = {
    /* VIctory */ {VK_F2, VK_F3, VK_F4, VK_F8, VK_F9, VK_F11, VK_F5, VK_NEXT, VK_END},
    /* darner  */ {VK_F5, VK_F6, VK_F4, VK_F10, VK_F9, VK_F11, VK_F12, VK_NEXT, VK_END},
    /* larp    */ {VK_F2, VK_F3, VK_F4, VK_F1, VK_HOME, VK_F11, VK_F12, VK_NEXT, VK_END},
    /* Vodka   */ {VK_F2, VK_F3, VK_F4, VK_F1, VK_HOME, VK_F11, VK_F12, VK_NEXT, VK_END},
    /* CNF 2   */ {VK_F2, VK_F3, VK_F4, VK_F1, VK_HOME, VK_F9, VK_F12, VK_NEXT, VK_END},
};

int detectLayer() {
    std::wstring path(32768, L'\0');  // long paths too: a cut-off path would name the wrong program
    const DWORD length = GetModuleFileNameW(nullptr, path.data(), DWORD(path.size()));
    if (length == 0 || length >= path.size()) return UI_LAYER_VICTORY;
    path.resize(length);
    const size_t slash = path.find_last_of(L"\\/");
    const std::wstring folder = slash == std::wstring::npos ? std::wstring() : path.substr(0, slash + 1);
    const wchar_t* name = path.c_str() + (slash == std::wstring::npos ? 0 : slash + 1);
    if (_wcsnicmp(name, L"vodka", 5) == 0) return UI_LAYER_VODKA;
    if (_wcsnicmp(name, L"darner", 6) == 0) return UI_LAYER_DARNER;
    if (_wcsicmp(name, L"cnf.exe") == 0) return kCnf;
    if (_wcsnicmp(name, L"larp", 4) == 0) {  // Vodka's releases before the rename ran as larp.exe beside its launcher
        const DWORD a = GetFileAttributesW((folder + L"vodka-launcher.exe").c_str());
        return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY) ? UI_LAYER_VODKA : UI_LAYER_LARP;
    }
    return UI_LAYER_VICTORY;
}

}  // namespace

// Under the loader lock (DLL unload notification): an unloaded mod's menus are closed (Insert reload).
void screenModuleUnloaded(HMODULE m) {
    std::lock_guard<std::mutex> lock(g_lock);
    const int top = g_open.empty() ? 0 : g_open.back();
    bool any = false;
    for (size_t i = 0; i < g_menus.size(); ++i)
        if (g_menus[i].owner == m) {
            g_menus[i].owner = nullptr;
            const int id = int(i + 1);
            if (isOpen(id)) {
                g_open.erase(std::remove(g_open.begin(), g_open.end(), id), g_open.end());
                any = true;
            }
        }
    if (any && !g_open.empty() && g_open.back() != top) g_resumeAt = GetTickCount64() + kResumeMs;
}

// ---- exports: one menu at a time ---------------------------------------------------------------------------------
UIKIT_API int uiMenuRegister(const char* name, uint32_t flags) {
    if (!name || !*name) return 0;
    HMODULE owner = ukModuleOf(_ReturnAddress());  // before the lock: it takes the loader lock
    std::lock_guard<std::mutex> lock(g_lock);
    for (size_t i = 0; i < g_menus.size(); ++i)
        if (g_menus[i].name == name) {  // the same mod again (Insert reload): same id, new module
            g_menus[i].owner = owner;
            g_menus[i].flags = flags;
            return int(i + 1);
        }
    Menu m;
    m.name = name;
    m.owner = owner;
    m.flags = flags;
    g_menus.push_back(m);
    return int(g_menus.size());
}

UIKIT_API int uiMenuOpen(int id) {
    std::string line;
    int result = 0;
    {
        std::lock_guard<std::mutex> lock(g_lock);
        Menu* me = menuOf(id);
        if (!me) return 0;
        const int top = g_open.empty() ? 0 : g_open.back();
        if (top == id) return 1;  // already has the screen
        int blocker = 0;
        if (top && (menuOf(top)->flags & UI_MENU_NO_COVER)) blocker = top;
        if (!blocker && (me->flags & UI_MENU_CAMERA))
            for (int o : g_open)
                if (o != id && (menuOf(o)->flags & UI_MENU_CAMERA)) blocker = o;
        if (blocker) {
            // Shown by the menu that has the screen (it is the one the player sees).
            menuOf(top)->notice = "Close " + nameOf(blocker) + " first to open " + me->name;
            line = "screen: " + me->name + " can't open: " + nameOf(blocker) + " is open" +
                   (blocker == top ? " and can't be covered" : " and holds the camera");
        } else {
            g_open.erase(std::remove(g_open.begin(), g_open.end(), id), g_open.end());
            g_open.push_back(id);
            g_resumeAt = 0;
            result = 1;
            line = "screen: " + me->name + " has it (waiting: " + waitingList() + ")";
        }
    }
    ukLog("%s", line.c_str());
    return result;
}

UIKIT_API void uiMenuClose(int id) {
    std::string line;
    {
        std::lock_guard<std::mutex> lock(g_lock);
        if (!menuOf(id) || !isOpen(id)) return;
        const bool wasTop = g_open.back() == id;
        g_open.erase(std::remove(g_open.begin(), g_open.end(), id), g_open.end());
        if (wasTop && !g_open.empty()) {
            g_resumeAt = GetTickCount64() + kResumeMs;
            line = "screen: " + nameOf(id) + " closed; " + nameOf(g_open.back()) + " comes back";
        } else {
            line = "screen: " + nameOf(id) + " closed" + (wasTop ? "" : " while waiting (it will not come back)");
        }
    }
    ukLog("%s", line.c_str());
}

UIKIT_API int uiMenuState(int id) {
    std::lock_guard<std::mutex> lock(g_lock);
    if (!menuOf(id) || !isOpen(id)) return UI_MENU_CLOSED;
    if (g_open.back() != id) return UI_MENU_WAITING;
    return GetTickCount64() >= g_resumeAt ? UI_MENU_ACTIVE : UI_MENU_WAITING;
}

UIKIT_API int uiScreenOwner(char* name, int size) {
    std::lock_guard<std::mutex> lock(g_lock);
    const int top = g_open.empty() ? 0 : g_open.back();
    copyOut(top ? nameOf(top) : std::string(), name, size);
    return top;
}

UIKIT_API int uiMenuNotice(int id, char* buf, int size) {
    std::lock_guard<std::mutex> lock(g_lock);
    Menu* m = menuOf(id);
    if (!m || m->notice.empty()) return 0;
    copyOut(m->notice, buf, size);
    m->notice.clear();
    return 1;
}

// ---- exports: keys per layer -------------------------------------------------------------------------------------
static int ownLayer() {
    static const int layer = detectLayer();
    return layer;
}

bool ukCnf() { return ownLayer() == kCnf; }
UIKIT_API int uiLayer() { return ownLayer() == kCnf ? UI_LAYER_LARP : ownLayer(); }

UIKIT_API const char* uiLayerName() {
    switch (ownLayer()) {
    case kCnf: return "CNF";
    case UI_LAYER_DARNER: return "darner";
    case UI_LAYER_LARP: return "larp (CNF)";
    case UI_LAYER_VODKA: return "Vodka";
    default: return "VIctory";
    }
}

static int defaultKey(int layer, int which) {
    if (layer < 0 || layer > kCnf || which < 0 || which >= UI_KEY_COUNT) return 0;
    return kDefaults[layer][which];
}

UIKIT_API int uiDefaultKeyOn(int layer, int which) { return layer == kCnf ? 0 : defaultKey(layer, which); }

UIKIT_API int uiDefaultKey(int which) { return defaultKey(ownLayer(), which); }

static int layerUsesKey(int layer, int vk, char* who, int size) {
    if (layer < 0 || layer > kCnf || vk <= 0) return UI_KEY_FREE;
    for (const LayerKey* k = layerKeys(layer); k->vk; ++k)
        if (k->vk == vk) {
            copyOut(k->who, who, size);
            return k->hard ? UI_KEY_LAYER : UI_KEY_LAYER_SOFT;
        }
    copyOut("", who, size);
    return UI_KEY_FREE;
}

UIKIT_API int uiLayerUsesKeyOn(int layer, int vk, char* who, int size) { return layer == kCnf ? UI_KEY_FREE : layerUsesKey(layer, vk, who, size); }

UIKIT_API int uiLayerUsesKey(int vk, char* who, int size) { return layerUsesKey(ownLayer(), vk, who, size); }

UIKIT_API int uiDefaultKeyOwner(int vk) {
    if (vk <= 0) return -1;
    for (int i = 0; i < UI_KEY_COUNT; ++i)
        if (uiDefaultKey(i) == vk) return i;
    return -1;
}
