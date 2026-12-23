// Wardrobe Studio: thousands of extra pieces in the game's own wardrobe, for GTA VI 1.0.2.1 under ViceHook.
// Copyright (C) 2026 the Wardrobe Studio authors. All rights reserved (see LICENSE).
#include "autoadd.h"
#include "bodyhide.h"
#include "nofill.h"
#include "common.h"
#include "choicebox.h"
#include "config.h"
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
#include "tattoopage.h"
#include "payoutfix.h"
#include "ui.h"
#include "vest.h"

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
    store::load();
    phonehold::load();
    studio::load();
    room::load();
    salon::load();
    choicebox::salon = &salon::open;
    tattoopage::load();
    choicebox::tattoo = &tattoopage::open;
    autoadd::load();
    ws::log("Wardrobe Studio 2.1.1 ready on game build %u (ViceHook 0x%06X, UiKit %s)", getGameVersion(), getHookVersion(), uiVersionString());
    for (;;) {
        ownedindex::tick();
        payoutfix::tick();
        ui::tick();
        nativeshop::tick();
        pauseentry::tick();
        choicebox::tick();
        salon::tick();
        tattoopage::tick();
        studio::tick();
        phonehold::tick();
        room::tick();
        if (cfg::pages) room::ahead(choicebox::up() || studio::away() || nativeshop::busy() || salon::busy() || tattoopage::busy());
        vest::tick();
        takeoff::tick();
        ringview::tick();
        bodyhide::tick();
        nofill::tick();
        if (!nativeshop::busy() && !salon::busy() && !tattoopage::busy()) autoadd::tick();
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
        ownedindex::onUnload(reserved != nullptr);
        salon::onUnload(reserved != nullptr);
        tattoopage::onUnload(reserved != nullptr);
        nativeshop::onUnload(reserved != nullptr);
        vest::onUnload(reserved != nullptr);
        takeoff::onUnload(reserved != nullptr);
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
