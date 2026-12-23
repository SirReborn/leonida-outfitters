// Wardrobe Studio: the game's own zoom of the salon and tattoo pages on the mouse: right button = left trigger, left button = right trigger. All rights reserved.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>

struct TriggerRamp {
    static constexpr float kPerMs = 1.f / 330.f;
    float v = 0.f;
    float step(bool held, uint64_t ms) {
        const float d = float(std::min<uint64_t>(ms, 50)) * kPerMs;
        return v = held ? std::min(1.f, v + d) : std::max(0.f, v - d);
    }
};

struct ShotRange {
    float pitch, height, dist, in, out, fov;
    static constexpr float kPicture = 1.7f;
    static constexpr float kFarthest = 3.2f, kNearest = 0.25f;
    static constexpr float kMiddle = 1.0f, kTop = 3.8f, kLow = 0.2f;
    bool usable() const {
        for (const float v : {pitch, height, dist, in, out, fov}) if (!std::isfinite(v)) return false;
        return dist >= 0.15f && dist < 5.f && fov >= 5.f && fov <= 100.f && in >= 0.f && in < 5.f && out >= 0.f && out < 5.f && std::fabs(pitch) < 1.6f && std::fabs(height) < 1.5f;
    }
    float wideOut() const {
        float d = std::min(kFarthest, kPicture / (2.f * std::tan(fov * 0.00872665f)));
        const float up = std::sin(-pitch), at = kMiddle + height;
        if (up > 0.05f) d = std::min(d, (kTop - at) / up);
        if (up < -0.05f) d = std::min(d, (at - kLow) / -up);
        return std::max({d, out, dist});
    }
    float wideIn() const {
        const float d = std::min(dist, std::max(kNearest, 0.5f * dist));
        return in > 0.f ? std::min(in, d) : d;
    }
};
namespace mousezoom {
void widen(uint64_t scene, bool stands);
bool tick(bool stands, bool right = true);

}
