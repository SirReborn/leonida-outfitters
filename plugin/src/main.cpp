// Wardrobe Studio: thousands of extra pieces in the game's own wardrobe, for GTA VI 1.0.2.1 under ViceHook.
// Copyright (C) 2026 the Wardrobe Studio authors. All rights reserved (see LICENSE).
#include "autoadd.h"
#include "bodyhide.h"
#include "nofill.h"
#include "common.h"
#include "config.h"
#include "instance.h"
#include "nativeshop.h"
#include "pauseentry.h"
#include "store.h"
#include "studio.h"
#include "takeoff.h"
#include "payoutfix.h"
#include "ui.h"
#include "vest.h"

namespace {
void scriptMain() {
    if (!instance::running()) {
        while (!instance::claim()) WAIT(500);
        keyboardHandlerRegister(ui::onKey);
        ws::log("the other copy of Wardrobe Studio is gone: this one runs now");
    }
    nativeshop::noteFiber();
    cfg::load();
    store::load();
    studio::load();
    autoadd::load();
    ws::log("Wardrobe Studio 1.0.8 ready on game build %u (ViceHook 0x%06X, UiKit %s)", getGameVersion(), getHookVersion(), uiVersionString());
    for (;;) {
        payoutfix::tick();
        ui::tick();
        nativeshop::tick();
        pauseentry::tick();
        studio::tick();
        vest::tick();
        takeoff::tick();
        bodyhide::tick();
        nofill::tick();
        if (!nativeshop::busy()) autoadd::tick();
        WAIT(0);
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
        break;
    case DLL_PROCESS_DETACH:
        nativeshop::onUnload(reserved != nullptr);
        vest::onUnload(reserved != nullptr);
        takeoff::onUnload(reserved != nullptr);
        bodyhide::onUnload(reserved != nullptr);
        nofill::onUnload(reserved != nullptr);
        keyboardHandlerUnregister(ui::onKey);
        scriptUnregister(module);
        instance::release();
        break;
    }
    return TRUE;
}
