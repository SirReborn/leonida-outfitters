// Wardrobe Studio: no phone calls while one of our pages is open (phonehold.h). All rights reserved.
#include "phonehold.h"

#include <cstdlib>

#include "common.h"
#include "homewardrobe.h"
#include "nativeshop.h"
#include "salon.h"
#include "studio.h"
#include "tattoopage.h"

namespace phonehold {
namespace {
constexpr uint64_t kActivate = 0xA2BD4F18E965537Bull;
constexpr uint64_t kDeactivate = 0xEB6E2CA502645108ull;
constexpr uint64_t kAddChild = 0xB08642659114809Dull;
constexpr uint64_t kSuspended = 0x5BCEDE49ECAADB25ull;
constexpr uint32_t kPhone = 0x78626ED2u;
constexpr int kEndCall = 2;
const char* const kVar = "WARDROBESTUDIO_CALLS_HELD";

uint32_t own() { return ws::joaat("wardrobe_studio_page"); }
void remember(int id) { SetEnvironmentVariableA(kVar, id ? ws::fmt("%d", id).c_str() : nullptr); }

const Game kGame{[] { return vh::invoke<int>(kActivate, own()); },
                 [](int id) { vh::invoke<void>(kDeactivate, id); },
                 [] { vh::invoke<void>(kAddChild, own(), kPhone, kEndCall); },
                 [] { return vh::invoke<BOOL>(kSuspended, kPhone) != FALSE; }};
Hold g_hold;
}

void load() {
    char v[24] = {};
    if (!GetEnvironmentVariableA(kVar, v, sizeof v)) return;
    if (const int id = atoi(v)) kGame.release(id);
    remember(0);
    ws::log("calls: held since before the plugin was loaded again: let go");
}
void tick() {
    const Change c = g_hold.tick(studio::away() || nativeshop::busy() || homewardrobe::busy() || salon::busy() || tattoopage::busy(), ws::now(), kGame);
    if (c == Change::None) return;
    remember(g_hold.id());
    switch (c) {
    case Change::Held: return ws::log("calls: held while the page is open (id %d)", g_hold.id());
    case Change::HeldAgain: return ws::log("calls: something let them through again: held once more (id %d)", g_hold.id());
    case Change::Refused: return ws::log("calls: could NOT be held on this visit");
    case Change::Released: return ws::log("calls: let go (the phone waits about 30 s before the next one); the phone is %s",
                                          kGame.quiet() ? "still kept quiet by the game or another mod" : "free");
    default: return;
    }
}
}
