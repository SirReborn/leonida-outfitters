// Wardrobe Studio: the visit to the studio spot. All rights reserved.

#include "studio.h"

#include <algorithm>
#include <cmath>
#include <vector>

#include "config.h"
#include "nativeshop.h"
#include "room.h"
#include "store.h"
#include "theme.h"
#include "ui.h"

namespace studio {
namespace {
bool g_in = false;
bool g_busy = false;

enum Visit { NONE, HERE, AT_STUDIO, PAGE, PAGE_HERE };
Visit g_visit = NONE;

void didNotOpen() { ws::notify("The wardrobe didn't open. Try again."); }

bool usable(const Ped& p) { return ws::exists(p) && !ENTITY::IS_ENTITY_DEAD(p); }

store::Spot here(const Ped& p) {
    const Vector3 c = ENTITY::GET_ENTITY_COORDS(p, FALSE);
    store::Spot s;
    s.set = true;
    s.x = c.x;
    s.y = c.y;
    s.z = c.z;
    s.heading = ENTITY::GET_ENTITY_HEADING(p);
    return s;
}

Vector3 at(const store::Spot& s) { return Vector3{s.x, s.y, s.z, 0.f}; }
void place(const Ped& p, const store::Spot& s) {

    ENTITY::SET_ENTITY_COORDS_NO_OFFSET(p, at(s), FALSE, FALSE, FALSE, -1.0f);
    ENTITY::SET_ENTITY_HEADING(p, s.heading);
}

bool holdAt(const Ped& p, const store::Spot& s) {
    constexpr uint64_t kLeastMs = 250, kMostMs = 3000;
    ENTITY::FREEZE_ENTITY_POSITION(p, TRUE);
    for (const uint64_t began = ws::now(); usable(p); WAIT(0)) {
        place(p, s);
        STREAMING::REQUEST_COLLISION_AT_COORD(at(s));
        const uint64_t held = ws::now() - began;
        if (held < kLeastMs) continue;
        if (ENTITY::HAS_COLLISION_LOADED_AROUND_ENTITY(p)) return true;
        if (held < kMostMs) continue;
        ws::log("studio: the spot's collision was not reported in %llu ms; going on", (unsigned long long)held);
        return true;
    }
    return false;
}

constexpr uint64_t kGetFrameTime = 0xEB31C3C7A18DFDD6ull;
float frameMs() { return vh::invoke<float>(kGetFrameTime) * 1000.f; }
float g_normalMs = 33.f;

void fadeOut() {
    ui::fade(true);
    const uint64_t t = ws::now();
    float sum = 0.f;
    int n = 0;
    while (!ui::faded() && ws::now() - t < 1500) {
        sum += frameMs(), ++n;
        WAIT(0);
    }
    if (n > 0) g_normalMs = sum / float(n);
}
void fadeIn() {
    const uint64_t t0 = ws::now();
    WAIT(int(theme::FADE_HOLD_MS));
    int steady = 0;
    while (steady < theme::FADE_STEADY_FRAMES && ws::now() - t0 < theme::FADE_SETTLE_MAX_MS) {
        const float limit = std::max(g_normalMs * theme::FADE_STEADY_X, g_normalMs + theme::FADE_STEADY_MS);
        steady = frameMs() < limit ? steady + 1 : 0;
        WAIT(0);
    }
    const uint64_t held = ws::now() - t0;
    ui::fade(false);

    float worst = 0.f;
    for (const uint64_t t1 = ws::now(); ws::now() - t1 < theme::FADE_IN_MS;) {
        worst = std::max(worst, frameMs());
        WAIT(0);
    }
    ws::detail("studio: black for %llu ms after the move (%s), frames %.0f ms before, worst in the fade-in %.0f ms",
            (unsigned long long)held, steady >= theme::FADE_STEADY_FRAMES ? "steady" : "gave up waiting", g_normalMs, worst);
}

constexpr float kCarRadius = 12.f, kCarHeight = 4.f;
constexpr uint64_t kCarEveryMs = 100;
std::vector<Entity> g_hiddenCars;
uint64_t g_carsAt = 0;

bool readable(uint64_t p, size_t n) {
    if (p < 0x10000 || p + n < p) return false;
    MEMORY_BASIC_INFORMATION mi;
    for (uint64_t q = p & ~0xFFFull; q < p + n; q += 0x1000)
        if (!VirtualQuery(reinterpret_cast<void*>(q), &mi, sizeof(mi)) || mi.State != MEM_COMMIT ||
            (mi.Protect & (PAGE_GUARD | PAGE_NOACCESS)) || !(mi.Protect & 0xEE))
            return false;
    return true;
}

void hideCars(const Ped& p) {
    if (ws::now() - g_carsAt < kCarEveryMs) return;
    g_carsAt = ws::now();
    const store::Spot spot = store::studio();
    if (!spot.set || !usable(p)) return;
    alignas(16) uint64_t buf[8] = {};
    PED::GET_PED_NEARBY_VEHICLES(p, reinterpret_cast<Any>(buf));
    if (!readable(buf[0], 0x30)) return;
    const uint64_t* q = reinterpret_cast<const uint64_t*>(buf[0]);
    const uint64_t count = q[2];
    if (count == 0 || count > 512 || !readable(buf[0] + 0x28, size_t(count) * 16)) return;
    for (uint64_t i = 0; i < count; ++i) {
        Entity car;
        car.a = q[5 + i * 2];
        car.b = q[6 + i * 2];
        if (!car.valid() || !ENTITY::DOES_ENTITY_EXIST(car) || !ENTITY::IS_ENTITY_A_VEHICLE(car)) continue;
        const Vector3 c = ENTITY::GET_ENTITY_COORDS(car, FALSE);
        if (std::hypot(c.x - spot.x, c.y - spot.y) > kCarRadius || std::fabs(c.z - spot.z) > kCarHeight) continue;
        if (!ENTITY::IS_ENTITY_VISIBLE(car)) continue;
        if (ENTITY::GET_ENTITY_SPEED(car) > 1.f) continue;
        ENTITY::SET_ENTITY_VISIBLE(car, FALSE);
        if (std::find(g_hiddenCars.begin(), g_hiddenCars.end(), car) != g_hiddenCars.end()) continue;
        g_hiddenCars.push_back(car);
        ws::detail("studio: a car %.1f m from the spot is hidden for the visit", std::hypot(c.x - spot.x, c.y - spot.y));
    }
}
void showCars() {
    if (g_hiddenCars.empty()) return;
    int shown = 0;
    for (const Entity& car : g_hiddenCars)
        if (ENTITY::DOES_ENTITY_EXIST(car)) ENTITY::SET_ENTITY_VISIBLE(car, TRUE), ++shown;
    ws::detail("studio: %d of %d hidden car(s) shown again", shown, int(g_hiddenCars.size()));
    g_hiddenCars.clear();
}

bool moveIn(const Ped& p) {
    if (!usable(p)) return false;
    if (PED::IS_PED_IN_ANY_VEHICLE(p, FALSE, FALSE, FALSE)) return ws::notify("Get out of the vehicle first"), false;
    const store::Spot dest = store::studio();
    if (!dest.set) return ws::notify("The wardrobe has no studio spot"), false;
    fadeOut();
    store::setReturnPoint(here(p));
    g_in = true;
    TASK::CLEAR_PED_TASKS(p, TRUE, FALSE);
    if (!room::open(p) && !holdAt(p, dest)) {
        g_in = false;
        showCars();
        store::setReturnPoint(store::Spot{});
        ui::fade(false);
        return false;
    }
    return true;
}

void leave() {
    const Ped p = ws::me();
    const store::Spot back = store::returnPoint();
    g_in = false;
    if (!usable(p)) {
        room::close();
        showCars();
        store::setReturnPoint(store::Spot{});
        ui::fade(false);
        ws::log("studio: left the wardrobe (no live player to put back)");
        return;
    }
    if (back.set) fadeOut();
    room::close();
    showCars();
    TASK::CLEAR_PED_TASKS(p, TRUE, FALSE);
    if (back.set) holdAt(p, back);
    ENTITY::FREEZE_ENTITY_POSITION(p, FALSE);
    if (back.set) fadeIn();
    store::setReturnPoint(store::Spot{});
    ws::log("studio: left the wardrobe");
}
void leaveNow() {
    leave();
    g_busy = false;
}
void goBack() {
    g_busy = true;
    ws::jobs::post(&leaveNow);
}

constexpr uint64_t kLoadingScreen = 0x6F9A64F38E2B40A7ull;
constexpr uint64_t kBlackMaxMs = 60000;
const Page* g_page = nullptr;
Ped g_visitor{};
std::string g_visitorName;
bool g_watching = false, g_wasLoading = false, g_lost = false, g_died = false, g_overSeen = false;
uint64_t g_missingSince = 0;
bool g_overBlack = false;
uint64_t g_overAt = 0;

void begin(const Page& page, Visit v) {
    g_page = &page;
    g_visit = v;
    g_visitor = ws::me();
    g_visitorName = ws::who(g_visitor);
    g_watching = g_lost = g_died = g_overSeen = g_overBlack = false;
    g_missingSince = 0;
}
void watchFromHere() {
    g_wasLoading = vh::invoke<bool>(kLoadingScreen);
    g_watching = true;
}
void watchWorld() {
    if (!g_watching || g_lost) return;
    const bool loading = vh::invoke<bool>(kLoadingScreen), begins = loading && !g_wasLoading;
    g_wasLoading = loading;
    const Ped p = ws::me();
    if (!ws::exists(p)) {
        if (!g_missingSince) g_missingSince = ws::now();
    } else {
        g_missingSince = 0;
        if (ENTITY::IS_ENTITY_DEAD(p)) g_died = true;
    }
    if (!begins && !(g_missingSince && ws::now() - g_missingSince >= 1000)) return;
    g_lost = true;
    ws::log("studio: %s during the visit (%s): everything of ours goes, nobody is moved", begins ? "the game loads" : "the player is gone", g_page->name);
}

void drop(const char* why) {
    g_in = false;
    const Ped p = ws::me();
    const store::Spot back = store::returnPoint();
    if (ws::exists(g_visitor)) {
        if (!g_lost && !g_died && !(g_visitor == p) && back.set) place(g_visitor, back);
        ENTITY::FREEZE_ENTITY_POSITION(g_visitor, FALSE);
    }
    if (ws::exists(p)) ENTITY::FREEZE_ENTITY_POSITION(p, FALSE);
    room::close();
    showCars();
    store::setReturnPoint(store::Spot{});
    ui::fade(false);
    ws::log("studio: the visit is over (%s): the player stays where the game has them", why);
}

void noteBlack() {
    if (!cfg::details) return;
    static int was = -1;
    const int now = (ui::faded() ? 1 : 0) | ((vh::invoke<uint64_t>(0x20D007B80AB8D37Full) & 0xFF) ? 2 : 0) | ((vh::invoke<uint64_t>(0x184772FFFD0C6410ull) & 0xFF) ? 4 : 0);
    if (now != was) ws::detail("studio: black: ours %s, the game's %s", now & 1 ? "full" : "not full", now & 2 ? "full" : now & 4 ? "coming" : "none");
    was = now;
}
void pageTick() {
    watchWorld();
    noteBlack();
    if (g_busy) return;
    if (g_page->busy()) {
        if (g_visit == PAGE && !g_overSeen && g_page->over()) {
            g_overSeen = g_overBlack = true;
            ui::fade(true, 700);
            ws::log("studio: the %s page is leaving: to black", g_page->name);
        }
        if (g_overBlack && g_page->over()) g_overAt = ws::now();
        if (g_overBlack && ws::now() - g_overAt > 700) {
            g_overSeen = g_overBlack = false;
            ui::fade(false);
            ws::log("studio: the %s page is still there: picture back", g_page->name);
        }
        return;
    }
    const bool inRoom = g_visit == PAGE;
    g_visit = NONE;
    g_page = nullptr;
    if (!inRoom) return;
    if (g_lost) return drop("the world changed");
    if (g_died) return drop("the player died");
    if (ws::who(ws::me()) != g_visitorName) return drop("another character");
    goBack();
}
}

void load() {

    if (store::returnPoint().set && !store::returnPointThisRun()) {
        const store::Spot old = store::returnPoint();
        store::setReturnPoint(store::Spot{});

        const Ped p = ws::me();
        if (usable(p)) {
            ENTITY::FREEZE_ENTITY_POSITION(p, FALSE);
            ENTITY::SET_ENTITY_VISIBLE(p, TRUE);
        }
        ws::log("studio: a return point from a closed game (%.2f %.2f %.2f) was dropped: not in the wardrobe, not held in place",
                old.x, old.y, old.z);
    }
    g_in = store::returnPoint().set;
    if (g_in) {
        const Ped p = ws::me();
        if (usable(p)) ENTITY::SET_ENTITY_VISIBLE(p, TRUE);
        ws::log("studio: still at the studio from before the reload");
    }
}

void openShopFromPause() {
    if (!cfg::nativeShopTeleport) {
        if (nativeshop::open()) {
            g_visit = HERE;
            ws::log("studio: the game's shop page is opening where you stand");
            return;
        }
        ws::log("studio: shop page refused (see the line above)");
        return didNotOpen();
    }
    if (g_in || g_busy) {
        ws::log("studio: %s: no shop page", g_in ? "still in the studio" : "moving");
        return didNotOpen();
    }
    g_busy = true;
    ws::jobs::post([] {
        if (!moveIn(ws::me())) {
            g_busy = false;
            return;
        }

        if (nativeshop::open()) {
            g_visit = AT_STUDIO;
            ws::log("studio: at the studio; the game's shop page is opening there");

            const uint64_t t0 = ws::now();
            for (int attempt = 1; attempt <= 2; attempt++) {
                while (nativeshop::busy() && !nativeshop::pageUp() && ws::now() - t0 < 40000) WAIT(0);
                if (nativeshop::pageUp() || nativeshop::busy()) break;
                nativeshop::takeFallback();
                ws::log("studio: shop page not up after %llu ms in black (open %d of 2)", (unsigned long long)(ws::now() - t0), attempt);
                if (attempt == 2 || !nativeshop::open()) break;
                ws::log("studio: opening the shop page once more");
            }
            if (nativeshop::pageUp()) {
                WAIT(600);
                room::sweep();
                ws::log("studio: shop page up after %llu ms in black", (unsigned long long)(ws::now() - t0));
                fadeIn();
            } else {
                ws::log("studio: no shop page: leaving the studio (still black; the leave fades in where the player was)");
                didNotOpen();
                if (nativeshop::busy()) {
                    ws::log("studio: the shop page's chain does not end: out without it");
                    nativeshop::stop();
                    g_visit = NONE;
                    leave();
                }
            }
            g_busy = false;
            return;
        }

        ws::log("studio: shop page refused (see the line above): leaving the studio");
        didNotOpen();
        g_visit = AT_STUDIO;
        g_busy = false;
    });
}

bool visit(const Page& page) {
    if (away() || nativeshop::busy()) {
        ws::log("studio: %s not opened: a visit is still running", page.name);
        return ws::notify("%s", page.sorry), false;
    }
    begin(page, cfg::nativeShopTeleport ? PAGE : PAGE_HERE);
    g_busy = true;
    ws::jobs::post([] {
        const Page& p = *g_page;
        const bool inRoom = g_visit == PAGE;
        if (inRoom && !moveIn(ws::me())) {
            g_visit = NONE;
            g_page = nullptr;
            g_busy = false;
            return;
        }
        watchFromHere();
        const uint64_t t0 = ws::now();
        bool started = p.start();
        if (!started) ws::log("studio: the %s page was refused (see the line above)", p.name);
        bool second = false;
        bool shown = false;
        while (started && p.busy() && !p.up() && !g_lost && ws::now() - t0 < kBlackMaxMs) {
            if (inRoom && !shown && p.seated()) {
                shown = true;
                ws::detail("studio: %s: seated after %llu ms, picture back before the menu", p.name, (unsigned long long)(ws::now() - t0));
                fadeIn();
                continue;
            }
            WAIT(0);
            if (started && !second && !shown && !p.busy() && !p.up() && !g_lost && !g_died && p.again && p.again()) {
                second = true;
                ws::log("studio: the %s page ended before it was seen, after %llu ms: once more in the same black", p.name, (unsigned long long)(ws::now() - t0));
                started = p.start();
            }
        }
        if (!g_lost && p.up()) {
            ws::log("studio: %s page up after %llu ms", p.name, (unsigned long long)(ws::now() - t0));
            if (inRoom && !shown) {
                WAIT(300);
                fadeIn();
            }
        } else if (!g_lost) {
            ws::log("studio: no %s page after %llu ms", p.name, (unsigned long long)(ws::now() - t0));
            ws::notify("%s", p.sorry);
            for (const uint64_t from = ws::now(); inRoom && p.busy() && !g_lost && ws::now() - from < 8000;) WAIT(0);
            if (inRoom && p.busy()) fadeIn();
        }
        g_busy = false;
    });
    return true;
}
void adopt(const Page& page) {
    begin(page, g_in ? PAGE : PAGE_HERE);
    watchFromHere();
    if (!g_in) return;
    g_overSeen = true;
    ui::blackNow();
    const Ped p = ws::me();
    if (usable(p)) ENTITY::FREEZE_ENTITY_POSITION(p, TRUE);
}
bool away() { return g_in || g_busy || g_visit != NONE; }
bool moved() { return g_in; }
bool lost() { return g_lost; }

void tick() {
    if (g_in && !room::inside()) hideCars(ws::me());
    if (g_visit == PAGE || g_visit == PAGE_HERE) return pageTick();

    if (g_visit == AT_STUDIO && g_in && !g_busy && nativeshop::busy() && nativeshop::closing()) {
        g_busy = true;
        ui::blackNow();
        ws::log("studio: the shop page went idle: black at once");
        ws::jobs::post([] {
            for (const uint64_t t0 = ws::now(); nativeshop::busy() && ws::now() - t0 < 3000;) WAIT(0);
            g_busy = false;
        });
        return;
    }
    if (g_visit != NONE && !g_busy && !nativeshop::busy()) {
        const Visit v = g_visit;
        g_visit = NONE;
        const bool noPage = nativeshop::takeFallback();
        if (v == HERE) {
            if (noPage) {
                ws::log("studio: the shop page did not come up (opened where you stand): nothing opened");
                didNotOpen();
            }
        } else if (g_in) {
            if (noPage) didNotOpen();
            ws::log("studio: the shop page closed: leaving the studio");
            goBack();
        }
        return;
    }

    if (g_in && !g_busy && !nativeshop::busy()) {
        ws::log("studio: no shop page here any more: leaving the studio");
        goBack();
    }
}
}
