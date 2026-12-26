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

enum Kind { kNone, kHand, kFoot, kChest, kArmpit, kBelly, kLeg };
constexpr uint32_t kFingerNails = 0x2610E645u, kToeNails = 0x33F2E126u, kChestHair = 0x2282608Fu;
constexpr uint32_t kBodyHair = 0x69BD9E32u, kArmpitHair = 0x6845C653u, kLegHair = 0xE09D6D06u;
constexpr Kind kindOf(uint32_t itemClass) {
    return itemClass == kFingerNails ? kHand : itemClass == kToeNails ? kFoot : itemClass == kChestHair ? kChest : itemClass == kBodyHair ? kBelly
         : itemClass == kArmpitHair ? kArmpit : itemClass == kLegHair ? kLeg : kNone;
}
constexpr bool isHair(Kind k) { return k >= kChest; }
constexpr bool hasSides(Kind k) { return k != kChest && k != kBelly; }

constexpr bool shoesOff(Kind k, bool undressed) { return k == kFoot || (undressed && isHair(k)); }

constexpr uint64_t kStillMs = 200, kStillMost = 1200;
constexpr uint64_t kSeatedMs = 2500;
constexpr float kStill = 0.01f;
constexpr bool settled(Kind kind, Kind shown, uint64_t placeFor, uint64_t calmFor, uint64_t stillFor, bool back) {
    if (shown != kNone && shown != kind && (isHair(kind) || isHair(shown))) return placeFor >= 100;
    if ((shown != kNone && shown != kind) || (shown == kNone && back)) return (placeFor >= kStillMs && stillFor >= kStillMs) || placeFor >= kStillMost;
    return (placeFor >= 1200 && calmFor >= 400) || placeFor >= 4000;
}

constexpr bool hasFace(Kind k) { return k != kHand && k != kFoot; }
constexpr int nextView(int view, int best, Kind kind) { return view == 2 ? best : hasSides(kind) && (view == best || !hasFace(kind)) ? 1 - view : 2; }

constexpr uint32_t kNailLists[2] = {0xE8EDDC37u, 0xFD0C5B02u}, kFirstLists[2] = {0x08C06145u, 0x24D62CE7u};
constexpr bool isNail(Kind k) { return k == kHand || k == kFoot; }
class Section {
public:
    static constexpr uint64_t kHoldMs = 2000;

    Kind see(Kind tile, bool other, uint32_t level, uint64_t now) {
        const bool list = level == kNailLists[0] || level == kNailLists[1], first = level == kFirstLists[0] || level == kFirstLists[1];
        known_ = known_ || list || first;
        if (tile != kNone || other) { at_ = now; return last_ = tile; }
        if (list) { at_ = now; return last_ = kHand; }
        if (!known_ || first || !isNail(last_) || now - at_ > kHoldMs) return last_ = kNone;
        return last_;
    }
private:
    Kind last_ = kNone;
    uint64_t at_ = 0;
    bool known_ = false;
};

constexpr float kRestIn = 0.305f, kRestOut = 0.385f;
constexpr float kRest[][2] = {{-0.209f, 0.72f}, {-0.204f, 0.76f}, {-0.197f, 0.80f}, {-0.189f, 0.84f}, {-0.182f, 0.88f}, {-0.177f, 0.90f}, {-0.169f, 0.92f},
                              {-0.153f, 0.936f}, {-0.12f, 0.948f}, {-0.05f, 0.955f}, {0.05f, 0.96f}, {0.25f, 0.97f}};

inline float restDepth(const V& p) {
    const float x = std::fabs(p.x);
    if (x < kRestIn || x > kRestOut || p.y > 0.25f || p.z < 0.72f) return -1.f;
    constexpr int n = int(sizeof kRest / sizeof kRest[0]);
    float near2 = 1e9f;
    for (int i = 0; i + 1 < n; ++i) {
        const float ay = kRest[i][0], az = kRest[i][1], by = kRest[i + 1][0] - ay, bz = kRest[i + 1][1] - az;
        const float t = std::clamp(((p.y - ay) * by + (p.z - az) * bz) / (by * by + bz * bz), 0.f, 1.f), dy = p.y - ay - by * t, dz = p.z - az - bz * t;
        near2 = std::min(near2, dy * dy + dz * dz);
    }
    float top = -1.f;
    for (int i = 0; i + 1 < n; ++i)
        if (p.y >= kRest[i][0] && p.y <= kRest[i + 1][0]) top = kRest[i][1] + (kRest[i + 1][1] - kRest[i][1]) * (p.y - kRest[i][0]) / (kRest[i + 1][0] - kRest[i][0]);
    const float d = std::sqrt(near2);
    return p.z < top ? std::min(d, std::min(x - kRestIn, kRestOut - x)) : -d;
}

inline V inChair(const V& p, const V& chair, float heading) {
    const V d = minus(p, chair);
    const float c = std::cos(heading), s = std::sin(heading);
    return {d.x * c + d.y * s, -d.x * s + d.y * c, d.z};
}

class Sunk {
public:
    void see(float depth, uint64_t now) {
        const uint64_t step = last_ ? std::min<uint64_t>(now - last_, 500) : 0;
        last_ = now;
        all += step;
        if (depth >= 0.f) in += step;
        if (depth >= 0.01f) deep += step;
        run_ = depth >= 0.f ? 0 : run_ + step;
        clear = std::max(clear, run_);
        most = std::max(most, depth);
        seen = true;
    }
    float most = -1.f;
    uint64_t all = 0, in = 0, deep = 0, clear = 0;
    bool seen = false;
private:
    uint64_t last_ = 0, run_ = 0;
};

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

struct Joints { V neck, spine, shoulder, hips, knee, ankle, other; };
struct Spot { V at; Look look; float dist = 0, fov = 28; bool ok = false; };

inline Spot hairSpot(Kind kind, const Joints& j, const V& front) {
    Spot s;
    const float trunk = len(minus(j.neck, j.hips));
    if (trunk < 0.25f || trunk > 0.9f || len(minus(j.neck, j.spine)) > 0.4f || len(front) < 0.5f) return s;
    const float home = std::atan2(front.y, front.x);
    const V up{0, 0, 1};
    V out = level(minus(j.shoulder, j.other));
    if (len(out) < 0.5f) return s;
    const auto towards = [&](float share) { const V d = level(plus(front, out, share)); return std::atan2(d.y, d.x); };
    switch (kind) {
    case kChest: s.at = plus(plus(j.spine, minus(j.neck, j.spine), 0.2f), front, 0.10f), s.look = {home, 0.10f}, s.dist = 0.95f; break;
    case kBelly: s.at = plus(plus(j.spine, minus(j.hips, j.spine), 0.35f), front, 0.10f), s.look = {home, 0.22f}, s.dist = 0.95f, s.fov = 36; break;

    case kArmpit: s.at = plus(plus(plus(j.shoulder, up, -0.09f), out, -0.02f), front, 0.04f), s.look = {towards(0.2f), -0.12f}, s.dist = 0.62f; break;
    case kLeg:
        if (len(minus(j.knee, j.ankle)) < 0.2f || len(minus(j.knee, j.ankle)) > 0.8f || len(minus(j.knee, j.hips)) > 0.9f) return s;
        s.at = plus(j.knee, minus(j.ankle, j.knee), 0.4f), s.look = {towards(1.f), 0.75f}, s.dist = 0.85f, s.fov = 42; break;
    default: return s;
    }
    s.ok = true;
    return s;
}

constexpr float kRound = 0.30f;
inline bool between(const V& cam, const V& at, const V& who) {
    const V way = minus({at.x, at.y, 0.f}, {cam.x, cam.y, 0.f}), to = minus({who.x, who.y, 0.f}, {cam.x, cam.y, 0.f});
    const float all = len(way), most = std::max(all - 0.25f, 0.f);
    const float t = all > 1e-4f ? std::clamp(dot(to, way) / all, 0.f, most) : 0.f;
    return len(minus(to, plus({}, unit(way), t))) < kRound;
}

}
