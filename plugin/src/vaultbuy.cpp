// Wardrobe Studio: the two watches of our store's vault are bought at their boxes. All rights reserved.
#include "vaultbuy.h"

#include <cstdlib>
#include <cstring>
#include <string>

#include "common.h"
#include "config.h"
#include "homewardrobe.h"
#include "nativeshop.h"
#include "salon.h"
#include "studio.h"
#include "tattoopage.h"
#include "vaultrule.h"

namespace vaultbuy {
namespace {
constexpr uint64_t kRegister = 0x80354D9FD1E3C19Full, kUnregister = 0x00F6E2618E1D85F7ull, kGrant = 0x1E2183CFA8476A5Bull,
                   kCompleted = 0xBBCAC00C33D6CC3Cull, kLabel = 0x6377BDA09140EF83ull, kValid = 0xBF3072E0CFFAE89Eull;
constexpr uint32_t kPress = 0x86466347u;
constexpr uint64_t kInventoryOf = 0x5C09919CEC2DCB5Dull, kCountOf = 0x0368842118780FA2ull;

constexpr uint64_t kSoundSet = 0x75974C32670BA685ull, kSoundMake = 0xEA8BDD2E7DA931BAull, kSoundPlay = 0x8EC3AB43B3C128B2ull;
constexpr uint32_t kPickupSounds = 0x0B476BECu, kClothing = 0xC2286F01u;
constexpr uint64_t kNotNow[] = {
    0x24BA3073F323F757ull, 0x6F9A64F38E2B40A7ull,
    0x20D007B80AB8D37Full, 0x184772FFFD0C6410ull, 0x005D10DBF313339Cull,
    0xAD6886E212DF34E0ull, 0x5729033625EDA6F2ull,
};
const char* const kVar = "WARDROBESTUDIO_VAULT_PROMPT";
void remember(int id, const int* more) {
    std::string s = id ? ws::fmt("%d ", id) : std::string();
    for (int i = 0; i < kAll; ++i) if (more[i]) s += ws::fmt("%d ", more[i]);
    SetEnvironmentVariableA(kVar, s.empty() ? nullptr : s.c_str());
}

bool g_female = false;

int add(int spot) {
    float at[3];
    toWorld(placeOf(spot), at);
    Vector3 v{};
    v.x = at[0], v.y = at[1], v.z = at[2];
    const int id = vh::invoke<int>(kRegister, kPress, v, Entity{}, Vector3{}, FALSE, FALSE, 0, FALSE);
    if (!id) return 0;
    vh::invoke<void>(kLabel, id, promptOf(spot, g_female));
    vh::invoke<void>(kGrant, id);
    return id;
}
bool there(int id) { return vh::invoke<bool>(kValid, id); }
bool pressed(int id) { return vh::invoke<bool>(kCompleted, id); }
void remove(int id) { vh::invoke<void>(kUnregister, id); }
bool open(int spot) {
    const Goods g = goodsOf(spot, g_female);
    float in[3] = {}, at[3], heading = 0;
    pageAt(spot, in, &heading);
    toWorld(in, at);
    if (isRoom(spot)) return homewardrobe::open(at, heading);
    return nativeshop::open({g.storeMale, g.storeFemale, g.node, g.label, g.typeMale, g.typeFemale}, {at[0], at[1], heading, at[2]});
}
const Game kGame{&add, &there, &pressed, &remove, &open};
Prompt g_prompt;
Prompts g_many;
int g_near[kMost] = {}, g_n = 0;
int lastSpot() { return cfg::storeCircles ? g_many.last() : g_prompt.last(); }
uint64_t g_lookAt = 0;
int g_at = -1;
bool g_ours = false;
Bought g_bought;
uint64_t g_countAt = 0;
bool g_soundFault = false;

int owned() {
    const Ped p = ws::me();
    if (lastSpot() < 0 || lastSpot() >= kCount || !ws::exists(p)) return -1;
    const Spot& s = kSpots[lastSpot()];
    const uint64_t inv = uint64_t(int64_t(vh::invoke<int32_t>(kInventoryOf, p))), item = ws::who(p) == "Lucia" ? s.female : s.male;
    const int n = vh::invoke<int32_t>(kCountOf, inv, item, uint64_t(0));
    return n > 0 ? n : vh::invoke<int32_t>(kCountOf, inv, item, uint64_t(1));
}
bool playCall(uint64_t make, uint64_t play, int* set, int* sound) {
    __try {
        *set = vh::invoke<int>(kSoundSet, kPickupSounds, FALSE);
        if (*set >= 0) *sound = vh::invoke<int>(kSoundMake, *set, kClothing, make);
        if (*sound >= 0) vh::invoke<void>(kSoundPlay, *sound, play);
        return true;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return false;
    }
}
void playBought() {
    if (g_soundFault) return;

    alignas(16) static uint8_t mb[0x40], pb[0x70];
    memset(mb, 0, sizeof mb), memset(pb, 0, sizeof pb);
    constexpr int two = 2;
    memcpy(mb + 8 + 0x18, &two, 4), memcpy(pb + 8 + 0x44, &two, 4);
    int set = -1, sound = -1;
    g_soundFault = !playCall(reinterpret_cast<uint64_t>(mb + 8), reinterpret_cast<uint64_t>(pb + 8), &set, &sound);
    ws::log("vault: the %s is bought: sound %s (set %d, sound %d)", nameOf(lastSpot()), g_soundFault ? "FAULT, not used again" : sound >= 0 ? "played" : "not played, the game gave no place for it", set, sound);
}

void rackSound() {
    const uint32_t item = nativeshop::paid();
    const Ped p = ws::me();
    if (!item || !ws::exists(p)) return;
    const uint64_t inv = uint64_t(int64_t(vh::invoke<int32_t>(kInventoryOf, p)));
    if (vh::invoke<int32_t>(kCountOf, inv, item, uint64_t(0)) > 0 || vh::invoke<int32_t>(kCountOf, inv, item, uint64_t(1)) > 0) playBought();
    else ws::log("store: the purchase of %08X is over, but it is not in the inventory under that id (an outfit?): no sound", item);
}

bool storeThere() {
    static bool told = false;
    const int id = vh::invoke<int>(0xABBC7BD3B2060572ull, 0xCB82E4D03BE4CAF7ull);
    const bool ok = id > 0 && INTERIOR::IS_VALID_INTERIOR(id) && INTERIOR::IS_INTERIOR_READY(id);
    if (ok && !told) told = true, ws::log("store: our own store is there (interior %d): %d displays sell", id, kRackCount);
    return ok;
}
constexpr uint64_t kGoal = 0x5BCEDE49ECAADB25ull, kWantedLevel = 0xF6740262543ACD06ull;
constexpr int kStoryFlow = int(0x21C9DE02u), kGameFlow = int(0x621C3BD5u);
bool shopOpen(const Ped& p) {
    return !PED::IS_PED_IN_MELEE_COMBAT(p) && !PED::IS_PED_SHOOTING(p) && vh::invoke<int>(kWantedLevel, PLAYER::GET_PLAYER_INDEX()) == 0 && !vh::invoke<bool>(kGoal, kStoryFlow) && !vh::invoke<bool>(kGoal, kGameFlow);
}

bool mayOffer(const Ped& p) {
    if (nativeshop::busy() || homewardrobe::busy() || salon::busy() || tattoopage::busy() || studio::away()) return false;
    if (!ws::exists(p) || ENTITY::IS_ENTITY_DEAD(p) || PED::IS_PED_IN_ANY_VEHICLE(p, FALSE, FALSE, TRUE) || ws::who(p) == "Other") return false;
    for (const uint64_t n : kNotNow)
        if (vh::invoke<bool>(n)) return false;
    return true;
}
}

void load() {
    char v[256] = {};
    const DWORD n = GetEnvironmentVariableA(kVar, v, sizeof v);
    if (!n || n >= sizeof v) return;
    for (char* p = v; *p;) {
        char* end = p;
        const int id = int(strtol(p, &end, 10));
        if (end == p) break;
        if (id && there(id)) remove(id);
        p = end;
        while (*p == ' ') ++p;
    }
    SetEnvironmentVariableA(kVar, nullptr);
}

void tick() {
    homewardrobe::tick();
    if (!cfg::vaultWatches && !cfg::storeGoods) return;
    const uint64_t now = ws::now();
    if (g_ours && !nativeshop::busy() && !homewardrobe::busy()) {
        g_ours = false;
        g_prompt.wait(now + Prompt::kAgain), g_many.wait(now + Prompt::kAgain);
        if (isRoom(lastSpot())) ws::log("vault: the changing room is closed");
        else if (nativeshop::takeFallback()) ws::log("vault: the page did not come up");
        else ws::log("vault: the page is closed");
    }
    if (g_ours && now >= g_countAt) {
        g_countAt = now + 100;
        if (lastSpot() < kCount && g_bought.look(owned())) playBought();
    }
    if (g_ours && lastSpot() >= kCount && !isRoom(lastSpot())) rackSound();
    if (now >= g_lookAt || g_prompt.id() || g_many.any()) {
        const Ped p = ws::me();
        g_at = -1, g_n = 0;
        uint64_t next = 500;
        if (ws::exists(p)) {
            const Vector3 c = ENTITY::GET_ENTITY_COORDS(p, FALSE);
            const float at[3] = {c.x, c.y, c.z};
            next = nextLook(at);
            g_female = ws::who(p) == "Lucia";
            const Wants w{cfg::vaultWatches, cfg::storeGoods, g_female};
            if (cfg::storeCircles) {
                g_n = spotsOf(at, g_many.ids(), w, float(cfg::storeCircles), g_near);
                bool racks = false;
                for (int i = 0; i < g_n; ++i) racks |= g_near[i] >= kCount;
                if (racks && !(storeThere() && shopOpen(p))) {
                    int k = 0;
                    for (int i = 0; i < g_n; ++i) if (g_near[i] < kCount) g_near[k++] = g_near[i];
                    g_n = k;
                }
                if (g_n && !(storeThere() && mayOffer(p))) g_n = 0;
            } else g_at = spotOf(at, g_prompt.spot(), w);
            if (g_at >= kCount && !(storeThere() && shopOpen(p))) g_at = -1;
            if (g_at >= 0 && !(storeThere() && mayOffer(p))) g_at = -1;
        }
        g_lookAt = now + next;
    } else if (g_at < 0 && !g_n) {
        return;
    }
    const Said s = cfg::storeCircles ? g_many.tick(g_near, g_n, now, kGame) : g_prompt.tick(g_at, now, kGame);
    if (s == Said::Nothing) return;
    remember(g_prompt.id(), g_many.ids());
    const char* name = nameOf(lastSpot());
    switch (s) {
    case Said::Up:
        if (cfg::storeCircles) return ws::detail("vault: circle %d is up at the %s", g_many.ids()[g_many.last()], name);
        return ws::log("vault: prompt %d is up at the %s", g_prompt.id(), name);
    case Said::NoPrompt: return ws::log("vault: the game made NO prompt");
    case Said::Down:
        if (cfg::storeCircles) return;
        return ws::detail("vault: prompt away, the player left the %s", name);
    case Said::Lost: return ws::log("vault: the prompt at the %s is gone, not by us", name);
    case Said::Opened: g_ours = true, nativeshop::paid(), g_bought.open(owned()); return ws::log("vault: %s: the page is asked for", name);
    case Said::Refused: return ws::log("vault: %s: the page was refused (see above)", name);
    default: return;
    }
}
}
