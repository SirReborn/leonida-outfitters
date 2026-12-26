// Wardrobe Studio: which worn pieces came in through the door (2026-12-25). All rights reserved.
#pragma once
#include <algorithm>
#include <cstdint>
#include <vector>

namespace enteredwith {
constexpr uint64_t kGap = 3000;
constexpr uint64_t kDressing = 10000;

struct Entry {
    std::vector<uint32_t> worn;
    uint64_t last = 0, dressing = 0;
    bool inside = false;

    void look(const std::vector<uint32_t>& items, bool indoors, bool newPed, uint64_t now) {
        if (!last || newPed || now - last > kGap) worn.clear(), inside = false, dressing = now + kDressing;
        last = now;
        if (!indoors) { worn.clear(), inside = false; return; }
        if (inside && now >= dressing) return;
        inside = true;
        for (uint32_t i : items) if (!had(i)) worn.push_back(i);
    }
    bool had(uint32_t item) const { return std::find(worn.begin(), worn.end(), item) != worn.end(); }
};
}
