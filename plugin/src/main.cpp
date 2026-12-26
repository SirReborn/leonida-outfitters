// Wardrobe Studio: thousands of extra pieces in the game's own wardrobe, for GTA VI 1.0.2.1 under ViceHook.
// Copyright (C) 2026 the Wardrobe Studio authors. All rights reserved (see LICENSE).
#include "autoadd.h"
#include "bodyhide.h"
#include "lashsource.h"
#include "salonwords.h"
#include "nofill.h"
#include "wearany.h"
#include "common.h"
#include "choicebox.h"
#include "config.h"
#include "eyelooks.h"
#include "instance.h"
#include "nativeshop.h"
#include "pauseentry.h"
#include "ownedindex.h"
#include "phonehold.h"
#include "ringview.h"
#include "room.h"
#include "salon.h"
#include "store.h"
#include "studio.h"
#include "takeoff.h"
#include "slotmove.h"
#include "tattoopage.h"
#include "realsalon.h"
#include "tattoostudio.h"
#include "payoutfix.h"
#include "ui.h"
#include "vest.h"
#include "viewfix.h"
#include "wornkits.h"

namespace {

void otherBuild() {
    ws::log("off: made for game build %u (GTA VI 1.0.2.1), this is %u. Nothing is changed in this game", ws::kGameBuild, getGameVersion());
    ui::toast("Wardrobe Studio is off: it needs GTA VI 1.0.2.1");
    for (;;) {
        ui::tick();
        ui::waitFrame();
    }
}

void scriptMain() {
    if (!instance::running()) {
        while (!instance::claim()) WAIT(500);
        keyboardHandlerRegister(ui::onKey);
        ws::log("the other copy of Wardrobe Studio is gone: this one runs now");
    }
    if (getGameVersion() != ws::kGameBuild) return otherBuild();
    nativeshop::noteFiber();
    cfg::load();
    perf::load();
    {
        perf::Scope perfScope(perf::kLoad);
        store::load();
        phonehold::load();
        studio::load();
        room::load();
        salon::load();
        choicebox::salon = &salon::open;
        tattoopage::load();
        choicebox::tattoo = &tattoopage::open;
        autoadd::load();
    }
    ws::log("Wardrobe Studio 2.3.3 ready on game build %u (ViceHook 0x%06X, UiKit %s)", getGameVersion(), getHookVersion(), uiVersionString());
    for (;;) {
        PERF_TICK(kOwnedTick, ownedindex::tick());
        PERF_TICK(kPayout, payoutfix::tick());
        PERF_TICK(kUi, ui::tick());
        PERF_TICK(kShop, nativeshop::tick());
        PERF_TICK(kPauseRow, pauseentry::tick());
        PERF_TICK(kChoiceBox, choicebox::tick());
        PERF_TICK(kSalon, salon::tick());
        PERF_TICK(kTattoo, tattoopage::tick());
        PERF_TICK(kRealSalon, realsalon::tick());
        PERF_TICK(kTattooStudio, tattoostudio::tick());
        PERF_TICK(kStudio, studio::tick());
        PERF_TICK(kPhone, phonehold::tick());
        PERF_TICK(kRoom, room::tick());
        if (cfg::pages) PERF_TICK(kRoomAhead, room::ahead(choicebox::up() || studio::away() || nativeshop::busy() || salon::busy() || tattoopage::busy()));
        PERF_TICK(kVest, vest::tick());
        PERF_TICK(kTakeOff, takeoff::tick());
        if (perf::optional()) PERF_TICK(kWornKits, wornkits::tick());
        PERF_TICK(kViewFix, viewfix::tick(salon::busy(), cfg::realSalonViews));
        if (perf::optional()) PERF_TICK(kRingView, ringview::tick());
        if (perf::optional()) PERF_TICK(kBodyHide, bodyhide::tick());
        PERF_TICK(kLashes, lashsource::tick());
        PERF_TICK(kSalonWords, salonwords::tick());
        PERF_TICK(kWearAny, wearany::tick());
        if (perf::optional()) PERF_TICK(kNoFill, nofill::tick());
        if (!nativeshop::busy() && !salon::busy() && !tattoopage::busy()) {
            if (perf::optional()) PERF_TICK(kAutoAdd, autoadd::tick());
            if (!autoadd::running() && perf::optional()) PERF_TICK(kSlotMove, slotmove::tick());
        }
        ui::waitFrame();
    }
}
}

BOOL APIENTRY DllMain(HMODULE module, DWORD reason, LPVOID reserved) {
    switch (reason) {
    case DLL_PROCESS_ATTACH:
        ws::g_module = module;
        DisableThreadLibraryCalls(module);
        if (!uikitAvailable()) {
            logLine("WardrobeStudio: UiKit.dll (UiKit " UIKIT_NEEDED_STRING " or newer) is not in the mods folder: WardrobeStudio does not start");
            break;
        }
        if (instance::claim()) {
            vest::early();
            eyelooks::early();
            keyboardHandlerRegister(ui::onKey);
        } else {
            logLine("WardrobeStudio: loaded twice: another copy already runs in this game, so this one waits and does nothing "
                    "(the launcher and ViceHook both load the mods folder, or WardrobeStudio.asi is in two folders)");
        }
        scriptRegister(module, scriptMain);
        scriptRegister(module, ws::jobs::workerMain);
        for (int i = 0; i < room::kHelpers; ++i) scriptRegister(module, room::helperMain);
        break;
    case DLL_PROCESS_DETACH:
        eyelooks::onUnload(reserved != nullptr);
        ownedindex::onUnload(reserved != nullptr);
        wearany::onUnload(reserved != nullptr);
        wornkits::onUnload(reserved != nullptr);
        lashsource::onUnload(reserved != nullptr);
        salonwords::onUnload(reserved != nullptr);
        salon::onUnload(reserved != nullptr);
        realsalon::onUnload(reserved != nullptr);
        tattoostudio::onUnload(reserved != nullptr);
        tattoopage::onUnload(reserved != nullptr);
        nativeshop::onUnload(reserved != nullptr);
        vest::onUnload(reserved != nullptr);
        takeoff::onUnload(reserved != nullptr);
        viewfix::onUnload(reserved != nullptr);
        ringview::onUnload(reserved != nullptr);
        bodyhide::onUnload(reserved != nullptr);
        nofill::onUnload(reserved != nullptr);
        keyboardHandlerUnregister(ui::onKey);
        scriptUnregister(module);
        instance::release();
        break;
    }
    return TRUE;
}
