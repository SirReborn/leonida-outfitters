// Wardrobe Studio: taking a tattoo off is free while our own tattoo page is open. All rights reserved.
#include "tattoofree.h"

#include <cstring>

namespace tattoofree {
namespace {
constexpr uint32_t kRootRva = 0xABB9AA8, kModifier = 0x1766D9DD  ;
constexpr uint32_t kTable = 0x78, kCount = 0x80, kStep = 0x48, kShopCount = 0x18;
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
void off() {
    if (!g_shops) return;
    const uint64_t p = find();
    const bool ours = p && !rd<uint16_t>(p + kShopCount);
    const bool ok = !ours || set(p, g_shops);
    (ours && ok ? ws::detail : ws::log)("tattoo price: %s", ours ? ok ? "the game's own again" : "the store list could NOT be put back" : "the table was loaded again, nothing to put back");
    if (ok) g_shops = 0;
}
}
