// Wardrobe Studio: underwear the game puts on by itself (2026-12-26). All rights reserved.
#pragma once
#include <cstdint>

namespace broughtalong {
constexpr uint32_t kPieces[] = {
    0x41102F7B,
    0xCEA5AD51, 0xE6756D72,
    0x39D4343A, 0xA08C4EE2,
    0x4153DCAE, 0x41BC0FED, 0x4F177835, 0x08006A1C, 0x6AFB626B, 0x8303B5E0,
};
constexpr bool is(uint32_t item) {
    for (uint32_t p : kPieces) if (p == item) return true;
    return false;
}

inline bool give(uint32_t item, bool priced, bool (*came)(unsigned)) { return !priced || !came || is(item) || came(item); }
}
