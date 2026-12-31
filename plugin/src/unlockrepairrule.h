// Wardrobe Studio: which lost unlocks are given back. All rights reserved.
#pragma once
#include <cstdint>

namespace unlockrepair {
struct Row { uint32_t award, unlock; uint8_t bits; };
constexpr uint8_t kNotSaved = 0x80;

constexpr uint8_t wanted(uint8_t now, uint8_t bits) { return uint8_t((now | bits) & ~kNotSaved); }

struct Sum { int held = 0, back = 0, none = 0; };

template <class Held, class Flag, class Told>
void step(const Row& r, Sum& s, Held held, Flag flag, Told told) {
    if (!held(r.award)) return;
    s.held++;
    uint8_t* f = flag(r.unlock);
    if (!f) { s.none++; return; }
    const uint8_t before = *f, after = wanted(before, r.bits);
    if (after == before) return;
    *f = after;
    s.back++;
    told(r, before);
}
}
