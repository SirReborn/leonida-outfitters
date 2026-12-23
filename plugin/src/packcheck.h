// Wardrobe Studio: is our clothing pack loaded? Without the game. All rights reserved.
#pragma once
#include <algorithm>
#include <cstddef>

namespace packcheck {
constexpr size_t kAsked = 50, kFewest = 10;

template <class Known> bool loaded(size_t count, Known known) {
    if (count < kFewest) return true;
    const size_t n = std::min(count, kAsked);
    for (size_t k = 0; k < n; k++) if (known(k * count / n)) return true;
    return false;
}
}
