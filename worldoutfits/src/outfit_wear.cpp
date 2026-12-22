// World outfits (Wardrobe Studio, Immersive version): puts an outfit on. All rights reserved.
// The spawn, clothing and task code follows Kerosene (MIT License, Copyright (c) 2026 ACDevkit and the Kerosene contributors; see LICENSE-KEROSENE.txt).
#include "outfit_wear.h"

#include <windows.h>

#include <algorithm>
#include <cstdio>
#include <cstring>

#include "outfit_wear_rules.h"
#include "shared.h"

namespace {
using wearrules::Piece;

constexpr uint64_t kWearNative = 0x33E80177B03DA5B6ull, kTakeOffNative = 0xD91AA37E72B91618ull;
constexpr uint64_t kSetNew = 0xF3C87E2F9F2FF6B1ull, kSetFree = 0x8D7FC24751107432ull, kSetAdd = 0x702229C7017811F7ull,
                   kSetRemove = 0x015459341C6A1F83ull, kSetFromClothes = 0x01905CE10F8F2159ull, kSetToSlot = 0xFE3B247C095DE5E5ull,
                   kSlotHandle = 0x0E21C2761D0FB0EBull, kActiveGet = 0x191BF9A5317725A0ull, kActiveSet = 0xD6F4C201E1AFE58Eull,
                   kKitCategory = 0xDD880D8F2B9452E2ull, kOutfitExists = 0x28E82D6395957260ull, kWearsTag = 0x71047516D733B7C2ull,
                   kCharacter = 0x6BB683FC651CCE47ull, kAnimUpdate = 0x624ADDE2767A798Dull;
constexpr uint64_t kNatives[] = {kWearNative, kTakeOffNative, kSetNew, kSetFree, kSetAdd, kSetRemove, kSetFromClothes, kSetToSlot, kSlotHandle,
                                 kActiveGet, kActiveSet, kKitCategory, kOutfitExists, kWearsTag, kCharacter, kAnimUpdate};
constexpr uint32_t kJason = 0x072B3FF4u, kLucia = 0xD058819Fu;
constexpr uint32_t kTagKind = wearrules::hash("pedappearance"), kTagArmour = 0x1868C65Du, kTagAnim = 0xBA97187Du;
constexpr uint32_t kBaseState = 0x44E21C90u;

constexpr uint32_t kStamp = 1794606036u, kImageSize = 0x0B06D000u;
struct Routine { const char* name; uint32_t rva; uint8_t n; uint8_t sig[28]; };
enum { Resolve, Meta, Key, Resident, Request, NewSet, Attach, Fill, Build, Built, Copy20, Failed_, Copy4, Nop, Elements, FirstState, kRoutines };
constexpr Routine kR[kRoutines] = {
    {"ped lookup", 0x0526E340, 6, {0x56, 0x48, 0x83, 0xEC, 0x20, 0xE8}},
    {"look lookup", 0x00FE83B0, 12, {0x89, 0xC8, 0x25, 0x00, 0x00, 0x3E, 0x00, 0x3D, 0x00, 0x00, 0x06, 0x00}},
    {"piece key", 0x01A67930, 24, {0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xEC, 0x28, 0x44, 0x89, 0xC0, 0x44, 0x89, 0xC5, 0x89, 0x11, 0x44, 0x89, 0x49, 0x04, 0x66, 0xC7, 0x41, 0x09}},
    {"piece loaded", 0x019E4DD0, 21, {0x56, 0x57, 0x48, 0x83, 0xEC, 0x28, 0x48, 0x89, 0xCE, 0x48, 0x8D, 0x7C, 0x24, 0x20, 0x48, 0x89, 0xF9, 0x48, 0x89, 0xF2, 0xE8}},
    {"piece request", 0x007A0E80, 28, {0x56, 0x57, 0x48, 0x83, 0xEC, 0x78, 0x4C, 0x89, 0xC8, 0x4C, 0x8B, 0x8C, 0x24, 0xB8, 0x00, 0x00, 0x00, 0x48, 0x89, 0xCF, 0x48, 0x8B, 0x8C, 0x24, 0xB0, 0x00, 0x00, 0x00}},
    {"new look set", 0x01AD8D40, 10, {0x56, 0x57, 0x53, 0x48, 0x83, 0xEC, 0x20, 0x48, 0x89, 0xCE}},
    {"look set from ped", 0x01AD8A60, 8, {0x41, 0xB0, 0x02, 0xE9, 0xA8, 0x03, 0x00, 0x00}},
    {"look fill", 0x02772770, 16, {0x55, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x53, 0x48, 0x81, 0xEC, 0xA8}},
    {"look build", 0x027993D0, 14, {0x41, 0x56, 0x56, 0x57, 0x53, 0x48, 0x81, 0xEC, 0x98, 0x00, 0x00, 0x00, 0x89, 0xCE}},
    {"look built", 0x0384FD20, 17, {0x56, 0x57, 0x48, 0x83, 0xEC, 0x78, 0x44, 0x8B, 0x01, 0x49, 0x81, 0xF8, 0xFF, 0xFF, 0x01, 0x00, 0x0F}},
    {"copy 20", 0x02FA9450, 9, {0x48, 0x85, 0xC9, 0x74, 0x0E, 0x8B, 0x02, 0x89, 0x01}},
    {"look failed", 0x02799220, 7, {0x8B, 0x09, 0xE9, 0x99, 0x92, 0xFD, 0xFF}},
    {"copy 4", 0x013B41F0, 10, {0x48, 0x85, 0xC9, 0x74, 0x04, 0x8B, 0x02, 0x89, 0x01, 0xC3}},
    {"nothing", 0x00004380, 1, {0xC3}},
    {"look set pieces", 0x01143140, 9, {0x56, 0x57, 0x48, 0x83, 0xEC, 0x28, 0x48, 0x8D, 0x3D}},
    {"first wear state", 0x03E464A0, 17, {0x55, 0x56, 0x57, 0x48, 0x83, 0xEC, 0x10, 0x48, 0x8D, 0x6C, 0x24, 0x10, 0x89, 0xD7, 0x48, 0x89, 0xCE}},
};
constexpr uint32_t kPedPool = 0x0ABB6918, kEcsOff = 0x9C, kModelOff = 0x20, kGenderOff = 0x264, kGenderOther = 0xF6A70676u;
constexpr uint32_t kCountOff = 0x160, kBlocksOff = 0x168, kEntrySize = 0x28, kItemOff = 0x50, kCatOff = 0x54;
constexpr int kMaxWorn = 256, kMaxPieces = 32;

struct Style { uint32_t item, state; };
struct alignas(16) ItemKey { uint8_t b[16] = {}; };
struct Delegate { const void* ctx; uint64_t invoke, copy, destroy; };
struct BuiltCtx { uint32_t ped, set; uint8_t flag, pad[3]; uint32_t ref[2]; };
static_assert(sizeof(Style) == 8 && sizeof(Delegate) == 32 && sizeof(BuiltCtx) == 0x14, "the game copies these by size");

uint64_t g_base = 0;
int g_state = 0;
bool g_faulted = false;
char g_step[200] = "not used";

template <typename... A>
void step(const char* f, A... a) { snprintf(g_step, sizeof g_step, f, a...); }
template <typename F>
F at(int r) { return reinterpret_cast<F>(g_base + kR[r].rva); }

bool readable(uint64_t p, size_t n) {
    MEMORY_BASIC_INFORMATION mi;
    for (uint64_t q = p & ~0xFFFull; q < p + n; q += 0x1000)
        if (!VirtualQuery(reinterpret_cast<void*>(q), &mi, sizeof mi) || mi.State != MEM_COMMIT ||
            (mi.Protect & (PAGE_GUARD | PAGE_NOACCESS)) || !(mi.Protect & 0xEE))
            return false;
    return p >= 0x10000;
}

bool usable(const Routine& r) {
    const uint64_t p = g_base + r.rva;
    if (!readable(p, r.n)) return false;
    uint8_t b[28];
    memcpy(b, reinterpret_cast<const void*>(p), r.n);
    if (!memcmp(b, r.sig, r.n)) return true;
    const size_t jump = b[0] == 0xE9 ? 5 : r.n > 1 && b[0] == 0xFF && b[1] == 0x25 ? 14 : 0;
    const bool hooked = jump && r.n > jump && !memcmp(b + jump, r.sig + jump, r.n - jump);
    util::log("outfit wear: %s (0x%X) %s", r.name, r.rva, hooked ? "is hooked by another mod, used through it" : "is not the one of build 1.0.2.1");
    return hooked;
}
bool ready() {
    if (g_faulted) { step("switched off after a fault"); return false; }
    if (g_state < 0) step("needs game build 1.0.2.1");
    if (g_state) return g_state > 0;
    g_base = reinterpret_cast<uint64_t>(getGameBase());
    if (!g_base) { step("the game isn't there yet"); return false; }
    g_state = -1;
    step("needs game build 1.0.2.1");
    if (!readable(g_base, 0x400)) return false;
    const uint32_t pe = *reinterpret_cast<const uint32_t*>(g_base + 0x3C);
    if (pe < 0x40 || pe > 0x1000 || !readable(g_base + pe, 0x60)) return false;
    if (*reinterpret_cast<const uint32_t*>(g_base + pe + 8) != kStamp || *reinterpret_cast<const uint32_t*>(g_base + pe + 0x50) != kImageSize) return false;
    bool ok = readable(g_base + kPedPool, 8);
    for (const Routine& r : kR) ok = usable(r) && ok;
    for (uint64_t n : kNatives)
        if (!nativeExists(n)) { util::log("outfit wear: native 0x%016llX is missing", (unsigned long long)n); ok = false; }
    if (!ok) return false;
    g_state = 1;
    return true;
}

#define GUARD_FAULT(what) __except (EXCEPTION_EXECUTE_HANDLER) { g_faulted = true; step("fault: %s (switched off)", what); return false; }

struct Body { uint64_t ped = 0, meta = 0; uint32_t gender = 0, handle = 0; };

bool body(uint64_t a, uint64_t b, Body* out) {
    alignas(16) uint64_t ref[2] = {a, b};
    __try {
        const uint64_t ped = at<uint64_t(__fastcall*)(const void*)>(Resolve)(ref);
        if (!ped) return false;
        const uint32_t ecs = *reinterpret_cast<const uint32_t*>(ped + kEcsOff);
        const uint64_t meta = ecs ? at<uint64_t(__fastcall*)(uint32_t)>(Meta)(ecs) : 0;
        const uint64_t model = *reinterpret_cast<const uint64_t*>(ped + kModelOff);
        if (!meta || !model) return false;
        const uint32_t g = *reinterpret_cast<const uint32_t*>(model + kGenderOff);

        const uint64_t pool = *reinterpret_cast<const uint64_t*>(g_base + kPedPool);
        if (!pool) return false;
        const uint64_t base = *reinterpret_cast<const uint64_t*>(pool), flags = *reinterpret_cast<const uint64_t*>(pool + 0x28);
        const uint32_t size = *reinterpret_cast<const uint32_t*>(pool + 8);
        if (!base || !size || !flags || ped < base) return false;
        const uint32_t i = uint32_t((ped - base) / size) & 0x1FFFF;
        out->ped = ped, out->meta = meta, out->gender = g != 0 && g != kGenderOther ? 1u : 0u;
        out->handle = (*reinterpret_cast<const uint32_t*>(flags + uint64_t(i) * 4) & 0xFFFE0000u) | i;
        return true;
    } GUARD_FAULT("reading the character")
}
bool wornRaw(uint64_t meta, Piece* out, int* n) {
    __try {
        const uint32_t count = *reinterpret_cast<const uint32_t*>(meta + kCountOff);
        if (count > uint32_t(kMaxWorn)) { step("the worn list is unreadable"); return false; }
        for (uint32_t i = 0; i < count; ++i) {
            const uint64_t entry = *reinterpret_cast<const uint64_t*>(meta + kBlocksOff + uint64_t(i / 3) * 8) + uint64_t(i % 3) * kEntrySize;
            const uint64_t def = *reinterpret_cast<const uint64_t*>(entry);
            out[i] = def ? Piece{*reinterpret_cast<const uint32_t*>(def + kItemOff), *reinterpret_cast<const uint32_t*>(def + kCatOff)} : Piece{0, 0};
        }
        *n = int(count);
        return true;
    } GUARD_FAULT("reading the worn pieces")
}

bool firstState(uint32_t item, uint32_t* state) {
    __try {
        at<void(__fastcall*)(uint32_t*, uint32_t)>(FirstState)(state, item);
        return true;
    } GUARD_FAULT("asking for a wear state")
}
bool makeKey(uint32_t item, uint32_t state, uint32_t gender, ItemKey* key) {
    __try {
        at<uint8_t*(__fastcall*)(uint8_t*, uint32_t, uint32_t, uint32_t)>(Key)(key->b, item, gender, state);
        key->b[10] = 0x0F;
        uint32_t got = 0;
        memcpy(&got, key->b, 4);
        return got == item;
    } GUARD_FAULT("making a piece key")
}
bool loaded(const ItemKey* key, bool* yes) {
    __try {
        *yes = at<uint8_t(__fastcall*)(const uint8_t*)>(Resident)(key->b) != 0;
        return true;
    } GUARD_FAULT("asking for a loaded piece")
}
bool request(const ItemKey* key) {
    alignas(16) uint8_t out[16] = {};
    alignas(16) float pos[4] = {};
    alignas(16) Delegate none[2] = {};
    __try {
        at<void*(__fastcall*)(uint8_t*, const uint8_t*, uint32_t, const float*, const Delegate*, const Delegate*)>(Request)(out, key->b, 0, pos, &none[0], &none[1]);
        return true;
    } GUARD_FAULT("loading a piece")
}

bool setPieces(uint32_t set, Style* out, int* n) {
    *n = 0;
    __try {
        const uint64_t list = at<uint64_t(__fastcall*)(uint32_t)>(Elements)(set);
        if (!list) return true;
        const uint32_t count = *reinterpret_cast<const uint32_t*>(list + 4);
        const Style* data = *reinterpret_cast<const Style* const*>(list + 8);
        if (count > uint32_t(kMaxWorn) || (count && !data)) return true;
        for (uint32_t i = 0; i < count; ++i) out[i] = data[i];
        *n = int(count);
        return true;
    } GUARD_FAULT("reading a look set")
}
uint64_t cell(Style s) { return uint64_t(s.item) | uint64_t(s.state) << 32; }

bool outfitPieces(uint32_t outfit, Style* out, int* n) {
    *n = 0;
    __try {
        if (!vh::invoke<bool>(kOutfitExists, 0, outfit)) return true;
        const uint32_t set = vh::invoke<uint32_t>(kSetNew);
        if (set == 0xFFFFFFFFu) return true;
        vh::invoke<void>(kSetAdd, set, cell({outfit, kBaseState}));
        const bool ok = setPieces(set, out, n);
        vh::invoke<void>(kSetFree, set);
        return ok;
    } GUARD_FAULT("reading the outfit")
}

struct Plan {
    Body body;
    uint32_t outfit = 0;
    Style pieces[kMaxPieces];
    uint32_t off[kMaxWorn];
    Style base[kMaxWorn];
    int nPieces = 0, nOff = 0, nBase = 0;
    int back = 0;
};
bool holds(const Style* s, int n, uint32_t item) {
    for (int i = 0; i < n; ++i)
        if (s[i].item == item) return true;
    return false;
}

bool dress(Plan* p) {
    uint32_t set = 0xFFFFFFFFu;
    const auto fill = at<uint64_t(__fastcall*)(uint32_t, uint64_t, const Style*, uint64_t, uint64_t, uint32_t)>(Fill);
    Style have[kMaxWorn];
    int n = 0;
    __try {
        uint8_t existed = 0;
        at<uint64_t(__fastcall*)(uint32_t*, uint8_t*, uint8_t)>(NewSet)(&set, &existed, 2);
        if ((set & 0xFFFF) == 0xFFFF) { step("the game has no look set free"); return false; }
        if (!at<uint8_t(__fastcall*)(uint64_t, uint32_t)>(Attach)(p->body.ped, set)) {
            vh::invoke<void>(kSetFree, set);
            step("the worn look wasn't copied");
            return false;
        }
        for (int i = 0; i < p->nOff; ++i) vh::invoke<bool>(kSetRemove, set, p->off[i]);
        for (int i = 0; i < p->nBase; ++i) vh::invoke<bool>(kSetAdd, set, cell(p->base[i]));
        if (p->outfit) {
            Style whole{p->outfit, kBaseState};
            fill(set, p->body.ped, &whole, 0, 0, 0x80);
        } else {

            for (int i = 0; i < p->nPieces; ++i) vh::invoke<bool>(kSetAdd, set, cell(p->pieces[i]));
            for (int i = 0; i < p->nPieces; ++i) fill(set, p->body.ped, &p->pieces[i], 0, 0, 0);

            if (!setPieces(set, have, &n)) return false;
            for (int i = 0; i < p->nPieces; ++i)
                if (!holds(have, n, p->pieces[i].item)) vh::invoke<bool>(kSetAdd, set, cell(p->pieces[i]));
            fill(set, p->body.ped, nullptr, 0, 0, 0x80);
        }

        if (!setPieces(set, have, &n)) return false;
        for (int i = 0; i < p->nOff; ++i)
            if (holds(have, n, p->off[i])) p->off[i] = 0, ++p->back;
        const BuiltCtx built{p->body.handle, set, 0, {0, 0, 0}, {0, 0}};
        const uint32_t failed = set;
        const uint64_t nop = g_base + kR[Nop].rva;
        const Delegate onBuilt{&built, g_base + kR[Built].rva, g_base + kR[Copy20].rva, nop};
        const Delegate onFailed{&failed, g_base + kR[Failed_].rva, g_base + kR[Copy4].rva, nop};
        if (!at<uint8_t(__fastcall*)(uint32_t, uint8_t, const Delegate*, const Delegate*)>(Build)(set, 1, &onBuilt, &onFailed)) {
            vh::invoke<void>(kSetFree, set);
            step("the game didn't start building the look");
            return false;
        }
        return true;
    } GUARD_FAULT("dressing")
}
bool wearOne(const Ped& ped, const ItemKey* key) {
    __try {
        uint64_t lo;
        uint32_t hi;
        memcpy(&lo, key->b, 8), memcpy(&hi, key->b + 8, 4);
        return vh::invoke<BOOL>(kWearNative, ped, lo, hi, TRUE) != FALSE;
    } GUARD_FAULT("wearing one piece")
}
bool removeOne(const Ped& ped, uint32_t item) {
    __try {
        vh::invoke<void>(kTakeOffNative, ped, item);
        return true;
    } GUARD_FAULT("taking one piece off")
}
bool wearsTag(const Ped& ped, uint32_t tag, bool* yes) {
    __try {
        *yes = vh::invoke<bool>(kWearsTag, ped, kTagKind, tag);
        return true;
    } GUARD_FAULT("asking for a tag")
}

bool baseLook(uint32_t who, Style* out, uint32_t* cats, int* n) {
    *n = 0;
    __try {
        const uint32_t set = vh::invoke<uint32_t>(kSlotHandle, who, wearrules::kBaseSlot);
        if (set == 0xFFFFFFFFu) return true;
        if (!setPieces(set, out, n)) return false;
        for (int i = 0; i < *n; ++i) cats[i] = vh::invoke<uint32_t>(kKitCategory, out[i].item);
        return true;
    } GUARD_FAULT("reading the base look")
}
uint32_t kitCategory(uint32_t item) {
    __try { return vh::invoke<uint32_t>(kKitCategory, item); } __except (EXCEPTION_EXECUTE_HANDLER) { g_faulted = true; return 0; }
}
uint32_t character() {
    __try {
        const uint32_t c = vh::invoke<uint32_t>(kCharacter, 0);
        return c == kJason || c == kLucia ? c : 0u;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return 0; }
}

bool store(const Ped& ped, uint32_t who, uint32_t* was) {
    __try {
        *was = vh::invoke<uint32_t>(kActiveGet, who, false);
        if (!wearrules::everyday(*was)) return false;
        const uint32_t set = vh::invoke<uint32_t>(kSetNew);
        if (set == 0xFFFFFFFFu) return false;
        const bool ok = vh::invoke<bool>(kSetFromClothes, ped, set) && vh::invoke<bool>(kSetToSlot, who, set, wearrules::kWornSlot);
        vh::invoke<void>(kSetFree, set);
        if (ok && *was != wearrules::kWornSlot) {
            const uint32_t temporary = vh::invoke<uint32_t>(kActiveGet, who, true);
            if (temporary == *was) vh::invoke<void>(kActiveSet, who, wearrules::kWornSlot, true);
            vh::invoke<void>(kActiveSet, who, wearrules::kWornSlot, false);
        }
        return ok;
    } GUARD_FAULT("storing the look")
}
void animUpdate(const Ped& ped) {
    __try { vh::invoke<void>(kAnimUpdate, ped); } __except (EXCEPTION_EXECUTE_HANDLER) { g_faulted = true; }
}

constexpr double kLoadFor = 8.0, kBuildFor = 5.0, kRepairFor = 4.0, kSteadyFor = 0.5, kAskEvery = 1.0, kLookEvery = 0.1;

struct Load {
    std::vector<uint32_t> items;
    uint32_t outfit = 0;
    uint32_t whole = 0;
    std::vector<Style> pieces;
    std::vector<ItemKey> keys;
    double nextAsk = 0;
};
struct Run {
    WearState state = WearState::Idle;
    Ped ped;
    uint32_t who = 0;
    Load load;
    std::vector<uint32_t> want, off;
    double since = 0, nextLook = 0, steadySince = 0;
    bool repaired = false, anim = false, stored = false;
} g_run;
Load g_pre;
Ped g_prePed;

std::string names(const std::vector<uint32_t>& v) {
    std::string s;
    for (uint32_t i : v) s += util::fmt(s.empty() ? "%08X" : " %08X", i);
    return s.empty() ? "none" : s;
}
bool there(const Ped& p) { return p.valid() && ENTITY::DOES_ENTITY_EXIST(p); }

bool prepare(const Ped& ped, const std::vector<uint32_t>& items, uint32_t outfit, Load* out) {
    if (!ready()) return false;
    if (items.empty() || items.size() > size_t(kMaxPieces)) { step("%d pieces", int(items.size())); return false; }
    Body b;
    if (!there(ped) || !body(ped.a, ped.b, &b)) { if (!g_faulted) step("no character to dress"); return false; }
    Load l;
    l.items = items, l.outfit = outfit;
    for (uint32_t i : items) l.pieces.push_back({i, 0});
    if (outfit) {
        std::vector<Style> own(kMaxWorn);
        int n = 0;
        if (!outfitPieces(outfit, own.data(), &n)) return false;
        own.resize(size_t(n));
        size_t found = 0, left = 0;
        for (Style& p : l.pieces) {
            const auto o = std::find_if(own.begin(), own.end(), [&](const Style& x) { return x.item == p.item; });
            if (o != own.end()) p.state = o->state, ++found;
            else if (!wearrules::nails(kitCategory(p.item))) ++left;
        }
        if (n && !left && found == own.size()) l.whole = outfit;
        else util::log("outfit wear: outfit %08X has %d pieces in the game, %d of our %d: worn piece by piece", outfit, n, int(found), int(items.size()));
    }
    for (Style& p : l.pieces) {
        ItemKey k;
        if (!p.state && !firstState(p.item, &p.state)) return false;
        if (!p.state) { step("piece %08X is not among the game's clothes", p.item); return false; }
        if (!makeKey(p.item, p.state, b.gender, &k)) {
            if (!g_faulted) step("piece %08X is not made for this body", p.item);
            return false;
        }
        l.keys.push_back(k);
    }
    *out = std::move(l);
    return true;
}

bool ask(Load* l, int* left) {
    const bool again = util::now() >= l->nextAsk;
    *left = 0;
    for (const ItemKey& k : l->keys) {
        bool yes = false;
        if (!loaded(&k, &yes)) return false;
        if (yes) continue;
        ++*left;
        if (again && !request(&k)) return false;
    }
    if (again) l->nextAsk = util::now() + kAskEvery;
    return true;
}
bool wornNow(const Ped& ped, std::vector<Piece>* out) {
    Body b;
    if (!body(ped.a, ped.b, &b)) return false;
    out->assign(kMaxWorn, Piece{0, 0});
    int n = 0;
    if (!wornRaw(b.meta, out->data(), &n)) return false;
    out->resize(size_t(n));
    return true;
}
WearState end(WearState s) {
    util::log("outfit wear: %s, %s", s == WearState::Done ? "done" : "failed", g_step);
    g_run.state = WearState::Idle;
    return s;
}
void go(WearState s) { g_run.state = s, g_run.since = util::now(), g_run.nextLook = 0; }

bool startDressing() {
    Run& r = g_run;
    std::vector<Piece> worn;
    bool armour = false;
    if (!wornNow(r.ped, &worn) || !wearsTag(r.ped, kTagArmour, &armour) || !wearsTag(r.ped, kTagAnim, &r.anim)) {
        if (!g_faulted) step("the character's look can't be read");
        return false;
    }
    std::vector<Style> own(kMaxWorn);
    std::vector<uint32_t> cats(kMaxWorn), baseItems;
    std::vector<Piece> base;
    int n = 0;
    if (r.who && !baseLook(r.who, own.data(), cats.data(), &n)) return false;
    for (int i = 0; i < n; ++i) base.push_back({own[size_t(i)].item, cats[size_t(i)]}), baseItems.push_back(own[size_t(i)].item);
    r.off = wearrules::takeOff(worn, r.load.items, baseItems, armour);
    const std::vector<Piece> back = wearrules::backOn(base, worn, r.off);
    if (r.off.size() > size_t(kMaxWorn)) r.off.resize(size_t(kMaxWorn));
    r.want.clear();
    for (uint32_t i : r.load.items)
        if (!wearrules::nails(kitCategory(i))) r.want.push_back(i);
    Plan p;
    if (!body(r.ped.a, r.ped.b, &p.body)) return false;
    p.outfit = r.load.whole;
    for (const Style& s : r.load.pieces) p.pieces[p.nPieces++] = s;
    for (uint32_t i : r.off) p.off[p.nOff++] = i;
    std::vector<uint32_t> backItems;
    for (int i = 0; i < n; ++i)
        for (const Piece& b : back)
            if (b.item == own[size_t(i)].item) { p.base[p.nBase++] = own[size_t(i)], backItems.push_back(b.item); break; }
    const bool ok = dress(&p);
    util::log("outfit wear: %d pieces on (%s), %d of %d worn off: %s%s; own parts put back: %s", p.nPieces, p.outfit ? "as the game's outfit" : "piece by piece", p.nOff,
              int(worn.size()), names(r.off).c_str(), armour ? ", body armour stays" : "", names(backItems).c_str());
    if (p.back) {
        std::string kept;
        for (size_t i = 0; i < r.off.size(); ++i)
            if (!p.off[i]) kept += util::fmt(" %08X", r.off[i]), r.off[i] = 0;
        r.off.erase(std::remove(r.off.begin(), r.off.end(), 0u), r.off.end());
        util::log("outfit wear: the game kept for a bare place:%s", kept.c_str());
    }
    return ok;
}
}

bool wearBegin(const Ped& ped, const std::vector<uint32_t>& items, uint32_t outfit) {
    if (g_run.state != WearState::Idle) { util::log("outfit wear: asked for another one while still at it"); return false; }
    Run r;
    r.ped = ped;
    if (g_pre.keys.size() && g_prePed == ped && g_pre.items == items && g_pre.outfit == outfit && ready()) r.load = g_pre;
    else if (!prepare(ped, items, outfit, &r.load)) return false;
    r.who = ped == PLAYER::PLAYER_PED_ID() ? character() : 0;
    r.load.nextAsk = 0;
    g_run = std::move(r);
    go(WearState::Loading);
    step("loading");
    return true;
}

WearState wearUpdate() {
    Run& r = g_run;
    if (r.state == WearState::Idle) return WearState::Idle;
    if (g_faulted) return end(WearState::Failed);
    if (!there(r.ped)) { step("the character is gone"); return end(WearState::Failed); }
    const double now = util::now(), t = now - r.since;

    if (r.state == WearState::Loading) {
        if (now < r.nextLook) return r.state;
        r.nextLook = now + kLookEvery;
        int left = 0;
        if (!ask(&r.load, &left)) return end(WearState::Failed);
        if (left && t < kLoadFor) { step("loading, %d of %d to go", left, int(r.load.keys.size())); return r.state; }

        util::log("outfit wear: loaded after %.1f s, %d missing", t, left);
        if (!startDressing()) return end(WearState::Failed);
        go(WearState::Dressing);
        step("dressing");
        return r.state;
    }

    if (now < r.nextLook) return r.state;
    r.nextLook = now + kLookEvery;
    std::vector<Piece> worn;
    if (!wornNow(r.ped, &worn)) {
        if (!g_faulted && t < kBuildFor) return r.state;
        if (!g_faulted) step("the look can't be read after dressing");
        return end(WearState::Failed);
    }
    const std::vector<uint32_t> miss = wearrules::missing(worn, r.want);
    std::vector<uint32_t> old;
    for (uint32_t i : r.off)
        if (std::any_of(worn.begin(), worn.end(), [i](const Piece& p) { return p.item == i; })) old.push_back(i);
    if (!miss.empty() || !old.empty()) {
        r.steadySince = 0;
        if (t < (r.repaired ? kRepairFor : kBuildFor)) return r.state;
        if (r.repaired || miss.size() == r.want.size()) {
            step("not on: %s; still on: %s", names(miss).c_str(), names(old).c_str());
            return end(WearState::Failed);
        }
        util::log("outfit wear: after the build not on: %s; still on: %s. One by one", names(miss).c_str(), names(old).c_str());
        for (uint32_t i : old)
            if (!removeOne(r.ped, i)) return end(WearState::Failed);
        for (size_t k = 0; k < r.load.pieces.size(); ++k)
            if (std::find(miss.begin(), miss.end(), r.load.pieces[k].item) != miss.end() && !wearOne(r.ped, &r.load.keys[k]) && g_faulted)
                return end(WearState::Failed);
        r.repaired = true;
        go(WearState::Dressing);
        step("dressing, piece by piece");
        return r.state;
    }
    if (!r.steadySince) r.steadySince = now;
    if (now - r.steadySince < kSteadyFor) return r.state;

    bool anim = false;
    if (wearsTag(r.ped, kTagAnim, &anim) && (anim || r.anim)) animUpdate(r.ped);

    uint32_t was = 0;
    if (r.who && r.ped == PLAYER::PLAYER_PED_ID() && character() == r.who) r.stored = store(r.ped, r.who, &was);
    if (!g_faulted) {
        if (r.stored) step("worn and stored after %.1f s (active outfit was %08X)", t, was);
        else step("worn, not stored (active outfit %08X)", was);
    }
    return end(WearState::Done);
}

void wearAbort() {
    if (g_run.state == WearState::Idle) return;
    step(g_run.state == WearState::Loading ? "stopped before anything changed" : "stopped while the game was dressing; not stored");
    util::log("outfit wear: %s", g_step);
    g_run.state = WearState::Idle;
}
const char* wearStep() { return g_step; }
bool wearStored() { return g_run.stored; }

void wearPreload(const Ped& ped, const std::vector<uint32_t>& items, uint32_t outfit) {
    static double next = 0;
    if (items.empty()) { g_pre = Load{}; next = 0; return; }
    if (g_run.state != WearState::Idle || g_faulted || util::now() < next) return;
    next = util::now() + kAskEvery;
    if (g_pre.items != items || g_pre.outfit != outfit || g_prePed != ped) {
        g_prePed = ped;
        g_pre = Load{};
        if (!prepare(ped, items, outfit, &g_pre)) {
            next = util::now() + 10.0;
            return;
        }
    }
    int left = 0;
    ask(&g_pre, &left);
}
