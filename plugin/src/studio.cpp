// Wardrobe Studio: the visit to the studio spot. All rights reserved.

#include "studio.h"

#include <algorithm>

#include "config.h"
#include "nativeshop.h"
#include "store.h"
#include "theme.h"
#include "ui.h"

namespace studio {
namespace {
bool g_in = false;
bool g_busy = false;

enum Visit { NONE, HERE, AT_STUDIO };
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
    ws::log("studio: black for %llu ms after the move (%s), frames %.0f ms before, worst in the fade-in %.0f ms",
            (unsigned long long)held, steady >= theme::FADE_STEADY_FRAMES ? "steady" : "gave up waiting", g_normalMs, worst);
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
    if (!holdAt(p, dest)) {
        g_in = false;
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
        store::setReturnPoint(store::Spot{});
        ui::fade(false);
        ws::log("studio: left the wardrobe (no live player to put back)");
        return;
    }
    if (back.set) fadeOut();
    TASK::CLEAR_PED_TASKS(p, TRUE, FALSE);
    if (back.set) holdAt(p, back);
    ENTITY::FREEZE_ENTITY_POSITION(p, FALSE);
    if (back.set) fadeIn();
    store::setReturnPoint(store::Spot{});
    ws::log("studio: left the wardrobe");
}
void goBack() {
    g_busy = true;
    ws::jobs::post([] {
        leave();
        g_busy = false;
    });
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
                ws::log("studio: shop page up after %llu ms in black", (unsigned long long)(ws::now() - t0));
                fadeIn();
            } else {
                ws::log("studio: no shop page: leaving the studio (still black; the leave fades in where the player was)");
                didNotOpen();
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

void tick() {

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
