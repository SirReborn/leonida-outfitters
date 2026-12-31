// Wardrobe Studio: a put-away pistol sits in the worn shoulder holster. All rights reserved.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>

namespace holster {
struct V3 { float x = 0, y = 0, z = 0; };
struct M3 { float m[3][3] = {{1, 0, 0}, {0, 1, 0}, {0, 0, 1}}; };
inline V3 operator+(V3 a, V3 b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
inline V3 operator-(V3 a, V3 b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
inline V3 operator*(V3 a, float s) { return {a.x * s, a.y * s, a.z * s}; }
inline float length(V3 a) { return std::sqrt(a.x * a.x + a.y * a.y + a.z * a.z); }
inline V3 out(const M3& a, V3 v) {
    return {a.m[0][0] * v.x + a.m[0][1] * v.y + a.m[0][2] * v.z, a.m[1][0] * v.x + a.m[1][1] * v.y + a.m[1][2] * v.z, a.m[2][0] * v.x + a.m[2][1] * v.y + a.m[2][2] * v.z};
}
inline V3 into(const M3& a, V3 v) {
    return {a.m[0][0] * v.x + a.m[1][0] * v.y + a.m[2][0] * v.z, a.m[0][1] * v.x + a.m[1][1] * v.y + a.m[2][1] * v.z, a.m[0][2] * v.x + a.m[1][2] * v.y + a.m[2][2] * v.z};
}
inline M3 into(const M3& a, const M3& b) {
    M3 o{};
    for (int i = 0; i < 3; ++i) for (int j = 0; j < 3; ++j) o.m[i][j] = a.m[0][i] * b.m[0][j] + a.m[1][i] * b.m[1][j] + a.m[2][i] * b.m[2][j];
    return o;
}
inline float apart(const M3& a, const M3& b) {
    const M3 d = into(a, b);
    return std::acos(std::clamp((d.m[0][0] + d.m[1][1] + d.m[2][2] - 1) / 2, -1.f, 1.f)) * 57.29578f;
}

inline M3 fromAngles(V3 r) {
    const float cx = std::cos(r.x), sx = std::sin(r.x), cy = std::cos(r.y), sy = std::sin(r.y), cz = std::cos(r.z), sz = std::sin(r.z);
    return {{{cz * cy - sz * sx * sy, -sz * cx, cz * sy + sz * sx * cy}, {sz * cy + cz * sx * sy, cz * cx, sz * sy - cz * sx * cy}, {-cx * sy, sx, cx * cy}}};
}
inline V3 toAngles(const M3& a) {
    return {std::asin(std::clamp(a.m[2][1], -1.f, 1.f)), std::atan2(-a.m[2][0], a.m[2][2]), std::atan2(-a.m[0][1], a.m[1][1])};
}

struct Pouch { float spine; };

struct Seat { V3 at, turn; };

struct Gun { uint32_t weapon; float trigger, top; const char* name; Seat seat[3]; };
#include "holsterplaces.inc"
enum { kNoPouch = -1, kJason, kJasonWide, kLucia };

inline const Gun* gunOf(uint32_t weapon) {
    for (const Gun& g : kGuns) if (g.weapon == weapon) return &g;
    return nullptr;
}

constexpr uint32_t kShoulder = 0x9BD332FBu, kWide = 0x4A9B27F9u;
constexpr uint32_t kHis[] = {0x18A57C1F, 0x317FF126, 0xA540A5E8, 0xAD07BC7A, 0xF1EABBFC, 0xDF1EE3CF, 0x449B79AC, 0x740E603D, 0xE77A5583};
constexpr uint32_t kHers[] = {0x574A1C9F, 0x023AC7C9, 0x9067CDAE, 0xA4B48873, 0xD633EF26, 0xF091FD07, 0x63F70F58, 0x129CF343, 0x0DAF5E9B, 0x59652121};
inline int pouchOf(uint32_t kit, uint32_t shape) {
    for (const uint32_t k : kHis) if (k == kit) return shape == kWide ? kJasonWide : kJason;
    for (const uint32_t k : kHers) if (k == kit) return kLucia;
    return kNoPouch;
}

struct Spot { V3 pos; M3 turn; };

inline Spot spotOf(int pouch, const Gun& g, float size) {
    const Seat& s = g.seat[pouch];
    const M3 turn = fromAngles(s.turn);
    return {s.at + out(turn, V3{-g.trigger, 0, -g.top}) * (1 / size), turn};
}

inline Spot homeOf(V3 hook, const M3& hookTurn, float size) {
    return {into(hookTurn, hook) * (-1 / size), into(hookTurn, M3{})};
}
inline float sizeOf(float spine, const Pouch& p) {
    const float s = spine / p.spine;
    return s > .9f && s < 1.15f ? s : 1.f;
}

struct Seen {
    uint64_t now = 0;
    bool calm = true;
    bool leaving = false;
    int pouch = kNoPouch;
    int point = 0;
    uint64_t gun = 0;
    bool fits = false;
    int place = 0;
    float off = 0;
    float turn = 0;
};
enum class Do { None, Hang, HangAgain, PutBack, Gone, GiveUp };
class Keeper {
public:
    static constexpr uint64_t kSettle = 200, kAway = 500, kQuiet = 10000, kPause = 30000;
    static constexpr float kFar = .06f, kTurned = 25;
    static constexpr int kMost = 3;
    bool held() const { return held_; }
    void refuse() { held_ = false, refused_ = true; }

    Do tick(const Seen& s) {
        if (held_ && (s.gun != gun_ || s.point != point_)) {
            held_ = false;
            return Do::Gone;
        }
        if (s.gun != gun_ || s.point != point_) gun_ = s.gun, point_ = s.point, since_ = s.now, again_ = 0, given_ = 0, refused_ = false;
        if (!s.calm) away_ = 0, again_ = 0, given_ = 0;
        const bool want = !s.leaving && s.pouch != kNoPouch && s.point && s.gun && s.fits && !refused_ && !(given_ && s.now - given_ < kPause);
        if (!held_) {
            if (!want || !s.calm || s.now - since_ < kSettle) return Do::None;
            hold(s);
            return Do::Hang;
        }
        if (!want) {
            held_ = false, since_ = s.now;
            return Do::PutBack;
        }
        if (!s.calm) return Do::None;
        if (s.pouch != pouch_) {
            hold(s);
            return Do::Hang;
        }
        const bool newPlace = s.place != place_;
        if (!newPlace && (s.off < kFar || s.turn < kTurned)) {
            away_ = 0;
            if (again_ && s.now - last_ > kQuiet) again_ = 0;
            return Do::None;
        }
        if (!away_) away_ = s.now;
        if (s.now - away_ < (newPlace ? kSettle : kAway)) return Do::None;
        if (++again_ > kMost) {
            held_ = false, given_ = s.now, again_ = kMost;
            return Do::GiveUp;
        }
        hold(s);
        return Do::HangAgain;
    }
private:
    void hold(const Seen& s) { held_ = true, pouch_ = s.pouch, place_ = s.place, away_ = 0, given_ = 0, last_ = s.now; }
    bool held_ = false, refused_ = false;
    int point_ = 0, place_ = 0, pouch_ = kNoPouch, again_ = 0;
    uint64_t gun_ = 0, since_ = 0, away_ = 0, last_ = 0, given_ = 0;
};

void tick();
void onUnload(bool processExit);
}
