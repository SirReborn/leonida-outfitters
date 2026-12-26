// Wardrobe Studio: the character's own body does not show through mannequin halves, ghost pieces and the Merman tail.
// All rights reserved.

// The game's way is that the body part is not worn at all (the Merman in the game's files has no legs). While such a piece is
// worn, the parts under it are taken off: on the player, and on the copy of the player that the wardrobe shows. They go back
// on, by the same key, when the piece comes off. What is off is written to WardrobeStudio_body.txt BEFORE it goes, so it also
// comes back after a restart.
// While the wardrobe is open the player is kept complete, because the game builds its looks from the player. It copies the
// look when it opens, so what was missing then (base) is put back on every look until it closes.
// (hide_body in the ini; with 0 nothing is taken off any more, and what still is off goes back on)
// The load call follows Kerosene (MIT), src\metaped.cpp.
#include "bodyhide.h"
#include "facekeep.h"
#include "facelog.h"
#include "salon.h"

#include <algorithm>
#include <cstdio>
#include <cstring>
#include <iterator>
#include <share.h>
#include <string>
#include <vector>

#include "common.h"
#include "config.h"

namespace bodyhide {
namespace {
constexpr uint32_t kImageSize = 0x0B06D000u;
constexpr uint64_t kWear = 0x33E80177B03DA5B6ull, kTakeOff = 0xD91AA37E72B91618ull;
constexpr uint64_t kResolveRva = 0x0526E340, kMetaRva = 0x00FE83B0, kResidentRva = 0x019E4DD0, kRequestRva = 0x007A0E80, kKeyRva = 0x01A67930;
const uint8_t kResolveSig[] = {0x56, 0x48, 0x83, 0xEC, 0x20, 0xE8};
const uint8_t kMetaSig[] = {0x89, 0xC8, 0x25, 0x00, 0x00, 0x3E, 0x00, 0x3D, 0x00, 0x00, 0x06, 0x00};
const uint8_t kResidentSig[] = {0x56, 0x57, 0x48, 0x83, 0xEC, 0x28, 0x48, 0x89, 0xCE, 0x48, 0x8D, 0x7C, 0x24, 0x20};
const uint8_t kKeySig[] = {0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xEC, 0x28, 0x44, 0x89, 0xC0, 0x44, 0x89, 0xC5,
                           0x89, 0x11, 0x44, 0x89, 0x49, 0x04, 0x66, 0xC7, 0x41, 0x09};
constexpr uint64_t kHandleOfRva = 0x01FBBAC0, kPedPoolRva = 0x0ABB6918;
const uint8_t kHandleOfSig[] = {0x56, 0x57, 0x53, 0x48, 0x83, 0xEC, 0x20, 0xC5, 0xF8, 0x57, 0xC0, 0x44, 0x89, 0xC3, 0x48, 0x89, 0xD6, 0x48, 0x89, 0xCF, 0xC5, 0xF8, 0x11, 0x02};
const uint8_t kRequestSig[] = {0x56, 0x57, 0x48, 0x83, 0xEC, 0x78, 0x4C, 0x89, 0xC8, 0x4C, 0x8B, 0x8C, 0x24, 0xB8, 0x00};

const uint32_t kUpperPieces[] = {
    0x27309E64u, 0x3988C314u, 0x7EB9CD81u, 0x1576FAF1u, 0x87F47C30u, 0x9D685C87u, 0x3FAA45E4u, 0xB998216Eu,
    0x72D351EEu, 0x563698B5u, 0xA49A357Bu, 0x2BC69E1Du, 0x165AF336u, 0x089D57BBu, 0x39693962u, 0x35F5F3C8u,
    0x26BE5555u, 0x6A3ADC51u, 0xFF930703u, 0x2363CEA4u, 0x3C58DE3Au, 0xEAE9BB5Du, 0xF6FC5382u, 0xC93853D9u,
    0x6BF64949u, 0x5ED8AF0Eu, 0xD17CEED3u, 0x00B166ECu, 0xEAB8D996u,
};
const uint32_t kNipplePieces[] = {
    0x27309E64u, 0x3988C314u, 0x7EB9CD81u, 0x1576FAF1u, 0x87F47C30u, 0x9D685C87u, 0x3FAA45E4u, 0xB998216Eu,
    0x72D351EEu, 0x563698B5u, 0xA49A357Bu, 0x2BC69E1Du, 0x165AF336u, 0x089D57BBu, 0x39693962u, 0x35F5F3C8u,
    0x26BE5555u, 0x6A3ADC51u, 0xFF930703u, 0x2363CEA4u, 0x3C58DE3Au, 0xEAE9BB5Du, 0xF6FC5382u, 0xC93853D9u,
    0x6BF64949u, 0x5ED8AF0Eu, 0xD17CEED3u, 0x00B166ECu, 0xEAB8D996u,
    0xAC3375C0u, 0x6E835CDAu, 0xB4B725E6u, 0xD1A1C235u, 0x48199E7Au,
};
const uint32_t kLowerPieces[] = {
    0xA199E3F2u, 0x96D7CE6Eu, 0xB2338525u, 0xDDBD5C38u, 0x8D271EBDu, 0xA27B4965u, 0xB75D7329u, 0x15D7B96Au,
    0x8CD6A746u, 0xFFC303D7u, 0x8A8F4553u, 0xE819DDEFu, 0x340F4A1Au, 0x7FAAFF9Cu, 0x63A847A7u, 0x9C12386Au,
    0xB2296498u, 0x72BAE5CCu, 0x24675CD2u, 0x61434371u, 0x1791911Fu, 0x0B6278B9u, 0x255AACB1u, 0xC0AA1555u,
    0x83281B06u, 0xD5763C78u,
};

const uint32_t kLowerLucia[] = {
    0x340F4A1Au, 0x7FAAFF9Cu, 0x63A847A7u, 0x9C12386Au, 0xB2296498u, 0x72BAE5CCu, 0x24675CD2u, 0x61434371u,
    0x1791911Fu, 0x0B6278B9u, 0x255AACB1u, 0xC0AA1555u,
};
const uint32_t kTailPieces[] = {0x8A8F4553u};

const uint32_t kCatUpper[] = {0x3817131Du}, kCatLower[] = {0x44925BFDu}, kCatLegHair[] = {0x904BB7CEu}, kCatLegLayer[] = {0x8C8F5410u}, kCatChestHair[] = {0x775184B7u}, kCatGenitals[] = {0x2A7A13A4u};
const uint32_t kCatNipples[] = {0x560BFB65u}, kCatGenitalsLucia[] = {0xC8BC4E01u}, kCatBodyHair[] = {0xA228CC57u};
const uint32_t kCatFootwear[] = {0xD7C6BADDu, 0xC694E875u, 0xF861E7CAu, 0x777EC6EFu, 0x2393DFC8u, 0xABDEF141u};
const uint32_t kCatSocks[] = {0x7B420F92u, 0x0F8C1911u, 0x6034E61Eu};

struct Key { uint64_t lo = 0; uint32_t hi = 0; };
struct Piece { uint32_t item = 0, cat = 0; Key key; uint32_t form = 0; };
struct Half {
    const char* name; const uint32_t* cats; size_t catCount; const uint32_t* list; size_t count;
    Piece off;
    Piece base;
    Piece known;
    uint64_t offAt = 0, next = 0, freeSince = 0;
    int tries = 0, puts = 0;
    bool footwear() const { return has(0xD7C6BADDu) || has(0x7B420F92u); }
    bool small() const { return !footwear() && !has(0x3817131Du) && !has(0x44925BFDu); }
    bool has(uint32_t cat) const { return std::find(cats, cats + catCount, cat) != cats + catCount; }
    bool seenGone = false, gaveUp = false, gaveUpBack = false;
    uint32_t waiting = 0;
    bool wearTried = false, wearOk = false;
    bool touched = false;
};
constexpr int kParts = 11;
struct Player {
    uint32_t id; const char* name;
    Half half[kParts];
    bool preview = false;
    std::string face;
    uint64_t clothes = 0;
    facekeep::OnPlayer<Piece> keep{};
    facekeep::OnCopy keepCopy{};
    bool whole = false;
};
#define PART(name, cats, list) {name, cats, std::size(cats), list, std::size(list)}
#define PARTS {PART("upper body", kCatUpper, kUpperPieces), PART("lower body", kCatLower, kLowerPieces), PART("leg hair", kCatLegHair, kLowerPieces), \
               PART("leg layer 8C8F5410", kCatLegLayer, kLowerPieces), PART("chest hair", kCatChestHair, kUpperPieces), PART("footwear", kCatFootwear, kTailPieces), \
               PART("socks", kCatSocks, kTailPieces), PART("genitals", kCatGenitals, kLowerPieces), \
               PART("nipples", kCatNipples, kNipplePieces), PART("genitals (Lucia)", kCatGenitalsLucia, kLowerPieces), PART("body hair (Lucia)", kCatBodyHair, kLowerLucia)}
Player g_players[2] = {{ws::kJason, "Jason", PARTS}, {ws::kLucia, "Lucia", PARTS}};
constexpr int kMostPutsSmall = 5;
constexpr int kMostTries = 60;

uint8_t* g_base = nullptr;
bool g_fault = false;
#define SAY(who, ...) do { if (!(who).preview) ws::log("body: " __VA_ARGS__); } while (0)

std::wstring file() { return ws::moduleDir() + L"WardrobeStudio_body.txt"; }
void save(const Player& who) {
    if (who.preview) return;
    FILE* f = _wfsopen(file().c_str(), L"w", _SH_DENYNO);
    if (!f) { ws::log("body: WardrobeStudio_body.txt cannot be written"); return; }
    for (const Player& p : g_players)
        for (int h = 0; h < kParts; h++)
            if (p.half[h].off.item) fprintf(f, "%08X %d %08X %016llX %08X\n", p.id, h, p.half[h].off.item, static_cast<unsigned long long>(p.half[h].off.key.lo), p.half[h].off.key.hi);
    fclose(f);
}
void load() {

    const struct { int part; uint32_t item; } own[] = {{0, 0xB9BAB173u}, {1, 0x25789079u}, {3, 0x76978833u}, {7, 0x7D49E472u}};
    for (const auto& o : own) g_players[0].half[o.part].known = {o.item, g_players[0].half[o.part].cats[0], {0x44E21C9000000000ull | o.item, 0xFF0F0401u}};
    FILE* f = _wfsopen(file().c_str(), L"r", _SH_DENYNO);
    if (!f) return;
    uint32_t id, item, hi;
    int h;
    unsigned long long lo;
    while (fscanf(f, "%X %d %X %llX %X", &id, &h, &item, &lo, &hi) == 5)
        for (Player& p : g_players)
            if (p.id == id && h >= 0 && h < kParts) {
                p.half[h].off = {item, p.half[h].cats[0], {lo, hi}};
                p.half[h].known = p.half[h].off;
                p.half[h].touched = true;
                ws::log("body: remembered from before: %s %s %08X is off", p.name, p.half[h].name, item);
            }
    fclose(f);
}

int readWorn(const Ped& who, Piece* out, int most) {
    alignas(16) uint64_t handle[2];
    static_assert(sizeof(Ped) == 16);
    memcpy(handle, &who, 16);
    __try {
        const uint64_t ped = reinterpret_cast<uint64_t (*)(const void*)>(g_base + kResolveRva)(handle);
        if (!ped) return -1;
        const uint32_t ecs = *reinterpret_cast<const uint32_t*>(ped + 0x9C);
        const uint64_t meta = ecs ? reinterpret_cast<uint64_t (*)(uint32_t)>(g_base + kMetaRva)(ecs) : 0;
        if (!meta) return -1;
        const uint32_t count = *reinterpret_cast<const uint32_t*>(meta + 0x160);
        if (count > uint32_t(most)) return -1;
        for (uint32_t i = 0; i < count; i++) {
            const uint64_t block = *reinterpret_cast<const uint64_t*>(meta + 0x168 + uint64_t(i / 3) * 8);
            const uint64_t entry = block + uint64_t(i % 3) * 0x28;
            const uint64_t def = *reinterpret_cast<const uint64_t*>(entry), rec = *reinterpret_cast<const uint64_t*>(entry + 8);
            out[i] = Piece{};
            out[i].item = *reinterpret_cast<const uint32_t*>(def + 0x50);
            out[i].cat = *reinterpret_cast<const uint32_t*>(def + 0x54);
            if (rec && *reinterpret_cast<const uint32_t*>(rec) == out[i].item) out[i].form = *reinterpret_cast<const uint32_t*>(rec + 4);
            for (uint32_t o = 0; rec && o <= 0x20; o += 4) {
                const uint8_t* k = reinterpret_cast<const uint8_t*>(rec + o);
                if (memcmp(k, &out[i].item, 4) != 0 || k[11] != 0xFF) continue;
                memcpy(&out[i].key.lo, k, 8);
                memcpy(&out[i].key.hi, k + 8, 4);
                break;
            }
        }
        return int(count);
    } __except (EXCEPTION_EXECUTE_HANDLER) { return -1; }
}

uint32_t inLine(const Ped& who) {
    alignas(16) uint64_t handle[2];
    memcpy(handle, &who, 16);
    __try {
        const uint64_t ped = reinterpret_cast<uint64_t (*)(const void*)>(g_base + kResolveRva)(handle);
        const uint32_t ecs = ped ? *reinterpret_cast<const uint32_t*>(ped + 0x9C) : 0;
        const uint64_t meta = ecs ? reinterpret_cast<uint64_t (*)(uint32_t)>(g_base + kMetaRva)(ecs) : 0;
        return meta ? *reinterpret_cast<const uint32_t*>(meta + 0x154) : ~0u;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return ~0u; }
}
struct Delegate { const void* ctx; uint64_t invoke, copy, destroy; };
static_assert(sizeof(Delegate) == 32);
bool resident(const Key& key) {
    alignas(16) uint8_t k[16] = {};
    memcpy(k, &key.lo, 8);
    memcpy(k + 8, &key.hi, 4);
    __try { return reinterpret_cast<uint8_t (*)(const uint8_t*)>(g_base + kResidentRva)(k) != 0; } __except (EXCEPTION_EXECUTE_HANDLER) { g_fault = true; return false; }
}
void request(const Key& key) {
    alignas(16) uint8_t k[16] = {}, out[16] = {};
    alignas(16) float pos[4] = {};
    alignas(16) Delegate none[2] = {};
    memcpy(k, &key.lo, 8);
    memcpy(k + 8, &key.hi, 4);
    __try {
        reinterpret_cast<void* (*)(uint8_t*, const uint8_t*, uint32_t, const float*, const Delegate*, const Delegate*)>(g_base + kRequestRva)(out, k, 0, pos, &none[0], &none[1]);
    } __except (EXCEPTION_EXECUTE_HANDLER) { g_fault = true; }
}

// The game's own key for an item on this body (as Kerosene, MIT, src\metaped.cpp guardedKey). The body parts' worn records
// hold no finished key.
bool buildKey(const Ped& who, uint32_t item, Key* out) {
    alignas(16) uint64_t handle[2];
    memcpy(handle, &who, 16);
    alignas(16) uint8_t k[16] = {};
    __try {
        const uint64_t ped = reinterpret_cast<uint64_t (*)(const void*)>(g_base + kResolveRva)(handle);
        const uint64_t info = ped ? *reinterpret_cast<const uint64_t*>(ped + 0x20) : 0;
        if (!info) return false;
        const uint32_t h = *reinterpret_cast<const uint32_t*>(info + 0x264), gender = h != 0 && h != 0xF6A70676u ? 1u : 0u;
        reinterpret_cast<void* (*)(uint8_t*, uint32_t, uint32_t, uint32_t)>(g_base + kKeyRva)(k, item, gender, 0);
    } __except (EXCEPTION_EXECUTE_HANDLER) { g_fault = true; return false; }
    if (memcmp(k, &item, 4) != 0) return false;
    k[10] = 0x0F;
    memcpy(&out->lo, k, 8);
    memcpy(&out->hi, k + 8, 4);
    return true;
}

void half(const Ped& ped, const Player& who, Half& h, const std::vector<Piece>& worn) {
    const uint64_t now = GetTickCount64();
    const auto body = std::find_if(worn.begin(), worn.end(), [&](const Piece& p) { return h.has(p.cat); });
    const auto cover = who.whole || !cfg::hideBody ? worn.end() : std::find_if(worn.begin(), worn.end(), [&](const Piece& p) { return std::find(h.list, h.list + h.count, p.item) != h.list + h.count; });
    if (cover != worn.end()) {
        h.freeSince = 0;
        h.puts = 0;
        h.gaveUpBack = false;
        if (body == worn.end()) {
            if (!h.off.item && h.known.item) {
                h.off = h.known;
                h.touched = true;
                h.seenGone = true;
                h.offAt = now;
                save(who);
            }
            if (h.off.item) h.seenGone = true;
            if (h.seenGone && now - h.offAt > 5000) h.tries = 0;
            return;
        }
        if (now < h.next || h.gaveUp) return;
        Piece part = *body;
        if (!part.key.lo && !buildKey(ped, part.item, &part.key)) { h.gaveUp = true; SAY(who, "%s: %s %08X: the game built no key: left on", who.name, h.name, part.item); return; }
        if (h.tries >= kMostTries) { h.gaveUp = true; SAY(who, "%s: %s: %d tries, stopped until the piece comes off", who.name, h.name, h.tries); return; }
        h.off = part;
        h.wearTried = h.wearOk = false;
        h.touched = true;
        save(who);
        h.tries++;
        h.seenGone = false;
        h.offAt = now;
        h.next = now + 60;
        if (h.tries == 1) SAY(who, "%s: %08X is on: %s %08X off", who.name, cover->item, h.name, h.off.item);
        vh::invoke<void>(kTakeOff, ped, static_cast<uint64_t>(h.off.item));
        return;
    }
    h.tries = 0;
    h.gaveUp = false;
    const bool suit = std::any_of(worn.begin(), worn.end(), [](const Piece& p) { return p.cat == 0x596DBAB8u; });
    if (body != worn.end()) {
        if (h.known.item != body->item) {
            Piece part = *body;
            if (part.key.lo || buildKey(ped, part.item, &part.key)) h.known = part;
        }
        if (who.whole && h.base.item && h.known.item) h.base = h.known;
        else if (who.id && !who.preview && !who.whole) h.base = {};
    } else if (!h.off.item) {
        if (h.base.item && !h.gaveUpBack && !(suit && h.small())) {
            h.off = h.base;
            h.wearTried = h.wearOk = false;
            save(who);
        } else if (h.footwear()) h.known = {};
        else if (suit) {}
        else if ((h.has(0x3817131Du) || h.has(0x44925BFDu)) && h.known.item && h.touched && !h.gaveUpBack) { h.off = h.known; h.wearTried = h.wearOk = false; save(who); SAY(who, "%s: %s is missing with no such piece on: %08X goes back on", who.name, h.name, h.off.item); }
    }
    if (!h.off.item) return;
    if (body != worn.end()) {
        if (!who.whole) SAY(who, "%s: %s %08X is back", who.name, h.name, body->item);
        h.off = {};
        h.seenGone = false;
        h.puts = 0;
        h.wearTried = h.wearOk = false;
        save(who);
        return;
    }

    if (who.whole || !cfg::hideBody) {
        const auto stillCovered = std::find_if(worn.begin(), worn.end(), [&](const Piece& p) {
            return std::find(h.list, h.list + h.count, p.item) != h.list + h.count;
        });
        if (stillCovered != worn.end()) {
            h.freeSince = 0;
            h.puts = 0;
            h.gaveUpBack = false;
            return;
        }
    }
    if (suit && h.small()) return;
    if (!h.freeSince) { h.freeSince = now; return; }
    if (now - h.freeSince < 100 || now < h.next || h.gaveUpBack) return;
    h.next = now + 100;

    {
        Key fresh{};
        if (buildKey(ped, h.off.item, &fresh) && (fresh.lo != h.off.key.lo || fresh.hi != h.off.key.hi)) {
            if (!who.preview)
                SAY(who, "%s: %s %08X: load key rebuilt for this run (was %016llX/%08X, now %016llX/%08X)", who.name, h.name, h.off.item,
                    static_cast<unsigned long long>(h.off.key.lo), h.off.key.hi, static_cast<unsigned long long>(fresh.lo), fresh.hi);
            h.off.key = fresh;
            save(who);
        }
    }
    if (h.puts >= (h.has(0x3817131Du) || h.has(0x44925BFDu) || h.footwear() ? kMostTries : kMostPutsSmall)) {
        h.gaveUpBack = true;
        const bool loadedNow = resident(h.off.key);
        SAY(who, "%s: %s did NOT come back after %d tries; next try when the clothes change or after a restart (key %016llX/%08X, loaded now %s, loaded on a try %s, kWear true %s, %d in line)", who.name, h.name, h.puts,
            static_cast<unsigned long long>(h.off.key.lo), h.off.key.hi, loadedNow ? "yes" : "no", h.wearTried ? "yes" : "no", h.wearOk ? "yes" : "no", int(h.waiting));
        return;
    }
    h.puts++;
    if (!resident(h.off.key)) {
        if (h.puts % 10 == 1) request(h.off.key);
        return;
    }
    h.wearTried = true;
    if (!who.preview) h.waiting = inLine(ped);
    h.wearOk = vh::invoke<BOOL>(kWear, ped, h.off.key.lo, static_cast<uint64_t>(h.off.key.hi), static_cast<uint64_t>(1)) != 0;
}

constexpr uint64_t kFillShoesRva = 0x027727B9;
bool g_fillOff = false, g_bareFeet = false;
void fillShoes(bool off) {
    static bool refused = false;
    if (off == g_fillOff || refused) return;
    uint8_t* at = g_base + kFillShoesRva;
    const uint8_t is[] = {0x84, 0xC0, uint8_t(g_fillOff ? 0x70 : 0x78), 0x07, 0xC7, 0x45, 0x18, 0x80};
    DWORD old = 0, ignored = 0;
    if (memcmp(at, is, sizeof is) != 0 || !VirtualProtect(at + 2, 1, PAGE_EXECUTE_READWRITE, &old)) {
        refused = true;
        ws::log("body: look fill: the code is not as expected: left alone, clothes may be added");
        return;
    }
    InterlockedExchange8(reinterpret_cast<volatile char*>(at + 2), char(off ? 0x70 : 0x78));
    VirtualProtect(at + 2, 1, old, &ignored);
    FlushInstructionCache(GetCurrentProcess(), at + 2, 1);
    g_fillOff = off;
}

struct Copy { uint64_t at = 0; Ped ped{}; uint64_t seen = 0; Player state{0, "", PARTS}; };
Copy g_copies[4];
void lookAt(const Ped& ped, Player& who, std::vector<Piece>& buf);
void copies(const Ped& player, const Player& who, std::vector<Piece>& buf);

void step() {
    static std::vector<Piece> buf(512);
    const Ped ped = PLAYER::PLAYER_PED_ID();
    if (!ped.valid() || !ENTITY::DOES_ENTITY_EXIST(ped) || ENTITY::IS_ENTITY_DEAD(ped)) return;
    Player* who = nullptr;
    for (Player& p : g_players)
        if (PERSCHAR::_GET_PERSCHAR_PED_INDEX(PERSCHAR::VI_GET_PERSISTENT_CHARACTER(p.id)) == ped) who = &p;
    if (!who) return;

    static uint64_t changed = 0;
    const bool open = std::any_of(std::begin(g_copies), std::end(g_copies), [](const Copy& c) { return c.at != 0; });
    const uint64_t now = GetTickCount64();
    if (open == who->whole) changed = now;
    else if (now - changed > (open ? 250u : 400u)) {
        who->whole = open;
        for (Half& h : who->half) {
            if (open) h.base = h.off;
            else if (h.footwear()) h.base = {};
        }
        changed = now;
    }
    lookAt(ped, *who, buf);
    copies(ped, *who, buf);
    fillShoes(g_bareFeet || std::any_of(std::begin(who->half), std::end(who->half), [](const Half& h) { return h.footwear() && (h.off.item || h.base.item); }));
}

bool g_copiesOff = false;
int g_copyFaults = 0;
constexpr int kMostCopyFaults = 50;

int findCopies(const Ped& player, uint64_t* out, int most) {
    alignas(16) uint64_t handle[2];
    memcpy(handle, &player, 16);
    __try {
        const uint64_t me = reinterpret_cast<uint64_t (*)(const void*)>(g_base + kResolveRva)(handle);
        const uint64_t pool = *reinterpret_cast<const uint64_t*>(g_base + kPedPoolRva);
        if (!me || !pool) return 0;
        const uint64_t base = *reinterpret_cast<const uint64_t*>(pool);
        const uint32_t size = *reinterpret_cast<const uint32_t*>(pool + 8), cap = *reinterpret_cast<const uint32_t*>(pool + 0xC);
        const bool fits = base && size && cap && cap < 20000 && me >= base && me < base + uint64_t(size) * cap && (me - base) % size == 0;
        if (!fits) return -1;
        const uint32_t mine = uint32_t((me - base) / size);
        if ((*reinterpret_cast<const uint32_t*>(me + 0x9C) & 0x1FFFF) != mine) return -1;
        const uint64_t model = *reinterpret_cast<const uint64_t*>(me + 0x20);
        int n = 0;
        for (uint32_t i = 0; i < cap && n < most; i++) {
            if (i == mine) continue;
            const uint64_t ped = base + uint64_t(size) * i;
            if (*reinterpret_cast<const uint64_t*>(ped + 0x20) == model && (*reinterpret_cast<const uint32_t*>(ped + 0x9C) & 0x1FFFF) == i) out[n++] = ped;
        }
        return n;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return -2; }
}

struct Dead { uint64_t at = 0, kind = 0; };
Dead g_dead[8];
bool handleOf(uint64_t entity, Ped* out) {
    alignas(16) uint64_t h[2] = {};
    uint64_t kind = 0;
    __try {
        kind = *reinterpret_cast<const uint64_t*>(entity);
        for (const Dead& d : g_dead) if (d.at == entity && d.kind == kind) return false;
        reinterpret_cast<void (*)(uint64_t, uint64_t*, uint32_t)>(g_base + kHandleOfRva)(entity, h, 2);
        if (!h[0] || reinterpret_cast<uint64_t (*)(const void*)>(g_base + kResolveRva)(h) != entity) return false;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        static int next = 0, said = 0;
        g_dead[next++ % 8] = {entity, kind};
        if (said++ < 10) ws::detail("body: the rest of a character that is gone: skipped from now on");
        return false;
    }
    memcpy(out, h, 16);
    return true;
}

void copies(const Ped& player, const Player& who, std::vector<Piece>& buf) {
    if (g_copiesOff) return;
    uint64_t found[4];
    const int n = findCopies(player, found, 4);
    if (n == -2 && ++g_copyFaults < kMostCopyFaults) return;
    if (n >= 0) g_copyFaults = 0;
    if (n < 0) { g_copiesOff = true; ws::log("body: the wardrobe's copy of the player cannot be read: only the player himself is changed"); return; }
    for (Copy& c : g_copies)
        if (c.at && (std::find(found, found + n, c.at) == found + n || !ENTITY::DOES_ENTITY_EXIST(c.ped))) c = Copy{};
    for (int i = 0; i < n; i++) {
        Copy* mine = nullptr;
        for (Copy& c : g_copies) if (c.at == found[i]) mine = &c;
        if (!mine) {
            for (Copy& c : g_copies) if (!c.at) { mine = &c; break; }
            if (!mine) continue;
            Ped ped{};
            if (!handleOf(found[i], &ped)) continue;
            *mine = Copy{};
            mine->at = found[i];
            mine->ped = ped;
            mine->state.id = who.id;
            mine->state.preview = true;
            mine->state.name = who.name;
            for (int h = 0; h < kParts; h++) { mine->state.half[h].off = who.half[h].off; mine->state.half[h].known = who.half[h].known; mine->state.half[h].touched = who.half[h].touched; mine->state.half[h].base = who.half[h].off.item ? who.half[h].off : who.half[h].base; }
        }
        lookAt(mine->ped, mine->state, buf);
    }
}

constexpr uint32_t kFormBase = 0x44E21C90u, kFormUnder = 0x339EBDBAu;
const uint32_t kBottomCats[] = {0x768BC00Au, 0x1D4C528Au, 0x917311A8u, 0xA0E3AB7Fu, 0x4E347DC1u,
                                0xF6D4976Du, 0xB26E035Du, 0x1FA32872u, 0x596DBAB8u, 0xE067789Fu, 0xAC82AD6Bu};
void bareForm(const Ped& ped, Player& who, const std::vector<Piece>& worn) {
    if (who.id != ws::kJason) return;
    const Piece *part = nullptr, *layer = nullptr, *bottom = nullptr;
    for (const Piece& p : worn) {
        if (p.cat == kCatGenitals[0]) part = &p;
        if (p.cat == kCatLegLayer[0]) layer = &p;
        if (std::find(std::begin(kBottomCats), std::end(kBottomCats), p.cat) != std::end(kBottomCats)
            || std::find(std::begin(kLowerPieces), std::end(kLowerPieces), p.item) != std::end(kLowerPieces)) bottom = &p;
    }
    const uint32_t form = part ? part->form : 0;
    const uint64_t now = GetTickCount64();
    static struct { uint64_t said = ~0ull, since = 0, next = 0; int tries = 0; } g[2];
    auto& s = g[who.preview ? 1 : 0];
    const uint64_t is = (uint64_t(form) << 32) ^ (layer ? layer->form : 1) ^ (uint64_t(bottom ? bottom->item : 0) << 8) ^ (part ? 2 : 0);
    if (is != s.said) {
        s.said = is;
        s.since = now;
        static int lines = 0;
        if (!bottom && lines++ < 200)
            ws::log("body: %s bare below: part %08X form %08X, leg layer %08X form %08X", who.preview ? "copy" : "Jason", part ? part->item : 0, form,
                    layer ? layer->item : 0, layer ? layer->form : 0);
    }
    if (bottom || form != kFormUnder) { s.tries = 0; return; }
    if (now - s.since < 100 || now < s.next || s.tries >= kMostPutsSmall) return;
    s.next = now + 200;
    const Key whole{uint64_t(kFormBase) << 32 | part->item, 0xFF0F0401u};
    if (!resident(whole)) { s.tries++; request(whole); return; }
    if (s.tries++ == 0) ws::log("body: %s bare below: the whole form goes on", who.preview ? "copy" : "Jason");
    vh::invoke<BOOL>(kWear, ped, whole.lo, static_cast<uint64_t>(whole.hi), static_cast<uint64_t>(1));
}

void newTries(Player& who, const std::vector<Piece>& worn) {
    if (who.preview) return;
    uint64_t clothes = 1;
    bool suit = false;
    for (const Piece& p : worn) {
        if (std::any_of(std::begin(who.half), std::end(who.half), [&](const Half& h) { return h.has(p.cat); })) continue;
        clothes += (uint64_t(p.item) + 1) * 0x9E3779B97F4A7C15ull;
        suit = suit || p.cat == 0x596DBAB8u;
    }
    if (clothes == who.clothes) return;
    who.clothes = clothes;
    if (suit) return;
    for (Half& h : who.half)
        if (h.off.item) h.gaveUpBack = false, h.puts = 0;
}

void storeFace(const Ped& ped, const Player& who) {
    constexpr uint64_t kNewSet = 0xF3C87E2F9F2FF6B1ull, kFreeSet = 0x8D7FC24751107432ull, kFaceToSet = 0xC4A66B60B1AB2291ull, kSetToSlot = 0xFE3B247C095DE5E5ull, kMarks = 0x18BF4B8DCC2DA693ull;
    constexpr uint32_t kBaseLook = 0x3DB5F65Au;
    const int32_t set = vh::invoke<int32_t>(kNewSet);
    bool ok = false;
    if (set != -1) {
        ok = vh::invoke<bool>(kFaceToSet, ped, set);
        if (ok) vh::invoke<bool>(kSetToSlot, who.id, set, kBaseLook);
        vh::invoke<void>(kFreeSet, set);
    }
    vh::invoke<int32_t>(kMarks, ped, static_cast<uint64_t>(3), static_cast<uint64_t>(0));
    ws::log("face: %s: %s: back on (brows %08X, lashes %08X, brow color %08X, eyes %08X, lash color %08X)%s", who.name,
            who.keep.given ? "the game had put Lucia's own brows / lashes on him, his" : "full face make-up had taken the chosen brows / lashes off", who.keep.last.part[0].item, who.keep.last.part[1].item, who.keep.last.part[2].item, who.keep.last.part[3].item, who.keep.last.part[4].item, ok ? "" : ", NOT stored");
}
bool putNow(const Ped& ped, uint32_t item, Key key, bool freshKey, bool load) {
    if ((freshKey || !key.lo) && !buildKey(ped, item, &key)) return false;
    if (!resident(key)) { if (load) request(key); return false; }
    vh::invoke<BOOL>(kWear, ped, key.lo, static_cast<uint64_t>(key.hi), static_cast<uint64_t>(1));
    return true;
}
facekeep::Face<Piece> g_face;
int g_copyLines[2];
void keepFace(const Ped& ped, Player& who, const std::vector<Piece>& worn) {
    const auto face = facekeep::read(worn);
    const uint64_t now = GetTickCount64();
    unsigned put = 0;
    const Piece* from = nullptr;
    who.keep.jason = who.keepCopy.jason = who.id == ws::kJason;
    if (who.preview) {
        const salon::Tile t = salon::tile();

        facekeep::OnCopy::Say say;
        put = who.keepCopy.step(now, g_face, face, facekeep::Tile{t.item, t.cls}, &say);

        const auto& l = who.keepCopy.last;
        if (say != who.keepCopy.kNothing && g_copyLines[say == who.keepCopy.kMissed]++ < 15)
            ws::log("face: %s, the page's copy: tile %08X took the chosen brows / lashes off: %s after %llu ms (%d tries, taken off again %d times)", who.name, l.item,
                    say == who.keepCopy.kBack ? "back on" : "STILL OFF when it was left", (unsigned long long)l.ms, l.tries, l.falls);
        from = g_face.part;
    } else {
        const bool open = std::any_of(std::begin(g_copies), std::end(g_copies), [](const Copy& c) { return c.at != 0; });
        const auto what = who.keep.step(now, open, face, &put);
        from = who.keep.owed;
        g_face = face;
        for (int i = 0; i < facekeep::kKinds; i++) if (who.keep.sure && who.keep.owed[i].item) g_face.part[i] = who.keep.owed[i];
        if (what == who.keep.kBack) storeFace(ped, who);
        if (what == who.keep.kGaveUp) ws::log("face: %s: the chosen brows / lashes do not stay on with this full face make-up", who.name);
        if (what != who.keep.kNothing) who.keep.drop();
    }
    for (int i = 0; i < facekeep::kKinds; i++)
        if (put & (1u << i)) putNow(ped, from[i].item, from[i].key, (who.preview ? who.keepCopy.tries : who.keep.tries) > 3, true);
}

void lookAt(const Ped& ped, Player& who, std::vector<Piece>& buf) {
    const int n = readWorn(ped, buf.data(), int(buf.size()));
    if (n < 20) return;
    const std::vector<Piece> worn(buf.begin(), buf.begin() + n);
    facelog::note(who.name, who.preview, worn, &who.face);
    keepFace(ped, who, worn);
    newTries(who, worn);
    for (Half& h : who.half) half(ped, who, h, worn);
    if (cfg::hideBody) bareForm(ped, who, worn);
}

bool ready() {
    static int state = 0;
    if (state) return state == 1;
    g_base = reinterpret_cast<uint8_t*>(getGameBase());
    if (!g_base) return false;
    state = 2;
    const auto nt = reinterpret_cast<IMAGE_NT_HEADERS64*>(g_base + reinterpret_cast<IMAGE_DOS_HEADER*>(g_base)->e_lfanew);
    if (getGameVersion() != ws::kGameBuild || nt->OptionalHeader.SizeOfImage < kImageSize) { ws::log("body: NOT on: not game build 1.0.2.1"); return false; }
    const struct { const char* name; uint64_t rva; const uint8_t* sig; size_t n; } sigs[] = {
        {"resolve", kResolveRva, kResolveSig, sizeof kResolveSig}, {"meta", kMetaRva, kMetaSig, sizeof kMetaSig},
        {"handle of entity", kHandleOfRva, kHandleOfSig, sizeof kHandleOfSig}, {"resident", kResidentRva, kResidentSig, sizeof kResidentSig},
        {"key", kKeyRva, kKeySig, sizeof kKeySig}, {"request", kRequestRva, kRequestSig, sizeof kRequestSig}};
    for (const auto& x : sigs)
        if (memcmp(g_base + x.rva, x.sig, x.n) != 0) { ws::log("body: NOT on: the game function \"%s\" is not as expected (changed by another mod?)", x.name); return false; }
    load();
    state = 1;
    ws::log("body: %s", cfg::hideBody ? "on: the body does not show through mannequin, ghost and tail pieces" : "switched off: only what is still off goes back on");
    return true;
}
}

void tick() {
    if (g_fault || !ready()) return;
    if (!cfg::hideBody) {
        const bool owed = std::any_of(std::begin(g_players), std::end(g_players), [](const Player& p) {
            return std::any_of(std::begin(p.half), std::end(p.half), [](const Half& h) { return h.off.item != 0; });
        });
        if (!owed) { fillShoes(false); return; }
    }
    LARGE_INTEGER a, b, f;
    QueryPerformanceCounter(&a);
    step();
    if (g_fault) { fillShoes(false); ws::log("body: a game function failed: off until the game is started again"); return; }

    static struct { double sum = 0, most = 0; int n = 0; } cost[2];
    const bool open = std::any_of(std::begin(g_copies), std::end(g_copies), [](const Copy& c) { return c.at != 0; });
    auto& c = cost[open ? 1 : 0];
    if (c.n >= 1800) return;
    QueryPerformanceCounter(&b);
    QueryPerformanceFrequency(&f);
    const double us = double(b.QuadPart - a.QuadPart) * 1e6 / double(f.QuadPart);
    c.sum += us;
    c.most = std::max(c.most, us);
    if (++c.n == 1800) ws::detail("body: cost with the wardrobe %s: %.1f microseconds a frame on average, %.0f at most", open ? "open" : "closed", c.sum / c.n, c.most);
}

bool wearsOnFeet(const Ped& ped, std::vector<viewlogic::Piece>* worn, std::string* others) {
    static std::vector<Piece> buf(512);
    worn->clear();
    if (g_fault || !ready()) return false;
    const int n = readWorn(ped, buf.data(), int(buf.size()));
    if (n < 20) return false;
    for (int i = 0; i < n; ++i) {
        const Piece& p = buf[i];
        const auto in = [&](const auto& cats) { return std::find(std::begin(cats), std::end(cats), p.cat) != std::end(cats); };
        if (in(kCatFootwear) || in(kCatSocks)) worn->push_back({p.item, p.cat, p.key.lo, p.key.hi});
        else if (others && p.key.lo) *others += ws::fmt(" %08X/%08X", p.item, p.cat);
    }
    return true;
}
void takeOff(const Ped& ped, uint32_t item) { vh::invoke<void>(kTakeOff, ped, static_cast<uint64_t>(item)); }
bool putOn(const Ped& ped, viewlogic::Piece piece, bool freshKey, bool load) {
    return !g_fault && ready() && putNow(ped, piece.item, Key{piece.lo, piece.hi}, freshKey, load);
}
void bareFeet(bool on) { g_bareFeet = on; }

bool copyStands() {
    return std::any_of(std::begin(g_copies), std::end(g_copies), [](const Copy& c) { return c.at != 0; });
}

void onUnload(bool processExit) {
    if (!processExit && g_fillOff) fillShoes(false);
}
}
