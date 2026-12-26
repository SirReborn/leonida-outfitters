// Wardrobe Studio: a press on an owned vest in a store or on our page, and what came of it, for the log (vest.cpp). All rights reserved.
#pragma once
#include <cstdint>

namespace vestpress {

constexpr uint32_t kFrom = 0x910C7F, kTo = 0x911A2B;
constexpr uint64_t kWatch = 3500, kSamePress = 500;

struct Watch {
    uint32_t item = 0;
    bool worn = false;
    float armour = 0;
    uint64_t at = 0;

    void begin(uint64_t now, uint32_t vest, bool marked, float before) { item = vest, worn = marked, armour = before, at = now; }
    bool same(uint64_t now, uint32_t vest) const { return item == vest && now - at < kSamePress; }
    bool over(uint64_t now) const { return item && now - at >= kWatch; }
};

inline const char* outcome(const Watch& w, uint32_t body, int mark, float armour) {
    const bool on = body == w.item && mark == 1;
    if (!w.worn) return on ? "put on" : mark == 1 ? "marked as worn, but NOT on the body" : body == w.item ? "on the body, but NOT marked as worn" : "NOT put on";
    if (mark != 1) return body == w.item ? "its mark is gone, but it is still on the body" : "taken off";
    if (!on) return "NOT on the body, but still marked as worn";
    return armour > w.armour + 0.5f ? "refill" : "stays on, nothing sold";
}
}
