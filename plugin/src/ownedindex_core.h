#pragma once

#include <cstdint>
#include <cstring>
#include <vector>

namespace ownedindex {
constexpr uint32_t kAnySlot = 0xA1212100;
constexpr uint32_t kNone = 0xFFFFFFFF;
constexpr uint32_t kMinChildren = 256;
constexpr uint32_t kMinAsks = 16;

inline uint64_t rd64(uint64_t p) { return *reinterpret_cast<const uint64_t*>(p); }
inline uint32_t rd32(uint64_t p) { return *reinterpret_cast<const uint32_t*>(p); }
inline uint32_t slotOf(uint64_t child) { return rd32(child + 0x40); }

struct Index {
    uint32_t noItem = 0;
    uint64_t list = 0, last = 0;
    uint32_t n = 0, lastItem = 0, asks = 0, mask = 0, builds = 0;
    bool built = false;
    std::vector<uint32_t> head, next, item;

    uint32_t itemOf(uint64_t child) const {
        const uint64_t def = rd64(child + 0x38);
        return def ? rd32(def + 8) : noItem;
    }
    static uint32_t mix(uint32_t v) { v *= 0x9E3779B1u; return v ^ (v >> 15); }

    void drop() { built = false, list = 0, n = 0, asks = 0; }

    bool ready(uint64_t children, uint32_t count) {
        if (children != list || count != n) { built = false, list = children, n = count, asks = 1; return false; }
        if (built) {
            const uint64_t end = rd64(list + uint64_t(n - 1) * 8);
            if (end == last && itemOf(end) == lastItem) return true;
            built = false, asks = 1;
            return false;
        }
        if (++asks < kMinAsks) return false;
        build();
        return true;
    }
    void build() {
        uint32_t size = 512;
        while (size < n * 2) size <<= 1;
        head.assign(size, kNone), next.resize(n), item.resize(n);
        mask = size - 1;
        for (uint32_t i = n; i-- > 0;) {
            const uint32_t id = itemOf(rd64(list + uint64_t(i) * 8)), h = mix(id) & mask;
            item[i] = id, next[i] = head[h], head[h] = i;
        }
        last = rd64(list + uint64_t(n - 1) * 8), lastItem = item[n - 1];
        built = true, builds++;
    }
    uint32_t first(uint32_t id) const { return skip(head[mix(id) & mask], id); }
    uint32_t after(uint32_t at, uint32_t id) const { return skip(next[at], id); }
    uint32_t skip(uint32_t at, uint32_t id) const {
        while (at != kNone && item[at] != id) at = next[at];
        return at;
    }
    uint64_t child(uint32_t at) const { return rd64(list + uint64_t(at) * 8); }

    uint64_t find(uint32_t id, uint32_t slot) const {
        for (uint32_t at = first(id); at != kNone; at = after(at, id)) {
            const uint64_t c = child(at);
            if (slot == kAnySlot || slotOf(c) == slot) return c;
        }
        return 0;
    }
};
}
