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

constexpr uint32_t kBoxDim = 0x20202C4D;
constexpr uint32_t kBoxFill = 0x20202CC7;
constexpr uint32_t kBoxEdge = 0xF9F9F933;
constexpr uint32_t kBoxTitle = 0xF9F9F9FF;
constexpr uint32_t kBoxPink = 0xFD8AB4FF;
constexpr uint32_t kBoxName = 0xEAEAF6FF, kBoxLine = 0xB9B9C6FF;
constexpr uint32_t kBoxNameOn = 0x1B1A1DFF, kBoxLineOn = 0x3E3D45FF;
constexpr uint32_t kBoxOn = 0xF9F9F9FF, kBoxOnEnd = 0xF9F9F94D;
constexpr float BOX_W = 512.f, BOX_PAD = 16.f, BOX_HEAD = 76.f, BOX_ROW = 76.f, BOX_PITCH = 80.f;
constexpr float BOX_TITLE_PX = 30.f, BOX_NAME_PX = 26.f, BOX_LINE_PX = 18.f;
constexpr float BOX_SOLID = 0.54f, BOX_ON_SOLID = 0.6f;
constexpr uint64_t BOX_IN_MS = 120;

constexpr uint32_t kPromptText = 0xF9F9F9FF, kPromptDark = 0x111111FF;
constexpr float PROMPT_RIGHT = 40.f, PROMPT_Y = 1037.f, PROMPT_PX = 28.f, PROMPT_KEY_PX = 15.f, PROMPT_KEY_H = 28.f;
constexpr float PROMPT_ABOVE = 44.f;
}
