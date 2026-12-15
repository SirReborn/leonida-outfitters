// Wardrobe Studio: thousands of extra pieces in the game's own wardrobe, for GTA VI 1.0.2.1 under ViceHook.
// Copyright (C) 2026 the Wardrobe Studio authors. All rights reserved (see LICENSE).
#include "autoadd.h"
#include "common.h"
#include "config.h"
#include "nativeshop.h"
#include "pauseentry.h"
#include "store.h"
#include "studio.h"
#include "ui.h"

namespace {
void scriptMain() {
    nativeshop::noteFiber();
    cfg::load();
    store::load();
    studio::load();
    autoadd::load();
    ws::log("ready on game build %u (ViceHook 0x%06X, UiKit %s)", getGameVersion(), getHookVersion(), uiVersionString());
    for (;;) {
        ui::tick();
        nativeshop::tick();
        pauseentry::tick();
        studio::tick();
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
        scriptRegister(module, scriptMain);
        scriptRegister(module, ws::jobs::workerMain);
        keyboardHandlerRegister(ui::onKey);
        break;
    case DLL_PROCESS_DETACH:
        nativeshop::onUnload(reserved != nullptr);
        keyboardHandlerUnregister(ui::onKey);
        scriptUnregister(module);
        break;
    }
    return TRUE;
}
