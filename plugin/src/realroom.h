// Leonida Outfitters: the studio as a real room of the game. All rights reserved.

constexpr uint64_t kRealReadyMs = 10000;
constexpr uint64_t kRealFloorMs = 3000;
constexpr int kRealMostFails = 2;
constexpr float kRealNear = 6.f;
constexpr const char* kRealVar = "WARDROBESTUDIO_REAL_ROOM";

struct RealRoom {
    bool on = true;
    int bright = 0;
    const realplace::Room* row = nullptr;
    int id = 0, pinned = 0, fails = 0;
    V floor{};
    uint64_t pinnedAt = 0, lostSince = 0, lookedAt = 0;
    bool in = false;
    bool barber = false, tattoo = false;
    bool told = false;
} g_real;

void realUnpin() {
    if (!g_real.pinned) return;
    INTERIOR::UNPIN_INTERIOR(g_real.pinned);
    g_real.pinned = 0;
    SetEnvironmentVariableA(kRealVar, nullptr);
}
void realPin() {
    g_real.pinnedAt = ws::now();
    if (g_real.pinned == g_real.id) return;
    realUnpin();
    INTERIOR::PIN_INTERIOR_IN_MEMORY(g_real.id);
    g_real.pinned = g_real.id;
    SetEnvironmentVariableA(kRealVar, ws::fmt("%d", g_real.id).c_str());
}

bool realKnown() {
    if (!g_real.on || g_real.fails >= kRealMostFails) return g_real.id = 0, false;
    const int before = g_real.id;
    g_real.id = 0;
    for (const realplace::Room& r : realplace::kRooms) {
        for (const bool byName : {false, true}) {
            if (byName && !r.name) continue;
            const int id = byName ? vh::invoke<int>(0xABBC7BD3B2060572ull  , r.name) : INTERIOR::GET_INTERIOR_AT_COORDS(vec(r.x, r.y, r.z + 1.f));
            if (id <= 0) continue;
            alignas(16) float at[4] = {};
            alignas(16) uint64_t name[2] = {};
            INTERIOR::GET_INTERIOR_LOCATION_AND_NAMEHASH(id, reinterpret_cast<Any>(at), reinterpret_cast<Any>(name));
            const float off = std::fabs(at[0] - r.x) + std::fabs(at[1] - r.y) + std::fabs(at[2] - r.z);
            const bool named = name[0] == r.name || (!r.name && off < kRealNear);
            if (!named && !(off < 0.1f)) continue;
            g_real.floor = off < kRealNear ? V{r.x, r.y, r.z} : V{at[0], at[1], at[2]};
            g_real.id = id, g_real.row = &r;
            if (id != before)
                ws::log("real room: the game has %s: interior %d, found by its %s%s, at %.2f %.2f %.2f%s", r.say, id, byName ? "name" : "place", named ? "" : " (it has another name)", at[0], at[1], at[2],
                        off < 0.1f ? "" : off < kRealNear ? "; ours counts" : ": another place than ours, the game's counts");
            return true;
        }
    }
    if (!g_real.told) ws::log("real room: not installed (the game knows no interior of ours): the room is made of props");
    g_real.told = true;
    return false;
}
bool setStands(uint32_t set, const char* what) {
    if (!INTERIOR::_IS_INTERIOR_ENTITY_SET_VALID(g_real.id, int(set))) return ws::log("real room: it has no set %08X (%s)", set, what), false;
    if (INTERIOR::IS_INTERIOR_ENTITY_SET_ACTIVE(g_real.id, int(set))) return true;
    INTERIOR::ACTIVATE_INTERIOR_ENTITY_SET(g_real.id, int(set), 0, TRUE);
    for (const uint64_t t = ws::now(); ws::now() - t < 1000;) {
        WAIT(0);
        if (INTERIOR::IS_INTERIOR_ENTITY_SET_ACTIVE(g_real.id, int(set))) return ws::log("real room: set %08X (%s) was off: switched on", set, what), WAIT(200), true;
    }
    return ws::log("real room: set %08X (%s) is off and can't be switched on", set, what), false;
}

const char* realWait(const Ped& p) {
    const uint64_t t0 = ws::now();
    uint64_t ready = 0;
    for (;; WAIT(0)) {
        if (!ws::exists(p) || ENTITY::IS_ENTITY_DEAD(p)) return "the player is gone";
        STREAMING::REQUEST_COLLISION_AT_COORD(vec(g_real.floor.x, g_real.floor.y, g_real.floor.z));
        const uint64_t now = ws::now();
        if (!INTERIOR::IS_INTERIOR_READY(g_real.id)) {
            ready = 0;
            if (now - t0 > kRealReadyMs) return "it was not ready in time";
            continue;
        }
        if (!ready) ready = now;
        const bool floor = ENTITY::HAS_COLLISION_LOADED_AROUND_ENTITY(p);
        if (now - t0 < 250 || (!floor && now - ready < kRealFloorMs)) continue;
        ws::log("real room: ready after %llu ms, collision %s after %llu", (unsigned long long)(ready - t0), floor ? "there" : "NOT reported", (unsigned long long)(now - t0));
        return nullptr;
    }
}

bool realInside(const Ped& p) {
    for (const uint64_t t = ws::now(); ws::now() - t < 1500 && ws::exists(p); WAIT(0)) {
        if (INTERIOR::GET_INTERIOR_FROM_ENTITY(p) == g_real.id) return true;
        if (ws::now() - t > 500) INTERIOR::FORCE_ROOM_FOR_ENTITY(p, g_real.id, realplace::kRoomKey);
    }
    return false;
}
