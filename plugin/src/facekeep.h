// Wardrobe Studio: full face make-up keeps the chosen brows and lashes. All rights reserved.
#pragma once
#include <cstdint>

namespace facekeep {
constexpr uint32_t kFull = 0xD45CC3CEu, kCats[2] = {0x7C50AD43u, 0x83A664E7u};
constexpr uint32_t kOwn[2][2] = {{0x2E50B2E8u, 0x025F155Au}, {0x5305781Bu, 0x5D08BCE5u}};
constexpr uint32_t kMakeupClass = 0x4BDD4939u, kClasses[2] = {0xA2BDEF75u, 0x40B059A6u};
constexpr uint64_t kTogether = 700;
constexpr uint64_t kEvery = 200, kQuiet = 1500, kStays = 500;
constexpr int kMostTries = 6;

template <class P>
struct Face {
    P part[2]{};
    uint32_t full = 0;
};
template <class Pieces>
auto read(const Pieces& worn) {
    Face<typename Pieces::value_type> f;
    for (const auto& p : worn) {
        if (p.cat == kFull) f.full = p.item;
        for (int i = 0; i < 2; i++) if (p.cat == kCats[i]) f.part[i] = p;
    }
    return f;
}
constexpr bool own(int i, uint32_t item) { return item == kOwn[i][0] || item == kOwn[i][1]; }

struct Tile { uint32_t item = 0, cls = 0; };

struct OnCopy {
    uint64_t next = 0, fellAt = 0;
    int tries = 0;
    template <class P>
    bool fell(int i, const Face<P>& mine, const Face<P>& copy, const Tile& tile) const {
        if (!mine.part[i].item || own(i, mine.part[i].item) || !own(i, copy.part[i].item)) return false;
        if (own(i, tile.item) || tile.cls == kClasses[i]) return false;
        if (tile.cls == kMakeupClass) return true;
        return copy.full != mine.full || copy.part[1 - i].item != mine.part[1 - i].item;
    }
    template <class P>
    unsigned step(uint64_t now, const Face<P>& mine, const Face<P>& copy, const Tile& tile) {
        const unsigned want = (fell(0, mine, copy, tile) ? 1u : 0u) | (fell(1, mine, copy, tile) ? 2u : 0u);
        if (!want) {
            if (now - fellAt > kQuiet) tries = 0;
            return 0;
        }
        fellAt = now;
        if (now < next || tries >= kMostTries) return 0;
        tries++;
        next = now + kEvery;
        return want;
    }
};

template <class P>
struct OnPlayer {
    enum What { kNothing, kBack  , kGaveUp };
    Face<P> last{};
    P owed[2]{};
    bool known = false, sure = false;
    uint64_t fellAt = 0, fullAt = 0, next = 0, onSince = 0;
    int tries = 0;

    void drop() { owed[0] = owed[1] = P{}; sure = false; tries = 0; onSince = 0; }

    What step(uint64_t now, bool open, const Face<P>& is, unsigned* put) {
        *put = 0;
        if (known && is.full != last.full) fullAt = now;
        for (int i = 0; known && open && i < 2; i++)
            if (own(i, is.part[i].item) && last.part[i].item && !own(i, last.part[i].item) && !owed[i].item) owed[i] = last.part[i], fellAt = now;
        for (int i = 0; i < 2; i++)
            if (owed[i].item && is.part[i].item && !own(i, is.part[i].item) && is.part[i].item != owed[i].item) owed[i] = P{};
        last = is;
        known = true;
        if (!owed[0].item && !owed[1].item) { drop(); return kNothing; }
        if (!sure) {
            const uint64_t apart = fullAt > fellAt ? fullAt - fellAt : fellAt - fullAt;
            if (fullAt && apart <= kTogether) sure = true;
            else { if (now - fellAt > kTogether) drop(); return kNothing; }
        }
        for (int i = 0; i < 2; i++) if (owed[i].item && is.part[i].item != owed[i].item) *put |= 1u << i;
        if (!*put) {
            if (!onSince) onSince = now;
            return now - onSince >= kStays ? kBack : kNothing;
        }
        onSince = 0;
        if (now < next) { *put = 0; return kNothing; }
        if (tries >= kMostTries) { *put = 0; return kGaveUp; }
        tries++;
        next = now + kEvery;
        return kNothing;
    }
};
}
