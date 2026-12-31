// Wardrobe Studio: the "Wardrobe" row in the game's own pause menu. All rights reserved.
// Picking the row sends a UI event and closes the pause menu; the page opens once the game runs again. While pieces are
// being added the row shows the progress instead.
#include "pauseentry.h"

#include "autoadd.h"
#include "choicebox.h"
#include "config.h"
#include "homewardrobe.h"
#include "nativeshop.h"
#include "salon.h"
#include "studio.h"

namespace pauseentry {

namespace {

constexpr uint64_t EVENTS_UI_IS_PENDING = 0x9C0D08DD9812A586ull;
constexpr uint64_t EVENTS_UI_POP_MESSAGE = 0x0B7137C67175DC96ull;
bool bool8(uint64_t cell) { return (cell & 0xFF) != 0; }

constexpr uint64_t DB_ADD_CONTAINER = 0x8717141B28246B54ull;
constexpr uint64_t DB_ADD_BOOL = 0xD1358F29436A2C51ull;
constexpr uint64_t DB_WRITE_BOOL = 0x6EFB988F547774B4ull;

uint32_t joaatCase(const char* s) {
    uint32_t h = 0;
    for (; *s; ++s) h += uint8_t(*s), h += h << 10, h ^= h >> 6;
    h += h << 3, h ^= h >> 11, h += h << 15;
    return h;
}

struct Ids { DWORD pid; uint32_t container, value; };
Ids* ids() {
    static Ids* p = []() -> Ids* {
        HANDLE h = CreateFileMappingW(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0, sizeof(Ids), L"Local\\WardrobeStudioDatastore1");
        return h ? static_cast<Ids*>(MapViewOfFile(h, FILE_MAP_ALL_ACCESS, 0, 0, sizeof(Ids))) : nullptr;
    }();
    return p;
}
int g_available = -1;
void setAvailable(bool on) {
    if (g_available == int(on)) return;
    Ids* m = ids();
    if (!m) return;
    if (m->pid != GetCurrentProcessId()) {
        m->container = vh::invoke<uint32_t>(DB_ADD_CONTAINER, (uint64_t)0, (uint64_t)joaatCase("WardrobeStudio"));
        m->value = vh::invoke<uint32_t>(DB_ADD_BOOL, (uint64_t)m->container, (uint64_t)joaatCase("WardrobeAvailable"), (uint64_t)on);
        m->pid = GetCurrentProcessId();
        ws::log("pause entry: UI value ScriptDatastoreRoot.WardrobeStudio.WardrobeAvailable made (container %08X, value %08X)",
                m->container, m->value);
    } else {
        vh::invoke<void>(DB_WRITE_BOOL, (uint64_t)m->value, (uint64_t)on);
    }
    if (g_available != -1 || !on) ws::log("pause entry: Wardrobe row %s", on ? "available again" : "unavailable while pieces are added");
    g_available = int(on);
}

bool pickedOnVise() {
    static const HANDLE h = []() {
        wchar_t name[64];
        swprintf(name, 64, L"Local\\WardrobeStudioPausePick.%lu", GetCurrentProcessId());
        return CreateEventW(nullptr, FALSE, FALSE, name);
    }();
    return h && WaitForSingleObject(h, 0) == WAIT_OBJECT_0;
}
}

void tick() {
    static const uint32_t kChannel = ws::joaat("WARDROBE");
    setAvailable(!autoadd::running());
    bool open = false;
    for (int i = 0; i < 8 && bool8(vh::invoke<uint64_t>(EVENTS_UI_IS_PENDING, kChannel)); i++) {
        vh::invoke<void>(EVENTS_UI_POP_MESSAGE, kChannel);
        open = true;
    }
    if (pickedOnVise()) open = true;
    if (!open) return;
    if (!cfg::pages) {
        ws::log("pause entry: row picked, but the pages are switched off in WardrobeStudio.ini: ignored");
        return;
    }
    if (nativeshop::busy() || homewardrobe::busy() || salon::busy() || studio::away()) {
        ws::log("pause entry: row picked while the game's shop page is being opened / is up, or on the way back: ignored");
        return;
    }
    if (autoadd::running()) {
        ws::log("pause entry: row picked while pieces are added (%d %%): not opened", autoadd::percent());
        ws::notify("Leonida Outfitters: Clothes open after adding (%d %%)", autoadd::percent());
        return;
    }
    choicebox::open();
}

}
