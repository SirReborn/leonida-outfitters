// Wardrobe Studio: a vest that was taken off on a page does not show as worn (takeoff.cpp). All rights reserved.

#pragma once
#include <cstdint>

namespace vestmark {

constexpr uint32_t kAsks = 0x605A5B, kAsksEnd = 0x605BBF, kStore = 0x910C7F, kStoreEnd = 0x911A2B, kHome = 0x982B1E, kHomeEnd = 0x98413D;
constexpr int kMost = 16;
constexpr uint64_t kShort = 500;
constexpr uint64_t kLong = 5000;
constexpr uint64_t kPress = 5000;

enum Body : uint8_t { kBare, kOther, kOnIt };
enum Level : uint32_t { kNone, kIfPressed, kOff };

struct Vest {
    uint32_t item = 0;
    bool wore = false;
    uint64_t gone = 0;
};
struct Marks {
    Vest v[kMost];

    void begin() { *this = {}; }

    void step(uint64_t now, const uint32_t* marked, const Body* body, int n) {
        Vest next[kMost];
        if (n > kMost) n = kMost;
        for (int i = 0; i < n; ++i) {
            next[i].item = marked[i];
            for (const Vest& old : v) if (old.item == marked[i]) next[i] = old;
            if (body[i] == kOnIt) next[i].wore = true;
            if (body[i] != kBare) next[i].gone = 0;
            else if (!next[i].gone) next[i].gone = now;
        }
        for (int i = 0; i < kMost; ++i) v[i] = next[i];
    }
    Level level(int i, uint64_t now) const {
        const Vest& x = v[i];
        if (!x.item) return kNone;
        if (x.gone && now - x.gone >= (x.wore ? kShort : kLong)) return kOff;
        return x.wore ? kIfPressed : kNone;
    }
};

inline bool notWorn(Level level, Body body, bool pressed) { return body == kBare && (level == kOff || (level == kIfPressed && pressed)); }
}
