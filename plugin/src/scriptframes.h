// Wardrobe Studio: what a game script thread is in the middle of (read only). All rights reserved.
#pragma once
#include <cstdint>

namespace scriptframes {
constexpr uint64_t kSize = 0x38;

template <class Frame, class Read>
int walk(uint64_t thread, Frame* out, int most, Read&& read) {
    const auto q = [&](uint64_t p) { uint64_t v = 0; return read(p, &v, 8) ? v : 0; };
    const uint64_t low = q(thread + 0x38), top = q(thread + 0x48);
    if (low < 0x10000 || (low & 7)) return -1;
    if (!top || top + kSize == low) return 0;
    if (top < low || (top - low) % kSize || (top - low) / kSize >= uint64_t(most)) return -1;
    const int n = int((top - low) / kSize) + 1;
    for (int i = 0; i < n; ++i) {
        uint64_t f[3] = {};
        if (!read(low + kSize * uint64_t(i), f, sizeof f) || f[1] < 0x10000) return -1;
        const uint64_t code = q(f[1] + 0xE8), at = f[0] - code;
        uint32_t size = 0;
        if (!code || !read(f[1] + 0xF8, &size, 4)) return -1;
        out[i] = {f[1], f[0] >= code && at < size ? uint32_t(at) : ~0u, q(f[2])};
    }
    return n;
}
}
