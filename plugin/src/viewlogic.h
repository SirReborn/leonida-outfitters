// Wardrobe Studio: the rules of our own views on the salon and tattoo pages, without the game. All rights reserved.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

namespace viewlogic {
struct V { float x = 0, y = 0, z = 0; };
inline V plus(const V& a, const V& b, float k = 1.f) { return {a.x + b.x * k, a.y + b.y * k, a.z + b.z * k}; }
inline V minus(const V& a, const V& b) { return plus(a, b, -1.f); }
inline float dot(const V& a, const V& b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
inline float len(const V& a) { return std::sqrt(dot(a, a)); }
inline V unit(const V& a) { const float l = len(a); return l > 1e-5f ? V{a.x / l, a.y / l, a.z / l} : V{}; }
inline V level(const V& a) { return unit({a.x, a.y, 0.f}); }
inline V dirOf(float az, float el) { return {std::cos(az) * std::cos(el), std::sin(az) * std::cos(el), std::sin(el)}; }

enum Kind { kNone, kHand, kFoot };
constexpr uint32_t kFingerNails = 0x2610E645u, kToeNails = 0x33F2E126u;
constexpr Kind kindOf(uint32_t itemClass) { return itemClass == kFingerNails ? kHand : itemClass == kToeNails ? kFoot : kNone; }

struct Piece {
    uint32_t item = 0, cat = 0;
    uint64_t lo = 0;
    uint32_t hi = 0;
};
struct Act { enum What { Off, On } what; Piece piece; int tries; };
class Barefoot {
public:
    static constexpr uint64_t kOffEvery = 60, kOnEvery = 100;
    static constexpr int kMostTries = 60;
    enum Event { Nothing, TakenOff, BackOn, GaveUpOff, GaveUpOn };

    std::vector<Act> step(uint64_t now, bool want, bool readable, const std::vector<Piece>& worn, Event* event) {
        *event = Nothing;
        std::vector<Act> acts;
        if (!readable || (!active_ && !want)) return acts;
        if (!active_) active_ = true, had_ = worn;
        if (want != want_) want_ = want, tries_ = 0, next_ = 0, done_ = false;
        std::vector<Piece> extra, missing;
        for (const Piece& p : worn) if (want || !holds(had_, p.item)) extra.push_back(p);
        if (!want) for (const Piece& p : had_) if (!holds(worn, p.item)) missing.push_back(p);
        if (!want && had_.empty()) extra.clear();
        if (extra.empty() && missing.empty()) {
            if (!done_) *event = want ? TakenOff : BackOn;
            done_ = true;
            tries_ = 0;
            return acts;
        }
        if (now < next_) return acts;
        if (tries_ >= kMostTries) {
            if (tries_ == kMostTries) *event = want ? GaveUpOff : GaveUpOn, ++tries_;
            return acts;
        }
        ++tries_;
        next_ = now + (want ? kOffEvery : kOnEvery);
        for (const Piece& p : extra) acts.push_back({Act::Off, p, tries_});
        for (const Piece& p : missing) acts.push_back({Act::On, p, tries_});
        return acts;
    }
    void drop() { *this = Barefoot{}; }
    bool active() const { return active_; }
    bool owes() const { return active_ && !had_.empty() && (want_ || !done_); }
    const std::vector<Piece>& had() const { return had_; }

private:
    static bool holds(const std::vector<Piece>& v, uint32_t item) { return std::any_of(v.begin(), v.end(), [&](const Piece& p) { return p.item == item; }); }
    std::vector<Piece> had_;
    bool active_ = false, want_ = false, done_ = false;
    int tries_ = 0;
    uint64_t next_ = 0;
};

struct Foot { V toes, nails, ahead; bool ok = false; };

inline Foot footOf(const V& knee, const V& ankle, const V& ball) {
    Foot f;
    const V along = minus(ball, ankle), shin = minus(knee, ankle);
    if (len(along) < 0.05f || len(along) > 0.30f || len(shin) < 0.2f || len(shin) > 0.8f) return f;
    const V a = unit(along), s = unit(shin);
    f.nails = unit(plus(s, a, -dot(s, a)));
    if (dot(f.nails, f.nails) < 0.5f) return f;
    f.toes = plus(ball, a, 0.045f);
    f.ahead = level(a);
    f.ok = true;
    return f;
}
constexpr float kFootDist = 0.46f;
constexpr float kFootSide = 0.9f;
constexpr float kFootElMin = 0.35f, kFootElMax = 1.15f;
struct Look { float az = 0, el = 0; };

inline Look footLook(const Foot& f, const V& front) {
    const V d = unit(plus(f.nails, front, 0.6f));
    const float home = std::atan2(front.y, front.x), flat = std::hypot(d.x, d.y);
    const float off = flat > 0.1f ? std::remainder(std::atan2(d.y, d.x) - home, 6.2831853f) : 0.f;
    return {home + std::clamp(off, -kFootSide, kFootSide), std::clamp(std::atan2(d.z, flat), kFootElMin, kFootElMax)};
}

}
