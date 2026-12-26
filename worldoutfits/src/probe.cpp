// World outfits (Wardrobe Studio, Immersive version): loads the list of places and runs the spots. All rights reserved.
#include <share.h>

#include <cstdarg>
#include <fstream>
#include <sstream>

#include "game.h"
#include "locker_scene.h"

#define PLUGIN "WorldOutfits"
#define PLACES "WorldOutfits_places.txt"
#define WIDE2(x) L##x
#define WIDE(x) WIDE2(x)

namespace {
constexpr uint32_t kBuild = 1794606036u, kImageSize = 0x0B06D000u;
FILE* g_log;
}

namespace util {
std::string fmt(const char* f, ...) {
    char b[1200];
    va_list a;
    va_start(a, f);
    vsnprintf(b, sizeof b, f, a);
    va_end(a);
    return b;
}
void log(const char* f, ...) {
    if (!g_log) return;
    SYSTEMTIME t;
    GetLocalTime(&t);
    fprintf(g_log, "%02d:%02d:%02d.%03d ", t.wHour, t.wMinute, t.wSecond, t.wMilliseconds);
    va_list a;
    va_start(a, f);
    vfprintf(g_log, f, a);
    va_end(a);
    fputc('\n', g_log);
    fflush(g_log);
}
void notify(const char* f, ...) {
    char b[300];
    va_list a;
    va_start(a, f);
    vsnprintf(b, sizeof b, f, a);
    va_end(a);
    log("SAY: %s", b);
}
std::string lower(std::string s) {
    for (char& c : s)
        if (c >= 'A' && c <= 'Z') c = char(c + 32);
    return s;
}
std::string trim(const std::string& s) {
    const size_t a = s.find_first_not_of(" \t\r\n"), b = s.find_last_not_of(" \t\r\n");
    return a == std::string::npos ? "" : s.substr(a, b - a + 1);
}
double now() {
    static const LARGE_INTEGER hz = [] { LARGE_INTEGER q; QueryPerformanceFrequency(&q); return q; }();
    LARGE_INTEGER c;
    QueryPerformanceCounter(&c);
    return double(c.QuadPart) / double(hz.QuadPart);
}
}

namespace {
spots::File g_file;

spots::Runner& runner() {
    static spots::Runner r(game::get());
    return r;
}

std::wstring dataFile() { return game::g_dir + WIDE(PLACES); }
std::string readText() {
    std::ifstream in(dataFile(), std::ios::binary);
    std::stringstream text;
    text << in.rdbuf();
    return text.str();
}
spots::File readData() {
    spots::File f = spots::parse(readText());
    for (spots::Spot& s : f.spots) s.key = s.model.empty() ? 0 : util::modelKey(s.model), s.objectKey = s.object.empty() ? 0 : util::modelKey(s.object);
    for (const std::string& l : f.bad) util::log("file: left out, not understood: %s", l.c_str());
    for (const std::string& id : f.unplaced) util::log("file: %s has no place yet", id.c_str());
    game::setIgnoredStates(f.ignoreStates);
    game::setHoldControl(f.holdControl);
    game::setGameScene(f.gameScene);
    game::setOpenLocker(f.openLocker);
    game::setGlowCover(f.glowCover);
    game::setBlockMelee(f.blockMelee);
    game::setPopup(f.popup, f.popupWorn, f.popupSeconds);
    game::setPromptWords(f.hold > 0 ? f.holdWords : "", f.holdDefinition, f.promptFlags);
    util::log("file: %d spot(s), ignore_owned %d, hold_control %d%s%s", int(f.spots.size()), int(f.ignoreOwned), int(f.holdControl),
              f.ignoreStates.empty() ? "" : ", ignored states: ", f.ignoreStates.c_str());
    return f;
}

void setLook(const spots::File& f, bool* on, spots::Look* l) {
    const auto it = f.looks.find(f.glow);
    *on = it != f.looks.end();
    if (*on) *l = it->second;
    util::log("glow: %d of %d, %s, within %.0f m", f.glow, int(f.looks.size()), *on ? l->name.c_str() : "off", f.glowDistance);
}
void show(const spots::File& f) {
    spots::Settings st;
    g_file = f;
    st.glowWithin = f.glowDistance, st.tryCamera = f.tryCamera, st.tryFade = f.tryFade;
    st.fadeMs = int(f.fade * 1000), st.darkMs = int(f.dark * 1000), st.holdMs = int(f.hold * 1000), st.wearButton = f.holdDefinition == spots::kStoreSecond;
    setLook(f, &st.glows, &st.look);
    st.ignoreOwned = f.ignoreOwned;
    runner().forgetTaken();
    runner().set(f.spots, st);
}

bool focused() {
    DWORD pid = 0;
    GetWindowThreadProcessId(GetForegroundWindow(), &pid);
    return pid == GetCurrentProcessId();
}
template <typename F>
F fromUiKit(const char* name) {
    const HMODULE m = GetModuleHandleW(L"UiKit.dll");
    return m ? reinterpret_cast<F>(reinterpret_cast<void*>(GetProcAddress(m, name))) : nullptr;
}
bool menuOpen() {
    static const auto fn = fromUiKit<int (*)(char*, int)>("uiScreenOwner");
    return fn && fn(nullptr, 0) != 0;
}

bool checkBuild() {
    const auto base = static_cast<uint8_t*>(getGameBase());
    const auto nt = base ? reinterpret_cast<IMAGE_NT_HEADERS64*>(base + reinterpret_cast<IMAGE_DOS_HEADER*>(base)->e_lfanew) : nullptr;
    if (nt && getGameVersion() == kBuild && nt->OptionalHeader.SizeOfImage >= kImageSize) return true;
    util::log("NOT on: made for build %u, this is %u (image %X)", kBuild, unsigned(getGameVersion()), nt ? unsigned(nt->OptionalHeader.SizeOfImage) : 0u);
    return false;
}

void scriptMain() {
    static bool started = false;
    if (started || !checkBuild()) for (;;) WAIT(1000);
    started = true;
    if (GetModuleHandleW(L"WorldOutfitProbe3.asi")) {
        util::log("NOT on: WorldOutfitProbe3.asi is loaded too");
        for (;;) WAIT(1000);
    }
    game::g_menuOpen = menuOpen;
    game::cleanAfterReload();
    for (spots::Player p; game::get().stopped() || !game::get().player(&p) || p.who < 0;) WAIT(500);
    const spots::File file = readData();
    if (file.spots.empty()) {
        util::log("NOT on: no places in " PLACES);
        for (;;) WAIT(1000);
    }
    show(file);
    spots::Runner& r = runner();
    for (;;) {
        if (!r.idle()) r.frame(), game::keepForReload(r);
        WAIT(0);
    }
}
}

constexpr wchar_t kLogMode[] = L"w";
BOOL APIENTRY DllMain(HMODULE mod, DWORD reason, LPVOID ending) {
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(mod);
        wchar_t p[MAX_PATH];
        GetModuleFileNameW(mod, p, MAX_PATH);
        game::g_dir = p;
        game::g_dir.resize(game::g_dir.find_last_of(L"\\/") + 1);
        g_log = _wfsopen((game::g_dir + WIDE(PLUGIN) L".log").c_str(), kLogMode, _SH_DENYNO);
        util::log("---- " PLUGIN " loaded");
        locker_scene::setLog([](const char* line) { util::log("%s", line); });
        scriptRegister(mod, scriptMain);
        scriptRegister(mod, jobs::workerMain);
    } else if (reason == DLL_PROCESS_DETACH && !ending) {
        scriptUnregister(mod);
        util::log("---- unloaded");
        if (g_log) fclose(g_log);
        g_log = nullptr;
    }
    return TRUE;
}
