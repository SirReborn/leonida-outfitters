// Wardrobe Studio: her left hand stands too high in the wardrobe's close view. All rights reserved.

#pragma once
#include <cmath>
#include <cstdint>

namespace handframe {
constexpr uint32_t kRingLeft = 0xCCE30BF2u, kWristLeft = 0x5515A3F7u;
constexpr uint32_t kRingRight = 0xCD068C35u, kWristRight = 0xD9DB2D7Cu;
constexpr bool isLeft(uint32_t view) { return view == kRingLeft || view == kWristLeft; }
constexpr bool isRing(uint32_t view) { return view == kRingLeft || view == kRingRight; }
constexpr bool isHand(uint32_t view) { return isLeft(view) || isRing(view) || view == kWristRight; }

enum Where { kNowhere = 0, kOurStore = 1, kEverywhere = 2 };
constexpr bool corrects(int setting, bool pageOfOurStore) { return setting >= kEverywhere || (setting == kOurStore && pageOfOurStore); }
constexpr float kHerPitch = -0.785f, kHerDist = 0.25f;
struct V3 { float x = 0, y = 0, z = 0; };
inline float dot(const V3& a, const V3& b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
inline float apart(const V3& a, const V3& b) { const V3 d{a.x - b.x, a.y - b.y, a.z - b.z}; return std::sqrt(dot(d, d)); }

struct Seen { V3 hand, cam; float pitch = 0, heading = 0; };

struct Place { float up = 0, side = 0, depth = 0; };
inline Place placeOf(const Seen& s) {
    const float sp = std::sin(s.pitch), cp = std::cos(s.pitch), sh = std::sin(s.heading), ch = std::cos(s.heading);
    const V3 d{s.hand.x - s.cam.x, s.hand.y - s.cam.y, s.hand.z - s.cam.z};
    Place p;
    p.depth = dot(d, {-sh * cp, ch * cp, sp});
    if (p.depth < 0.05f) return p;
    p.up = dot(d, {sh * sp, -ch * sp, cp}) / p.depth;
    p.side = dot(d, {ch, sh, 0.f}) / p.depth;
    return p;
}

inline float wanted(uint32_t view) { return isRing(view) ? 0.13f : 0.10f; }
constexpr float kLeave = 0.07f;

inline float raiseFor(const Place& p, float pitch, float want) {
    return (p.up - want) * p.depth / (std::cos(pitch) - want * std::sin(pitch));
}

struct HandFrame {
    enum What { kNothing, kRaise, kFine, kGiveUp };
    static constexpr uint64_t kRestMs = 250;
    static constexpr float kMost = 0.15f, kOdd = 0.25f;
    uint32_t key = 0;
    bool done = true;
    uint64_t since = 0;
    Seen first;
    Place place;
    float raise = 0;
    void leave() { key = 0, done = true, since = 0; }
    static bool near1(const Seen& a, const Seen& b) {
        return apart(a.hand, b.hand) < 0.006f && apart(a.cam, b.cam) < 0.003f && std::fabs(a.pitch - b.pitch) < 0.005f && std::fabs(a.heading - b.heading) < 0.005f;
    }

    What step(uint32_t view, bool settled, const Seen* s, uint64_t ms) {
        if (view != key) key = view, done = false, since = 0;
        if (done) return kNothing;
        if (!settled || !s || std::fabs(s->pitch - kHerPitch) > 0.04f) return since = 0, kNothing;
        if (!since || !near1(first, *s)) return first = *s, since = ms ? ms : 1, kNothing;
        if (ms - since < kRestMs) return kNothing;
        place = placeOf(*s);
        const float want = wanted(view);

        if (!(place.depth > 0.10f && place.depth < 0.50f && std::fabs(place.side) < 0.8f && place.up > -0.45f)) return kNothing;
        done = true;
        if (place.up < want + kLeave) return kFine;
        raise = raiseFor(place, s->pitch, want);
        if (!(raise > 0.f && raise < kOdd)) return kGiveUp;
        if (raise > kMost) raise = kMost;
        return kRaise;
    }
};
}
