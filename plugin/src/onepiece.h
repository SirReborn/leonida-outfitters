// Wardrobe Studio: one piece of a salon kind is owned, as in the game. All rights reserved.

#pragma once
#include <cstdint>
#include <vector>

namespace onepiece {
struct Entry { uint32_t item = 0; uint64_t a = 0, b = 0; bool marked = false, body = false; };

inline int spare(const std::vector<Entry>& kind) {
    int worn = -1;
    for (int i = 0; i < int(kind.size()); ++i)
        if (kind[i].body && (worn < 0 || (kind[i].marked && !kind[worn].marked))) worn = i;
    if (worn < 0) return -1;
    for (int i = 0; i < int(kind.size()); ++i)
        if (i != worn && !kind[i].marked && (!kind[i].body || kind[i].item == kind[worn].item)) return i;
    return -1;
}
}
