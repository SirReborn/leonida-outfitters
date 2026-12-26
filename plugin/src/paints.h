// Wardrobe Studio: are the freckle paints of our pack in the game's list? For the log only. All rights reserved.
#pragma once
#include <cstdint>

namespace paints {
constexpr uint64_t kStore = 0x8F02DD8;
constexpr uint32_t kRow = 0xE0, kMost = 200000;
constexpr uint32_t kOurs[] = {0x8114E7D6u, 0x903AEF4Cu, 0x5A66127Cu, 0x957538ACu, 0x321038BCu};
constexpr int kAll = int(sizeof kOurs / sizeof kOurs[0]);
struct Look { int all = -1, ours = 0; };

inline Look look(uint64_t base) {
    Look l;
    __try {
        const uint64_t store = *reinterpret_cast<const uint64_t*>(base + kStore);
        if (!store) return l;
        const uint32_t n = *reinterpret_cast<const uint32_t*>(store + 0xC);
        const uint64_t rows = *reinterpret_cast<const uint64_t*>(store + 0x10);
        if (!rows || n > kMost) return l;
        int ours = 0;
        for (uint32_t i = 0; i < n; ++i)
            for (uint32_t id : kOurs) ours += *reinterpret_cast<const uint32_t*>(rows + uint64_t(i) * kRow + 4) == id;
        l.all = int(n), l.ours = ours;
    } __except (EXCEPTION_EXECUTE_HANDLER) { l = {}; }
    return l;
}
}
