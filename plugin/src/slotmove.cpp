// Wardrobe Studio: brows, lashes and body hair bought before they had a slot of their own move into it. All rights reserved.

#include "slotmove.h"

#include <cstring>

#include "bodyhide.h"
#include "common.h"

namespace slotmove {
namespace {
#include "salonslots.inc"
constexpr int kCount = int(sizeof kItems / sizeof kItems[0]);

constexpr uint64_t INV_ID_FROM_PED = 0x5C09919CEC2DCB5Dull;
constexpr uint64_t INV_FIND_GUID_AT_SLOT = 0x1CBF7518D855D957ull;
constexpr uint64_t INV_GUID_FROM_ITEMID = 0xE7A37576779202C1ull;
constexpr uint64_t INV_GET_ITEM = 0x3B546F7668FF1710ull;
constexpr uint64_t INV_MOVE = 0x6B17F62D4AAF7658ull;
constexpr uint64_t ITEM_INFO = 0x4023EC4D016F5443ull;
constexpr uint64_t kMoveType = 0x9D558BEDBAF47087ull;
constexpr uint64_t kPassEvery = 30000, kLookAfter = 1000;
constexpr int kPerTick = 10;

struct alignas(16) Guid { uint64_t a = 0, b = 0; };
alignas(16) uint8_t g_typeInfo[0x40];
alignas(16) uint8_t g_request[0x60];

int g_at = kCount, g_moved = 0;
uint64_t g_next = 0, g_sentAt = 0;
int g_sent = 0;
int32_t g_inv = 0;
bool g_off = false;

bool guidIn(int32_t inv, const Guid& parent, uint32_t item, uint32_t slot, Guid* out) {
    Guid in = parent;
    *out = Guid{};
    return vh::invoke<bool>(INV_GUID_FROM_ITEMID, (uint64_t)(int64_t)inv, reinterpret_cast<uint64_t>(&in), (uint64_t)item, (uint64_t)slot, reinterpret_cast<uint64_t>(out)) && (out->a || out->b);
}
bool marked(int32_t inv, Guid guid) {
    alignas(16) uint8_t data[0x80] = {};
    return vh::invoke<bool>(INV_GET_ITEM, (uint64_t)(int64_t)inv, reinterpret_cast<uint64_t>(&guid), reinterpret_cast<uint64_t>(data), (uint64_t)0) && data[0x28];
}
bool send(int32_t inv, const Guid& guid, const Guid& parent, uint32_t slot) {
    memset(g_typeInfo, 0, sizeof g_typeInfo);
    memcpy(g_typeInfo + 0x10, &kMoveType, 8);
    memset(g_request, 0, sizeof g_request);
    const uint64_t type = reinterpret_cast<uint64_t>(g_typeInfo), one = 1;
    memcpy(g_request + 0x00, &type, 8);
    memcpy(g_request + 0x14, &guid, 16);
    memcpy(g_request + 0x24, &parent, 16);
    memcpy(g_request + 0x34, &slot, 4);
    memcpy(g_request + 0x38, &one, 8);
    __try {
        vh::invoke<uint64_t>(INV_MOVE, (uint64_t)(int64_t)inv, reinterpret_cast<uint64_t>(g_request));
        return true;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
void stop(const char* why, uint32_t item) {
    g_off = true;
    ws::log("salon slots: %08X: %s: nothing more is moved until the next start", item, why);
}

bool markTaken(int32_t inv, const Guid& parent, uint8_t kind) {
    Guid g;
    for (const Item& i : kItems) if (i.kind == kind && guidIn(inv, parent, i.id, kKinds[kind].slot, &g) && marked(inv, g)) return true;
    return false;
}
}

void tick() {
    if (g_off) return;
    const uint64_t t = ws::now();
    if (g_at >= kCount && !g_sentAt && t < g_next) return;
    const Ped me = ws::me();
    if (!ws::exists(me) || ENTITY::IS_ENTITY_DEAD(me) || ws::who(me) == "Other" || bodyhide::copyStands()) return;
    const int32_t inv = vh::invoke<int32_t>(INV_ID_FROM_PED, me);
    if (inv == -1 || inv == 0) return;
    if (inv != g_inv) {
        g_inv = inv;
        g_at = kCount;
        g_sentAt = 0;
        g_next = t + 10000;
        return;
    }
    Guid parent, was, is;
    if (!vh::invoke<bool>(INV_FIND_GUID_AT_SLOT, (uint64_t)(int64_t)inv, (uint64_t)4, reinterpret_cast<uint64_t>(&parent)) || !(parent.a || parent.b)) return;
    if (g_sentAt) {
        if (t - g_sentAt < kLookAfter) return;
        g_sentAt = 0;
        const Item& i = kItems[g_sent];
        const Kind& k = kKinds[i.kind];
        const bool old = guidIn(inv, parent, i.id, k.before, &was), there = guidIn(inv, parent, i.id, k.slot, &is);
        if (!there) return stop(old ? "the game did not move it, it is still in its old slot" : "NOT FOUND after the move", i.id);
        ++g_moved;
        ws::log("salon slots: %08X (%s) moved from %08X to %08X", i.id, k.name, k.before, k.slot);
        return;
    }
    if (g_at >= kCount) g_at = 0;
    for (int n = 0; n < kPerTick && g_at < kCount; ++n) {
        const int at = g_at++;
        const Item& i = kItems[at];
        const Kind& k = kKinds[i.kind];
        if (!guidIn(inv, parent, i.id, k.before, &was)) continue;
        alignas(16) uint8_t info[0x40] = {};
        uint32_t cls = 0;
        if (vh::invoke<bool>(ITEM_INFO, (uint64_t)i.id, reinterpret_cast<uint64_t>(info), (uint64_t)0)) memcpy(&cls, info + 4, 4);
        if (cls != k.cls) continue;
        if (guidIn(inv, parent, i.id, k.slot, &is)) continue;
        if (marked(inv, was) && markTaken(inv, parent, i.kind)) continue;
        if (!send(inv, was, parent, k.slot)) return stop("the move FAULTED (caught)", i.id);
        g_sent = at;
        g_sentAt = t;
        return;
    }
    if (g_at < kCount) return;
    g_next = t + kPassEvery;
    if (g_moved) ws::log("salon slots: %d pieces of %s are in their own slots now", g_moved, ws::who(me).c_str());
    g_moved = 0;
}
}
