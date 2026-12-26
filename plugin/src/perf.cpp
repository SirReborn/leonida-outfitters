// Wardrobe Studio: the performance monitor ([Log] perf). All rights reserved.

#include "common.h"
#include "autoadd.h"
#include "choicebox.h"
#include "config.h"
#include "nativeshop.h"
#include "perfshare.h"
#include "perfstat.h"
#include "room.h"
#include "salon.h"
#include "studio.h"
#include "tattoopage.h"
#include "ui.h"

#include <atomic>
#include <memory>

namespace perf {
namespace {
using namespace perfstat;
constexpr double kWriteEvery = 15000, kStartAfter = 8000, kCalmFirst = 60000, kMostMoved = 3;

Stats g_stats;
Compare g_compare;
Row g_row[kPlaces];
uint64_t g_was[kBlocks][kPlaces][2];
uint64_t g_wasSum[kBlocks];
uint64_t g_tsc0 = 0;
LONG64 g_wasShared[perfshare::kRows];
double g_ms0 = 0, g_last = 0, g_wroteAt = 0, g_memoryAt = 0, g_stillAt = 0;
uint64_t g_drawn = 0;
int g_count = 0;
uint32_t g_free = 0;
State g_state = kPlaying;
std::atomic<bool> g_writing{false}, g_key{false};
double g_startAt = 0;
bool g_byItself = false;
Ped g_ped{};
Vector3 g_spot{};

double msNow() {
    static const double per = [] { LARGE_INTEGER f; QueryPerformanceFrequency(&f); return 1000.0 / double(f.QuadPart); }();
    LARGE_INTEGER t;
    QueryPerformanceCounter(&t);
    return double(t.QuadPart) * per;
}

State stateNow() {
    if (nativeshop::busy()) return nativeshop::closing() ? kClosing : nativeshop::pageUp() ? kPageUp : kOpening;
    if (salon::busy()) return perfstat::kSalon;
    if (tattoopage::busy()) return perfstat::kTattoo;
    if (choicebox::up()) return kBox;
    if (studio::away()) return kMoving;
    if (autoadd::running()) return kAdding;
    return room::making() ? kMaking : room::props() ? kStands : kPlaying;
}

struct Order {
    Stats stats;
    Compare compare;
    Row row[kPlaces];
    About about;
    std::wstring file;
};
void CALLBACK writeNow(PTP_CALLBACK_INSTANCE, void* p) {
    {
        const std::unique_ptr<Order> o(static_cast<Order*>(p));
        const std::string text = report(o->stats, o->row, o->compare, o->about);
        const std::wstring fresh = o->file + L".new";
        if (FILE* f = _wfopen(fresh.c_str(), L"wb")) {
            const bool all = fwrite(text.data(), 1, text.size(), f) == text.size();
            if (fclose(f) != 0 || !all || !MoveFileExW(fresh.c_str(), o->file.c_str(), MOVEFILE_REPLACE_EXISTING)) DeleteFileW(fresh.c_str());
        }
    }
    g_writing = false;
}
std::wstring reportFile() { return ws::moduleDir() + L"WardrobeStudio_perf.txt"; }
void write() {
    if (g_writing.exchange(true)) return;
    auto o = std::make_unique<Order>();
    o->stats = g_stats;
    o->compare = g_compare;
    std::copy(std::begin(g_row), std::end(g_row), o->row);
    const Block* main = t_block;
    const double msPer = (g_last - g_ms0) / double(std::max<uint64_t>(ticks() - g_tsc0, 1));
    for (int i = 0; i < kPlaces; ++i) {
        if (main) o->row[i].worstOne = double(main->cell[i].worst.load(std::memory_order_relaxed)) * msPer;
        o->row[i].late = g_late[i].load(std::memory_order_relaxed);
    }
    About& a = o->about;
    snprintf(a.version, sizeof a.version, "2.3.1");
    snprintf(a.loader, sizeof a.loader, "0x%06X, UiKit %s", unsigned(getHookVersion()), uiVersionString());
    snprintf(a.room, sizeof a.room, "%s, %d props in the world%s", room::byTheGame() ? "the real one, loaded by the game (studio_real = 1)" : cfg::pages && room::madeAhead() ? "made ahead (room_ahead = 1)" : "only when a page is opened (room_ahead = 0)", room::props(), room::making() ? ", being made" : "");
    a.threads = uint32_t(std::min(g_blocks.load(), kBlocks));
    a.drawnPerFrame = g_stats.all.n ? double(g_drawn) / double(g_stats.all.n) : 0;
    a.details = cfg::details;
    const perfshare::Board* b = perfshare::board();
    for (int i = 0; b && i < perfshare::kRows; ++i) {
        const perfshare::Row& r = b->row[i];
        if (r.taken != 2) continue;
        memcpy(a.shared[i].name, r.name, sizeof a.shared[i].name - 1);
        a.shared[i].calls = uint64_t(r.calls), a.shared[i].ms = double(r.ticks) * msPer, a.shared[i].worst = double(r.worst) * msPer;
    }
    o->file = reportFile();
    TP_CALLBACK_ENVIRON env;
    InitializeThreadpoolEnvironment(&env);
    SetThreadpoolCallbackLibrary(&env, ws::g_module);
    if (TrySubmitThreadpoolCallback(&writeNow, o.get(), &env)) o.release();
    else g_writing = false;
    DestroyThreadpoolEnvironment(&env);
}

void stopCompare(const char* why) {
    g_startAt = 0;
    g_compare.stop(why);
    g_leaveOut = false;
    ws::log("performance: comparison broken off: %s", why);
    ws::notify("Performance comparison stopped: %s", why);
    write();
}
const char* disturbed(double t) {
    static double looked = 0;
    if (g_state != kPlaying && g_state != kStands) return "something else began (a page, the choice box or the room being made)";
    if (t - looked < 1000) return nullptr;
    looked = t;
    const Ped p = ws::me();
    if (!ws::exists(p) || memcmp(&p, &g_ped, sizeof p) != 0 || ENTITY::IS_ENTITY_DEAD(p)) return "the character changed";
    const Vector3 c = ENTITY::GET_ENTITY_COORDS(p, FALSE);
    const double dx = c.x - g_spot.x, dy = c.y - g_spot.y, dz = c.z - g_spot.z;
    return dx * dx + dy * dy + dz * dz > kMostMoved * kMostMoved ? "you moved" : nullptr;
}
bool stand() {
    g_ped = ws::me();
    if (!ws::exists(g_ped) || ENTITY::IS_ENTITY_DEAD(g_ped)) return false;
    g_spot = ENTITY::GET_ENTITY_COORDS(g_ped, FALSE);
    return true;
}
void ask(double t) {
    if (g_compare.how == Compare::kRuns || g_startAt > 0) return stopCompare("you pressed Page Up");
    if (g_state != kPlaying && g_state != kStands) return ws::notify("Performance comparison: not now. Close the page, or wait until the white room is made");
    if (!stand()) return;
    g_startAt = t + kStartAfter;
    ws::notify("Performance comparison: stand still for 3 minutes, look at one spot. Page Up stops it");
}
void compare(double t, double ms, State before) {
    if (g_key.exchange(false)) ask(t);
    if (cfg::perf == 2 && !g_byItself && g_compare.how == Compare::kNever && g_startAt <= 0) {
        const bool calm = g_state == before && (g_state == kStands || (g_state == kPlaying && !(cfg::pages && room::madeAhead())));
        static double looked = 0;
        if (!calm || g_stillAt <= 0) g_stillAt = stand() ? t : 0;
        else if (t - looked > 1000 && (looked = t, disturbed(t))) g_stillAt = stand() ? t : 0;
        if (g_stillAt > 0 && t - g_stillAt > kCalmFirst) g_byItself = true, ask(t);
    }
    if (g_startAt <= 0 && g_compare.how != Compare::kRuns) return;
    if (const char* why = ms > 2000 ? "the game stood still (pause menu?)" : disturbed(t)) return stopCompare(why);
    if (g_startAt > 0) {
        if (t < g_startAt) return;
        g_startAt = 0;
        g_compare.start(uint32_t(ticks()));
        snprintf(g_compare.place, sizeof g_compare.place, "%s", kStateName[g_state]);
        g_leaveOut = g_compare.leaveOut();
        return;
    }
    g_compare.add(ms);
    g_leaveOut = g_compare.leaveOut();
    if (g_compare.how == Compare::kBroken) return stopCompare(g_compare.why);
    if (g_compare.how != Compare::kDone) return;
    const Difference d = g_compare.difference(0), low = g_compare.difference(2);
    ws::log("performance: comparison done: usual frame %.2f ms with, %.2f ms without (%+.2f, chance up to %.2f); 99 %% %+.2f (chance up to %.2f)",
            g_compare.mean(0, 1), g_compare.mean(0, 0), d.mean, d.spread, low.mean, low.spread);
    if (!d.real && !low.real) ws::notify("Performance comparison done: no measurable difference. Numbers in WardrobeStudio_perf.txt");
    else ws::notify("Performance comparison done: usual frame %+.1f ms, slowest %+.1f ms. Numbers in WardrobeStudio_perf.txt", d.mean, low.mean);
    write();
}

void collect(Frame& f, double perMs) {
    const Block* me = payOpen();
    const int n = std::min(g_blocks.load(), kBlocks);
    for (int b = 0; b < n; ++b) {
        const uint64_t sum = g_block[b].calls.load(std::memory_order_relaxed) + g_block[b].self.load(std::memory_order_relaxed);
        const bool main = &g_block[b] == me;
        if (sum == g_wasSum[b] && !main) continue;
        g_wasSum[b] = sum;
        for (int i = 0; i < kPlaces; ++i) {
            const Cell& c = g_block[b].cell[i];
            const uint64_t k = c.n.load(std::memory_order_relaxed), own = c.self.load(std::memory_order_relaxed);
            uint64_t* was = g_was[b][i];
            if (k == was[0] && own == was[1]) continue;
            const double ms = double(own - was[1]) / perMs;
            if (main) g_row[i].calls += k - was[0], f.own[i] += ms;
            else g_row[i].other += k - was[0], g_row[i].otherMs += ms, f.other += ms;
            was[0] = k, was[1] = own;
        }
    }
}
void collectShared(Frame& f, double perMs) {
    const perfshare::Board* b = perfshare::board();
    for (int i = 0; b && i < perfshare::kRows; ++i) {
        const LONG64 t = b->row[i].ticks;
        if (t == g_wasShared[i]) continue;
        f.own[kOtherPlugins] += double(t - g_wasShared[i]) / perMs;
        g_wasShared[i] = t;
        ++g_row[kOtherPlugins].calls;
    }
}
void woken(bool shortWait) {
    Scope mine(kMonitor);
    const double t = msNow();
    const int count = MISC::GET_FRAME_COUNT();
    if (count == g_count && t - g_last < 100) return;
    g_drawn += count > g_count && count - g_count < 100 ? uint64_t(count - g_count) : 0;
    g_count = count;
    if (t - g_memoryAt > 5000 || t - g_last > kSlowMs) {
        MEMORYSTATUSEX m{sizeof m};
        if (GlobalMemoryStatusEx(&m)) g_free = uint32_t(m.ullAvailPhys >> 20);
        g_memoryAt = t;
    }
    Frame f;
    f.at = (t - g_ms0) / 1000;
    f.ms = shortWait ? t - g_last : 0;
    f.before = g_state;
    f.state = g_state = stateNow();
    f.freeMb = g_free;
    const double perMs = std::max(1.0, double(ticks() - g_tsc0) / std::max(t - g_ms0, 1.0));
    collect(f, perMs);
    collectShared(f, perMs);
    g_last = t;
    g_stats.add(f);
    compare(t, f.ms, f.before);
    if (t - g_wroteAt < kWriteEvery) return;
    g_wroteAt = t;
    write();
}
}

void onKey(DWORD key, bool down) {
    if (key == VK_PRIOR && down && g_on.load(std::memory_order_relaxed)) g_key = true;
}

void load() {
    if (!cfg::perf) return;

    MoveFileExW(reportFile().c_str(), (ws::moduleDir() + L"WardrobeStudio_perf_before.txt").c_str(), MOVEFILE_REPLACE_EXISTING);
    g_tsc0 = ticks();
    g_ms0 = g_last = g_wroteAt = msNow();
    g_mainFiber = GetCurrentFiber();
    g_woken = &woken;
    if (perfshare::Board* b = perfshare::board()) InterlockedExchange(&b->on, 1);
    g_on = true;
    ws::log("performance: the monitor is on ([Log] perf = %d): WardrobeStudio_perf.txt every 15 s, Page Up = comparison", cfg::perf);
}
}
