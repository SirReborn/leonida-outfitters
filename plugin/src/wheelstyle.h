// Wardrobe Studio: a vest goes back on from the gear wheel in the wear style it was worn in. All rights reserved.

#pragma once
#include <cstdint>
#include <cstdio>

#include "wearstyle.h"

namespace wheelstyle {
constexpr uint32_t kSharedName = 0x08D17348u, kGamemodesName = 0x17CA1D94u, kDressAsks = 0x7684F7u;

inline bool wheelDresses(uint64_t thread) {
    const auto q = [](uint64_t p) { return *reinterpret_cast<const uint64_t*>(p); };
    const auto name = [&](uint64_t program) { return program < 0x10000 ? 0u : *reinterpret_cast<const uint32_t*>(program + 0x10); };
    if (thread < 0x10000) return false;
    const uint64_t low = q(thread + 0x38), top = q(thread + 0x48);
    if (low < 0x10000 || top < low + 0x38) return false;
    const uint64_t program = q(top + 8);
    if (name(program) != kSharedName || q(top) != q(program + 0xE8) + kDressAsks) return false;
    return name(q(top - 0x38 + 8)) == kGamemodesName;
}

inline bool first(uint64_t list, uint32_t style) {
    if (!list || !style) return false;
    const int n = *reinterpret_cast<const int32_t*>(list + 8);
    if (n < 2 || n > wearstyle::kMost || *reinterpret_cast<const uint32_t*>(list + 0x10) != 4) return false;
    return wearstyle::toFront(reinterpret_cast<uint32_t*>(list + 0x28), n, style);
}

struct Kept { uint32_t item = 0, style = 0; bool operator==(const Kept&) const = default; };
inline void write(FILE* f, const Kept (&k)[2]) {
    for (int i = 0; i < 2; ++i) if (k[i].item) fprintf(f, "%s %08X %08X\n", i ? "Lucia" : "Jason", k[i].item, k[i].style);
}
inline void read(FILE* f, Kept (&k)[2]) {
    char line[100], who[8];
    unsigned item, style;
    while (fgets(line, sizeof line, f))
        if (sscanf(line, "%7s %8x %8x", who, &item, &style) == 3 && (who[0] == 'J' || who[0] == 'L')) k[who[0] == 'L'] = {item, style};
}
}
