// The game's own clothes on our page: open or locked, and free, only there. All rights reserved.
#include "pagemarks.h"

#include "autoadd.h"
#include "common.h"

#include <cstring>
#include <unordered_set>
#include <vector>

namespace pagemarks {
namespace {
struct Row { uint32_t id; char who; Mode mode; };
struct Changed { uint8_t* flag; uint8_t old, wrote; };
constexpr uint32_t kRootRva = 0xABB9AA8, kModifier = 0x4FC117CF  , kTable = 0x78, kCount = 0x80, kStep = 0x48, kShopCount = 0x18;
constexpr uint64_t kKeptEvery = 3000;
constexpr size_t kKeptPerTick = 20;
std::vector<Row> g_rows;
std::vector<Changed> g_changed;
bool g_on = false;
uint16_t g_shops = 0;
size_t g_keptAt = 0;
uint64_t g_keptNext = 0;

bool copy(void* to, const void* from, size_t n) {
    __try { memcpy(to, from, n); return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
template <class T> T rd(uint64_t p) {
    T v{};
    return p >= 0x10000 && p <= 0x7FFFFFFFFFFFull && copy(&v, reinterpret_cast<const void*>(p), sizeof v) ? v : T{};
}
uint64_t modifier() {
    const uint64_t base = getGameVersion() == ws::kGameBuild ? reinterpret_cast<uint64_t>(getGameBase()) : 0, root = base ? rd<uint64_t>(base + kRootRva) : 0;
    const uint64_t table = root ? rd<uint64_t>(root + kTable) : 0;
    const uint32_t n = table ? rd<uint16_t>(root + kCount) : 0;
    for (uint32_t i = 0; i < n; ++i)
        if (const uint64_t p = table + uint64_t(kStep) * i; rd<uint32_t>(p) == kModifier) return p;
    return 0;
}
bool shops(uint64_t p, uint16_t v) { return copy(reinterpret_cast<void*>(p + kShopCount), &v, sizeof v) && rd<uint16_t>(p + kShopCount) == v; }
void freeOn() {
    const uint64_t p = g_shops ? 0 : modifier();
    if (!p) return;
    const uint16_t n = rd<uint16_t>(p + kShopCount);
    if (!n || n > 8 || !shops(p, 0)) return ws::log("page pieces: the price modifier has %u stores and was left alone: the game's own clothes keep their price", n);
    g_shops = n;
}
void freeOff() {
    if (!g_shops) return;
    const uint64_t p = modifier();
    if (p && !rd<uint16_t>(p + kShopCount) && !shops(p, g_shops)) return ws::log("page pieces: the store list could NOT be put back: tried again");
    g_shops = 0;
}
char played() {
    const std::string w = ws::who(ws::me());
    return w == "Jason" ? 'j' : w == "Lucia" ? 'l' : 0;
}
void off() {
    int back = 0, game = 0;
    for (const Changed& c : g_changed) {
        uint8_t now = 0;
        if (!copy(&now, c.flag, 1)) continue;
        const uint8_t v = after(c.old, c.wrote, now);
        if (((now ^ c.wrote) & ~kNew) != 0) game++;
        else if (copy(c.flag, &v, 1)) back++;
    }
    if (g_on) ws::detail("page pieces: page gone, %d pieces of the game as before, %d changed by the game meanwhile", back, game);
    g_changed.clear();
    g_on = false;
    freeOff();
}
}

void load() {
    g_rows.clear();
    FILE* f = _wfopen((ws::moduleDir() + L"WardrobeStudio_page.txt").c_str(), L"r");
    if (!f) return;
    char line[128];
    std::unordered_set<uint32_t> seen;
    int n[3] = {};
    while (fgets(line, sizeof line, f)) {
        unsigned id = 0; char who = 0, mode[8] = {};
        if (sscanf(line, "%x %c %7s", &id, &who, mode) != 3 || !id || (who != 'j' && who != 'l')) continue;
        const int m = !strcmp(mode, "open") ? kOpen : !strcmp(mode, "show") ? kShow : !strcmp(mode, "hold") ? kHold : -1;
        if (m < 0 || !seen.insert(id).second) continue;
        g_rows.push_back({id, who, Mode(m)}), n[m]++;
    }
    fclose(f);
    ws::log("page pieces: %d of the game's own clothes are open on our page, %d hidden and %d open ones have the padlock there", n[kOpen], n[kShow], n[kHold]);
}

void on() {
    if (g_on) off();
    g_on = true;
    freeOn();
    const char w = played();
    int none = 0;
    for (const Row& r : g_rows) {
        if (r.who != w) continue;
        uint8_t* flag = autoadd::unlockFlag(r.id);
        uint8_t old = 0;
        if (!flag || !copy(&old, flag, 1)) { none++; continue; }
        const uint8_t v = during(r.mode, old, r.mode == kHold && autoadd::owned(r.id));
        if (v != old && copy(flag, &v, 1)) g_changed.push_back({flag, old, v});
    }
    if (!g_rows.empty() || g_shops)
        ws::log("page pieces: %d changed for our page, %d without an unlock entry, the game's own clothes are %s", int(g_changed.size()), none, g_shops ? "free" : "at their price");
}

void tick(bool ourPage) {
    if (g_on) {
        if (!ourPage) off();
        return;
    }
    if (g_shops) return freeOff();
    if (ourPage || (!g_keptAt && ws::now() < g_keptNext)) return;
    const char w = played();
    for (size_t k = 0; w && k < kKeptPerTick && g_keptAt < g_rows.size(); g_keptAt++) {
        const Row& r = g_rows[g_keptAt];
        if (r.who != w || r.mode != kOpen) continue;
        k++;
        uint8_t* flag = autoadd::unlockFlag(r.id);
        uint8_t old = 0;
        if (!flag || !copy(&old, flag, 1) || (old & kVisible) || !autoadd::owned(r.id)) continue;
        const uint8_t v = kept(old);
        copy(flag, &v, 1);
        ws::detail("page pieces: %08X is owned but hidden by the game (flags %02X): visible, so the wardrobe has it", r.id, old);
    }
    if (w && g_keptAt < g_rows.size()) return;
    g_keptAt = 0;
    g_keptNext = ws::now() + kKeptEvery;
}

void onUnload(bool processExit) { if (!processExit && (g_on || g_shops)) off(); }
}
