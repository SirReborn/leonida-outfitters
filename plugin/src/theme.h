// Wardrobe Studio: the look of what the plugin draws itself: the screen fade, the toasts and the progress strip.
// All rights reserved.

#pragma once
#include <cstdint>

namespace theme {

constexpr uint32_t kFadeColour = 0x000000;
constexpr uint64_t FADE_OUT_MS = 300, FADE_IN_MS = 450;
constexpr uint64_t FADE_HOLD_MS = 200;

constexpr int FADE_STEADY_FRAMES = 12;
constexpr float FADE_STEADY_X = 1.3f, FADE_STEADY_MS = 6.f;
constexpr uint64_t FADE_SETTLE_MAX_MS = 1500;

constexpr int TOAST_MAX = 4;
constexpr uint64_t TOAST_MS = 4000, TOAST_IN_MS = 180, TOAST_FADE_MS = 350;

constexpr uint32_t kProgressTrack = 0xFFFFFF2E;
constexpr uint32_t kProgressFill = 0xEDEDEFFF;
constexpr float PROGRESS_H = 0.0021f;
constexpr float PROGRESS_FOOT = 0.0055f;
constexpr uint64_t PROGRESS_KEEP_MS = 1500;
}
