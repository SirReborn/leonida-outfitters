// Wardrobe Studio: taking a tattoo off is free while our own tattoo page is open. All rights reserved.
#include "tattoofree.h"

#include <cstring>

namespace tattoofree {
namespace {
constexpr uint32_t kRootRva = 0xABB9AA8, kModifier = 0x1766D9DD  ;
constexpr uint32_t kTable = 0x78, kCount = 0x80, kStep = 0x48, kShopCount = 0x18, kRates = 0x30, kRateCount = 0x38;

constexpr uint32_t kCosts = 0x30, kCostCount = 0x38, kService = 0xEB9BFDE4  , kFee = 0x039094F0  , kCash = 0x7C407083;
uint16_t g_shops = 0;

bool copy(void* to, const void* from, size_t n) {
    __try { memcpy(to, from, n); return true; } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
template <class T> T rd(uint64_t p) {
    T v{};
    return p >= 0x10000 && p <= 0x7FFFFFFFFFFFull && copy(&v, reinterpret_cast<const void*>(p), sizeof v) ? v : T{};
}
uint64_t find() {
    const uint64_t base = reinterpret_cast<uint64_t>(getGameBase()), root = base ? rd<uint64_t>(base + kRootRva) : 0;
    const uint64_t table = root ? rd<uint64_t>(root + kTable) : 0;
    const uint32_t n = table ? rd<uint16_t>(root + kCount) : 0;
    for (uint32_t i = 0; i < n; ++i)
        if (const uint64_t p = table + uint64_t(kStep) * i; rd<uint32_t>(p) == kModifier) return p;
    return 0;
}
bool set(uint64_t p, uint16_t v) { return copy(reinterpret_cast<void*>(p + kShopCount), &v, sizeof v) && rd<uint16_t>(p + kShopCount) == v; }
}

void on() {
    if (g_shops) return;
    const uint64_t p = find();
    if (!p) return ws::log("tattoo price: our price modifier is not in the game (old pack?): taking a tattoo off keeps the game's fee");
    const uint16_t shops = rd<uint16_t>(p + kShopCount);
    if (!shops || shops > 8) return ws::log("tattoo price: the modifier has %u stores: left alone", shops);
    if (!set(p, 0)) return ws::log("tattoo price: could not be written: taking a tattoo off keeps the game's fee");
    g_shops = shops;
    ws::detail("tattoo price: taking a tattoo off is free while the page is open (store list of %u set aside)", shops);
}
bool rates(uint64_t p, uint32_t bits) {
    const uint64_t list = rd<uint64_t>(p + kRates);
    const uint32_t n = rd<uint16_t>(p + kRateCount);
    if (!n || n > 8) return false;
    for (uint32_t i = 0; i < n; ++i) {
        uint32_t rate = ~0u;
        if (!copy(&rate, reinterpret_cast<const void*>(list + 8 * i + 4), sizeof rate) || rate != bits) return false;
    }
    return true;
}
int fee() {
    const uint64_t base = reinterpret_cast<uint64_t>(getGameBase()), root = base ? rd<uint64_t>(base + kRootRva) : 0;
    const uint64_t table = root ? rd<uint64_t>(root + kCosts) : 0;
    const uint32_t n = table ? rd<uint16_t>(root + kCostCount) : 0;
    for (uint32_t i = 0; i < n; ++i) {
        const uint64_t p = table + 0x28ull * i;
        if (rd<uint32_t>(p) != kService) continue;
        const uint64_t cost = rd<uint64_t>(p + 0x18), items = cost ? rd<uint64_t>(cost + 0x10) : 0;
        if (rd<uint16_t>(p + 0x20) != 1 || rd<uint32_t>(cost) != kFee || rd<uint32_t>(cost + 4) != 1 || rd<uint16_t>(cost + 0x18) != 1) return -1;
        const uint32_t dollars = rd<uint32_t>(items + 4);
        return rd<uint32_t>(items) == kCash && dollars && dollars <= 100000 ? int(dollars) : -1;
    }
    return -1;
}
int price() {
    if (isFree()) return 0;
    const uint64_t p = find();
    return !p || rates(p, 0x3F800000  ) ? fee() : -1;
}
int studio() {
    if (g_shops) return -1;
    const uint64_t p = find();
    return !p || rd<uint16_t>(p + kShopCount) || rates(p, 0x3F800000) ? fee() : -1;
}
bool isFree() {
    const uint64_t p = g_shops ? find() : 0;
    if (!p || rd<uint16_t>(p + kShopCount)) return false;
    return rates(p, 0);
}
void off() {
    if (!g_shops) return;
    const uint64_t p = find();
    const bool ours = p && !rd<uint16_t>(p + kShopCount);
    const bool ok = !ours || set(p, g_shops);
    (ours && ok ? ws::detail : ws::log)("tattoo price: %s", ours ? ok ? "the game's own again" : "the store list could NOT be put back" : "the table was loaded again, nothing to put back");
    if (ok) g_shops = 0;
}
}
