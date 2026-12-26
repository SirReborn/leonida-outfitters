// Wardrobe Studio: brows, lashes and body hair bought before they had a slot of their own move into it. All rights reserved.

#include "slotmove.h"

#include <cstring>

#include "bodyhide.h"
#include "common.h"
#include "onepiece.h"
#include "takeoff.h"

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
constexpr uint64_t kPassEvery = 30000, kSoon = 2000, kAfterSwitch = 3000, kLookAfter = 1000;
constexpr int kPerTick = 10;

constexpr uint64_t INV_CHILDREN = 0x60C53ABAFCC11B47ull;
constexpr uint64_t INV_CHILD = 0x4DA0A53541FEDA8Eull;
constexpr uint64_t INV_TAKE_OUT = 0x57630A15EAAA0AC4ull;
constexpr uint64_t kTakeOutType = 0x5C1D1191FBC36CF7ull;
constexpr uint32_t kUsed = 0x518E5C1Cu, kWardrobe = 0x350BCC77u;
constexpr uint64_t kSpareFor = 3000, kGoneAfter = 300;
constexpr int kMostChildren = 200;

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
    g_at = kCount;
    ws::log("salon slots: %08X: %s: nothing more is moved until the next start", item, why);
}

bool markTaken(int32_t inv, const Guid& parent, uint8_t kind) {
    Guid g;
    for (const Item& i : kItems) if (i.kind == kind && guidIn(inv, parent, i.id, kKinds[kind].slot, &g) && marked(inv, g)) return true;
    return false;
}

constexpr Kind kAlso[] = {{"toenails", 0x33F2E126u, 0x6D815602u, 0}, {"chest hair", 0x2282608Fu, 0xDA736954u, 0}};
constexpr int kOwnKinds = int(sizeof kKinds / sizeof kKinds[0]), kAllKinds = kOwnKinds + int(sizeof kAlso / sizeof kAlso[0]);
const Kind& kindAt(int i) { return i < kOwnKinds ? kKinds[i] : kAlso[i - kOwnKinds]; }

struct Seen { bool spare = false; uint32_t worn = 0; };
Seen g_seen[kAllKinds];
int g_lookAt = 0;
int g_kindAt = kAllKinds, g_spareKind = 0, g_taken = 0;
onepiece::Entry g_spare{};
uint32_t g_worn = 0;
uint64_t g_seenAt = 0, g_outAt = 0;
bool g_soon = false;
bool g_keepAll = false;

std::vector<onepiece::Entry> entries(int32_t inv, const Ped& me, const Guid& parent, const Kind& k) {
    std::vector<onepiece::Entry> all;
    static unsigned worn[512];
    int n = -1;
    takeoff::trueMarks(true);
    for (const uint32_t slot : {k.slot, k.before}) {
        if (!slot) continue;
        Guid in = parent;
        const int count = vh::invoke<int>(INV_CHILDREN, (uint64_t)(int64_t)inv, reinterpret_cast<uint64_t>(&in), (uint64_t)slot);
        for (int i = 0; i < count && i < kMostChildren; ++i) {
            alignas(16) uint8_t data[0x80] = {}, info[0x40] = {};
            in = parent;
            if (!vh::invoke<bool>(INV_CHILD, (uint64_t)(int64_t)inv, reinterpret_cast<uint64_t>(&in), (uint64_t)slot, (uint64_t)i, reinterpret_cast<uint64_t>(data))) continue;
            onepiece::Entry e;
            uint32_t cls = 0, kit = 0;
            memcpy(&e.a, data, 8), memcpy(&e.b, data + 8, 8), memcpy(&e.item, data + 0x10, 4);
            e.marked = data[0x28] != 0;
            if (!e.item || !vh::invoke<bool>(ITEM_INFO, (uint64_t)e.item, reinterpret_cast<uint64_t>(info), (uint64_t)0)) continue;
            memcpy(&cls, info + 4, 4), memcpy(&kit, info + 0x18, 4);
            if (cls != k.cls) continue;
            if (n < 0) n = takeoff::wornKits(me, worn, 512);
            for (int w = 0; w < n; ++w) e.body = e.body || worn[w] == (kit ? kit : e.item);
            all.push_back(e);
        }
    }
    takeoff::trueMarks(false);
    return all;
}
bool there(int32_t inv, const onepiece::Entry& e) {
    Guid g{e.a, e.b};
    alignas(16) uint8_t data[0x80] = {};
    return vh::invoke<bool>(INV_GET_ITEM, (uint64_t)(int64_t)inv, reinterpret_cast<uint64_t>(&g), reinterpret_cast<uint64_t>(data), (uint64_t)0);
}
bool takeOut(int32_t inv, const onepiece::Entry& e) {
    memset(g_typeInfo, 0, sizeof g_typeInfo);
    memcpy(g_typeInfo + 0x10, &kTakeOutType, 8);
    memset(g_request, 0, sizeof g_request);
    const uint64_t type = reinterpret_cast<uint64_t>(g_typeInfo), one = 1;
    memcpy(g_request + 0x00, &type, 8);
    memcpy(g_request + 0x08, &kUsed, 4);
    memcpy(g_request + 0x10, &kWardrobe, 4);
    memcpy(g_request + 0x14, &e.item, 4);
    memcpy(g_request + 0x18, &e.a, 8);
    memcpy(g_request + 0x20, &e.b, 8);
    memcpy(g_request + 0x28, &one, 8);
    __try {
        vh::invoke<uint64_t>(INV_TAKE_OUT, (uint64_t)(int64_t)inv, reinterpret_cast<uint64_t>(g_request));
        return true;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
void keepAll(const char* why, uint32_t item) {
    g_keepAll = true;
    g_spare = {};
    g_outAt = 0;
    g_kindAt = kAllKinds;
    ws::log("salon slots: %08X: %s: nothing more is taken out until the next start", item, why);
}

bool oneOfEach(int32_t inv, const Ped& me, const Guid& parent, uint64_t t) {
    if (g_keepAll) return false;
    if (g_outAt) {
        if (t - g_outAt < kGoneAfter) return true;
        g_outAt = 0;
        if (there(inv, g_spare)) return keepAll("the game did not take it out", g_spare.item), false;
        ++g_taken;
        ws::log("salon slots: %08X (%s) is out: not worn, %08X is. As in the game one of a kind is owned, and this one can be chosen again", g_spare.item, kindAt(g_spareKind).name, g_worn);
        g_spare = {};
        return true;
    }
    const auto wornOf = [](const std::vector<onepiece::Entry>& all) {
        uint32_t worn = 0;
        for (const onepiece::Entry& e : all) if (e.body) worn = e.item;
        return worn;
    };
    if (g_lookAt < kAllKinds) {
        const std::vector<onepiece::Entry> all = entries(inv, me, parent, kindAt(g_lookAt));
        g_seen[g_lookAt] = {onepiece::spare(all) >= 0, wornOf(all)};
        if (++g_lookAt < kAllKinds) return true;
        g_seenAt = t;
        for (const Seen& s : g_seen) if (s.spare) return true;
        g_kindAt = kAllKinds;
        return false;
    }
    if (t - g_seenAt < kSpareFor) return true;
    if (!g_seen[g_kindAt].spare) return ++g_kindAt < kAllKinds;
    const std::vector<onepiece::Entry> all = entries(inv, me, parent, kindAt(g_kindAt));
    const int i = onepiece::spare(all);
    const bool same = wornOf(all) == g_seen[g_kindAt].worn;
    if (i < 0 || !same) {
        if (!same) g_soon = true;
        return ++g_kindAt < kAllKinds;
    }
    g_spare = all[i];
    g_spareKind = g_kindAt;
    g_worn = wornOf(all);
    if (!takeOut(inv, g_spare)) return keepAll("the take-out FAULTED (caught)", g_spare.item), false;
    g_outAt = t;
    return true;
}
}

void tick() {
    if (g_off && g_keepAll) return;
    const uint64_t t = ws::now();
    const bool tidying = !g_keepAll && g_kindAt < kAllKinds;
    if (g_at >= kCount && !g_sentAt && !tidying && t < g_next) return;
    const Ped me = ws::me();
    if (!ws::exists(me) || ENTITY::IS_ENTITY_DEAD(me) || ws::who(me) == "Other" || bodyhide::copyStands()) return;
    const int32_t inv = vh::invoke<int32_t>(INV_ID_FROM_PED, me);
    if (inv == -1 || inv == 0) return;
    if (inv != g_inv) {
        g_inv = inv;
        g_at = kCount;
        g_sentAt = 0;
        g_outAt = 0;
        g_spare = {};
        g_kindAt = kAllKinds;
        g_next = t + kAfterSwitch;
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
    if (tidying) {
        if (oneOfEach(inv, me, parent, t)) return;
        if (g_taken) ws::log("salon slots: %d spare pieces of %s taken out", g_taken, ws::who(me).c_str());
        g_taken = 0;
        g_next = t + (g_soon ? kSoon : kPassEvery);
        g_soon = false;
        return;
    }
    if (g_at >= kCount) g_at = g_off ? kCount : 0;
    for (int n = 0; n < kPerTick && g_at < kCount; ++n) {
        const int at = g_at++;
        const Item& i = kItems[at];
        const Kind& k = kKinds[i.kind];
        if (!k.before) { --n; continue; }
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
    g_lookAt = 0;
    g_soon = false;
    g_kindAt = g_keepAll ? kAllKinds : 0;
    if (g_moved) ws::log("salon slots: %d pieces of %s are in their own slots now", g_moved, ws::who(me).c_str());
    g_moved = 0;
}
}
