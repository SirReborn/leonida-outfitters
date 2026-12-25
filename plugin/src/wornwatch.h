// Wardrobe Studio: when the store page must read the worn clothes again. All rights reserved.
#pragma once
#include <cstdint>

namespace wornwatch {
constexpr uint64_t kSettle = 250;

enum What { kNothing, kReadAgain  , kSettled   };

struct Watch {
    uint64_t worn = 0, since = 0;
    uint32_t item = 0;
    bool known = false, open = false;

    void reset() { *this = Watch{}; }

    What step(uint64_t sum, uint32_t focus, bool busy, uint64_t now) {
        if (!sum) return kNothing;
        if (!known) {
            known = true, worn = sum;
            return kNothing;
        }
        if (sum != worn) {
            if (!open) item = focus;
            worn = sum, since = now, open = true;
            return kReadAgain;
        }
        if (!open || busy || now - since < kSettle) return kNothing;
        open = false;
        return kSettled;
    }
};

inline uint64_t mix(uint64_t sum, uint32_t kit, uint32_t style) {
    uint64_t v = (uint64_t(kit) << 32 | style) * 0x9E3779B97F4A7C15ull;
    v ^= v >> 29;
    return sum + (v * 0xBF58476D1CE4E5B9ull | 1);
}
}
