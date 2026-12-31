// Wardrobe Studio: one log line when the underwear on the body changes (2026-12-27, GitHub issue 42). All rights reserved.
#pragma once
#include <cstdint>

namespace undieswatch {
constexpr uint32_t kUndies = 0x768BC00A, kSkirt = 0xA0E3AB7F, kDress = 0xE067789F;
constexpr uint32_t kBlack = 0x41102F7B;

struct Look { uint32_t undies = 0, over = 0; bool operator==(const Look&) const = default; };
struct Watch {
    Look last, seen;
    bool known = false;
    void reset() { *this = Watch{}; }

    bool step(const Look& now, Look& before) {
        const bool twice = now == seen;
        seen = now;
        if (!twice) return false;
        if (!known) { known = true, last = now; return false; }
        if (now == last) return false;
        before = last, last = now;
        return before.undies != now.undies;
    }
};

inline bool swapped(const Look& before, const Look& now) { return before.undies && before.undies != kBlack && now.undies == kBlack && now.over && now.over != before.over; }
template <class Piece> Look lookOf(const Piece* p, int n) {
    Look l;
    for (int i = 0; i < n; i++) {
        if (p[i].category == kUndies && (!l.undies || l.undies == kBlack)) l.undies = p[i].item;
        if (p[i].category == kSkirt || p[i].category == kDress) l.over = p[i].item;
    }
    return l;
}
}
