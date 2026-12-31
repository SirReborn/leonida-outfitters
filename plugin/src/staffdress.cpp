// See staffdress.h. All rights reserved.
#include "staffdress.h"

#include <cstring>

#include "common.h"

namespace staffdress {
namespace {
constexpr uint64_t kResolveRva = 0x0526E340, kKeyRva = 0x01A67930, kResidentRva = 0x019E4DD0, kRequestRva = 0x007A0E80;
const uint8_t kResolveSig[] = {0x56, 0x48, 0x83, 0xEC, 0x20, 0xE8};
const uint8_t kKeySig[] = {0x56, 0x57, 0x55, 0x53, 0x48, 0x83, 0xEC, 0x28, 0x44, 0x89, 0xC0, 0x44, 0x89, 0xC5, 0x89, 0x11, 0x44, 0x89, 0x49, 0x04, 0x66, 0xC7, 0x41, 0x09};
const uint8_t kResidentSig[] = {0x56, 0x57, 0x48, 0x83, 0xEC, 0x28, 0x48, 0x89, 0xCE, 0x48, 0x8D, 0x7C, 0x24, 0x20, 0x48, 0x89, 0xF9, 0x48, 0x89, 0xF2, 0xE8};
const uint8_t kRequestSig[] = {0x56, 0x57, 0x48, 0x83, 0xEC, 0x78, 0x4C, 0x89, 0xC8, 0x4C, 0x8B, 0x8C, 0x24, 0xB8, 0x00, 0x00, 0x00, 0x48, 0x89, 0xCF, 0x48, 0x8B, 0x8C, 0x24, 0xB0, 0x00, 0x00, 0x00};
constexpr uint32_t kModelInfoOff = 0x20, kGenderOff = 0x264, kGenderOther = 0xF6A70676u;
constexpr uint64_t kWear = 0x33E80177B03DA5B6ull, kTakeOff = 0xD91AA37E72B91618ull;

struct Delegate { const void* ctx; uint64_t invoke, copy, destroy; };
static_assert(sizeof(Delegate) == 32, "the game copies a delegate as 32 bytes");
using ResolveFn = uint64_t(__fastcall*)(const void*);
using KeyFn = uint8_t*(__fastcall*)(uint8_t*, uint32_t, uint32_t, uint32_t);
using ResidentFn = uint8_t(__fastcall*)(const uint8_t*);
using RequestFn = void*(__fastcall*)(uint8_t*, const uint8_t*, uint32_t, const float*, const Delegate*, const Delegate*);

uint64_t g_base = 0;
int g_state = 0;

bool readable(uint64_t p, size_t n) {
    if (p < 0x10000 || p + n < p) return false;
    MEMORY_BASIC_INFORMATION mi;
    for (uint64_t q = p & ~0xFFFull; q < p + n; q += 0x1000)
        if (!VirtualQuery(reinterpret_cast<void*>(q), &mi, sizeof mi) || mi.State != MEM_COMMIT || (mi.Protect & (PAGE_GUARD | PAGE_NOACCESS)) || !(mi.Protect & 0xEE)) return false;
    return true;
}
bool same(uint64_t rva, const uint8_t* sig, size_t n) { return readable(g_base + rva, n) && !memcmp(reinterpret_cast<const void*>(g_base + rva), sig, n); }
bool ready() {
    if (g_state) return g_state > 0;
    g_base = reinterpret_cast<uint64_t>(getGameBase());
    const bool ok = getGameVersion() == ws::kGameBuild && g_base && same(kResolveRva, kResolveSig, sizeof kResolveSig) && same(kKeyRva, kKeySig, sizeof kKeySig) &&
                    same(kResidentRva, kResidentSig, sizeof kResidentSig) && same(kRequestRva, kRequestSig, sizeof kRequestSig);
    if (!ok) ws::log("staff: the game's clothing loader is not where it should be: the staff keeps its own clothes");
    return (g_state = ok ? 1 : -1) > 0;
}
int fault(const char* what) {
    g_state = -1;
    ws::log("staff: fault while %s: dressing is off until the game is started again", what);
    return -1;
}

int guardedKey(uint64_t a, uint64_t b, uint32_t item, uint32_t style, uint8_t* k) {
    alignas(16) const uint64_t ref[2] = {a, b};
    __try {
        const uint64_t ped = reinterpret_cast<ResolveFn>(g_base + kResolveRva)(ref);
        if (!ped || !readable(ped + kModelInfoOff, 8)) return 0;
        const uint64_t mi = *reinterpret_cast<const uint64_t*>(ped + kModelInfoOff);
        if (!readable(mi + kGenderOff, 4)) return 0;
        const uint32_t h = *reinterpret_cast<const uint32_t*>(mi + kGenderOff);
        reinterpret_cast<KeyFn>(g_base + kKeyRva)(k, item, h != 0 && h != kGenderOther ? 1u : 0u, style);
        k[10] = 0x0F;
        return 1;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return -1;
    }
}
int guardedLoaded(const uint8_t* k) {
    __try {
        return reinterpret_cast<ResidentFn>(g_base + kResidentRva)(k) ? 1 : 0;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return -1;
    }
}
int guardedRequest(const uint8_t* k) {
    alignas(16) uint8_t out[16] = {};
    alignas(16) float pos[4] = {};
    alignas(16) Delegate none[2] = {};
    __try {
        reinterpret_cast<RequestFn>(g_base + kRequestRva)(out, k, 0, pos, &none[0], &none[1]);
        return !memcmp(out, k, 12);
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return -1;
    }
}
struct Bytes { alignas(16) uint8_t b[16] = {}; };
Bytes bytes(const Key& k) {
    Bytes o;
    memcpy(o.b, &k.lo, 8), memcpy(o.b + 8, &k.hi, 4);
    return o;
}
}

bool key(const Ped& ped, uint32_t item, uint32_t style, Key* out, std::string* why) {
    *out = Key{};
    if (!ready()) return *why = "dressing is off", false;
    if (!ws::exists(ped)) return *why = "the ped is gone", false;
    alignas(16) uint8_t k[16] = {};
    const int r = guardedKey(ped.a, ped.b, item, style, k);
    if (r < 0) return fault("asking for a piece's key"), *why = "a fault", false;
    uint32_t got = 0;
    memcpy(&got, k, 4);
    if (!r || got != item) return *why = "the game has no such piece for this body", false;
    memcpy(&out->lo, k, 8), memcpy(&out->hi, k + 8, 4);
    return true;
}
int loaded(const Key& k) {
    if (!ready() || !k.lo) return -1;
    const int r = guardedLoaded(bytes(k).b);
    return r < 0 ? fault("asking if a piece is loaded") : r;
}
bool request(const Key& k) {
    if (!ready() || !k.lo) return false;
    const int r = guardedRequest(bytes(k).b);
    if (r < 0) fault("loading a piece");
    return r > 0;
}
bool wear(const Ped& ped, const Key& k) { return k.lo && ws::exists(ped) && vh::invoke<BOOL>(kWear, ped, k.lo, k.hi, TRUE) != FALSE; }
void takeOff(const Ped& ped, uint32_t item) {
    if (item && ws::exists(ped)) vh::invoke<void>(kTakeOff, ped, item);
}
}
