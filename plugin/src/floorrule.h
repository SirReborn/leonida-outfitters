// Wardrobe Studio: which height counts as the floor under somebody. All rights reserved.

#pragma once
#include <cmath>

namespace floorrule {
constexpr float kPlaced = 1.0325f;
constexpr float kHis = 1.0325f, kHer = 0.9475f;
constexpr float kLeast = 0.80f, kMost = 1.20f;
inline bool fits(float middle, float floor) { return std::isfinite(floor) && middle - floor >= kLeast && middle - floor <= kMost; }

enum class By { Placed, Known, Ground, Height, Guess };
struct Floor { float z; By by; };

inline Floor under(float middle, bool placed, float known, float ground, float height, bool his) {
    if (fits(middle, known)) return {known, By::Known};
    if (placed) return {middle - kPlaced, By::Placed};
    if (fits(middle, ground)) return {ground, By::Ground};
    if (fits(middle, middle - height)) return {middle - height, By::Height};
    return {middle - (his ? kHis : kHer), By::Guess};
}
inline const char* nameOf(By by) {
    return by == By::Placed ? "put there by us" : by == By::Known ? "the place's own" : by == By::Ground ? "the ground" : by == By::Height ? "height over the ground" : "no answer, worked out";
}
}
