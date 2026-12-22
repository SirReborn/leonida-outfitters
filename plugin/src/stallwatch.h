#pragma once

#include <algorithm>
#include <cstdint>

namespace stallwatch {
constexpr uint64_t kLimitMs = 8000, kMostPerTick = 100;
struct Watch {
    uint64_t last = 0, waited = 0;
    double step = -1;

    bool tick(uint64_t now, bool watched, double lastStep) {
        const uint64_t dt = last ? std::min(now - last, kMostPerTick) : 0;
        last = now;
        if (!watched || lastStep != step) {
            step = lastStep;
            waited = 0;
            return false;
        }
        waited += dt;
        return waited >= kLimitMs;
    }
};
}
