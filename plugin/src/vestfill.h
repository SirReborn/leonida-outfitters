// Wardrobe Studio: when a vest the player puts on in a shop or wardrobe is filled (vest.cpp). All rights reserved.

#pragma once
#include <cstdint>

namespace vestfill {
constexpr uint64_t kSettle = 2000, kGone = 1000, kWait = 20000;

struct PutOn {
    uint32_t worn = 0;
    bool known = false;
    uint64_t lostAt = 0;
    uint32_t pending = 0;
    uint64_t due = 0;

    void begin() { *this = {}; }

    bool step(uint64_t now, uint32_t body, int bodyMark, int wornMark, bool page) {
        if (body && bodyMark == 1 && body != worn) {
            pending = 0;
            if (known && page) pending = body, due = now + kSettle;
            worn = body;
            known = true;
            lostAt = 0;
        } else if (worn && wornMark != 1) {
            if (!lostAt) lostAt = now;
            else if (now - lostAt > kGone) worn = 0, lostAt = 0, pending = 0;
        } else {
            lostAt = 0;
        }
        if (!page) known = true;
        if (!pending || now < due) return false;
        if (now - due > kWait) { pending = 0; return false; }
        if (body != pending) return false;
        pending = 0;
        return true;
    }
};
}
