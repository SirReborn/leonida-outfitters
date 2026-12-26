// Wardrobe Studio: full face make-up keeps the chosen brows and lashes. All rights reserved.
#pragma once
#include <cstdint>

namespace facekeep {
constexpr uint32_t kFull = 0xD45CC3CEu, kCats[] = {0x7C50AD43u, 0x83A664E7u, 0xBC5D1108u, 0xEA24B45Eu, 0xBB5A1E47u};
constexpr uint32_t kOwn[][2] = {{0x2E50B2E8u, 0x025F155Au}, {0x5305781Bu, 0x5D08BCE5u}, {0x776B20B8u, 0xBDBFEF4Du}, {0x9B098D4Eu, 0x90355D25u}, {0x72C83830u, 0x1AA4451Fu}};
constexpr uint32_t kMakeupClass = 0x4BDD4939u, kClasses[] = {0xA2BDEF75u, 0x40B059A6u, 0x926938A3u, 0x43D96DC1u, 0xFFFFFFFFu};
constexpr int kKinds = int(sizeof kCats / sizeof kCats[0]);
constexpr bool kGiven[] = {true, true, true, false, true};
static_assert(sizeof kGiven / sizeof kGiven[0] == kKinds && sizeof kOwn / sizeof kOwn[0] == kKinds && sizeof kClasses / sizeof kClasses[0] == kKinds);
constexpr uint64_t kTogether = 700;
constexpr uint64_t kEvery = 200, kQuiet = 1500, kStays = 500;
constexpr int kMostTries = 6, kMostHers = 30  , kMostOutside = 4  ;

template <class P>
struct Face {
    P part[kKinds]{};
    uint32_t full = 0;
};
template <class Pieces>
auto read(const Pieces& worn) {
    Face<typename Pieces::value_type> f;
    for (const auto& p : worn) {
        if (p.cat == kFull) f.full = p.item;
        for (int i = 0; i < kKinds; i++) if (p.cat == kCats[i]) f.part[i] = p;
    }
    return f;
}
constexpr bool own(int i, uint32_t item) { return item == kOwn[i][0] || item == kOwn[i][1]; }
constexpr bool hers(bool jason, int i, uint32_t item) { return jason && kGiven[i] && item == kOwn[i][0]; }

struct Tile { uint32_t item = 0, cls = 0; };

struct OnCopy {
    enum Say { kNothing, kBack  , kMissed   };
    bool jason = false;
    static constexpr int kQuickTries = 6, kMostAsked = 20;
    static constexpr uint64_t kSlow = 1000, kLong = 1000;
    uint32_t item = 0, full = 0;
    uint64_t next = 0, since = 0  , onAt = 0;
    int tries = 0, falls = 0;
    bool told = false;
    struct { uint32_t item = 0; uint64_t ms = 0; int tries = 0, falls = 0; } last;
    template <class P>
    bool fell(int i, const Face<P>& mine, const Face<P>& copy, const Tile& tile) const {
        if (hers(jason, i, copy.part[i].item)) return mine.part[i].item && !hers(jason, i, mine.part[i].item);
        if (!mine.part[i].item || own(i, mine.part[i].item) || !own(i, copy.part[i].item)) return false;
        if (own(i, tile.item) || tile.cls == kClasses[i]) return false;
        if (tile.cls == kMakeupClass || copy.full != mine.full) return true;
        for (int k = 0; k < kKinds; k++) if (k != i && copy.part[k].item != mine.part[k].item) return true;
        return false;
    }
    template <class P>
    unsigned step(uint64_t now, const Face<P>& mine, const Face<P>& copy, const Tile& tile, Say* say) {
        *say = kNothing;
        unsigned want = 0;
        for (int i = 0; i < kKinds; i++) if (fell(i, mine, copy, tile)) want |= 1u << i;
        if (tile.item != item || copy.full != full) {
            if (since && tries && now - since >= kLong) *say = kMissed, last = {item ? item : full, now - since, tries, falls};
            if (copy.full != full) next = now;
            item = tile.item, full = copy.full;
            tries = falls = 0;
            since = onAt = 0;
            told = false;
        }
        if (!want) {
            if (since) {
                if (tries && !told) *say = kBack, told = true, last = {item ? item : full, now - since, tries, falls};
                onAt = now;
            }
            since = 0;
            if (onAt && now - onAt > kQuiet) tries = falls = 0;
            return 0;
        }
        if (!since) {
            since = now;
            if (tries && ++falls <= 2) next = now;
        }
        if (now < next || falls >= kMostTries || tries >= kMostAsked) return 0;
        tries++;
        next = now + (tries < kQuickTries ? kEvery : kSlow);
        return want;
    }
};

template <class P>
struct OnPlayer {
    enum What { kNothing, kBack  , kGaveUp };
    Face<P> last{};
    P owed[kKinds]{};
    bool jason = false, known = false, sure = false;
    bool given = false;
    bool left[kKinds]{};
    int outside[kKinds]{};
    uint64_t fellAt = 0, fullAt = 0, next = 0, onSince = 0;
    int tries = 0;

    void drop() { for (P& p : owed) p = P{}; sure = given = false; tries = 0; onSince = 0; }

    What step(uint64_t now, bool open, const Face<P>& is, unsigned* put) {
        *put = 0;
        if (known && is.full != last.full) fullAt = now;
        for (int i = 0; known && open && i < kKinds; i++)
            if (own(i, is.part[i].item) && last.part[i].item && !own(i, last.part[i].item) && !owed[i].item) owed[i] = last.part[i], fellAt = now;
        for (int i = 0; i < kKinds; i++) {
            if (!hers(jason, i, is.part[i].item)) { if (is.part[i].item) left[i] = false; continue; }
            if (left[i] || (owed[i].item && given) || (!open && outside[i] >= kMostOutside)) continue;
            if (!open) outside[i]++;
            const P& before = last.part[i];
            if (known && before.item && !hers(jason, i, before.item)) owed[i] = before;
            else owed[i] = P{}, owed[i].item = kOwn[i][1], owed[i].cat = kCats[i];
            if (!given) tries = 0, next = now;
            given = sure = true;
        }
        for (int i = 0; i < kKinds; i++)
            if (owed[i].item && is.part[i].item && !own(i, is.part[i].item) && is.part[i].item != owed[i].item) owed[i] = P{};
        last = is;
        known = true;
        bool any = false;
        for (const P& p : owed) any = any || p.item;
        if (!any) { drop(); return kNothing; }
        if (!sure) {
            const uint64_t apart = fullAt > fellAt ? fullAt - fellAt : fellAt - fullAt;
            if (fullAt && apart <= kTogether) sure = true;
            else { if (now - fellAt > kTogether) drop(); return kNothing; }
        }
        for (int i = 0; i < kKinds; i++) if (owed[i].item && is.part[i].item != owed[i].item) *put |= 1u << i;
        if (!*put) {
            if (!onSince) onSince = now;
            return now - onSince >= kStays ? kBack : kNothing;
        }
        onSince = 0;
        if (now < next) { *put = 0; return kNothing; }
        if (tries >= (given ? kMostHers : kMostTries)) {
            for (int i = 0; i < kKinds; i++) if (*put & (1u << i)) left[i] = true;
            *put = 0;
            return kGaveUp;
        }
        tries++;
        next = now + kEvery;
        return kNothing;
    }
};
}
