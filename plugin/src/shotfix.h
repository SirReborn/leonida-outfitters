// Wardrobe Studio: shots of the tattoo page put right, with the game's own camera. All rights reserved.
#pragma once
#include <cmath>
#include <cstdint>
#include <span>

namespace shotfix {
constexpr uint32_t kNeckBack = 0x899FC418, kSideRight = 0x7FB5A529, kSideLeft = 0x9AAF690B, kFootLeft = 0xD8BFC83D, kCalfRight = 0x52FD392C;
constexpr uint32_t kChest = 0x4951A688, kStomach = 0x2E7E1F65, kFront = 0x36405A89;
enum View : uint8_t { kAsShot, kHeadBack, kLegsBack };
struct Own { uint32_t item; View view; };
constexpr Own kOwn[] = {{0x17FF97ED  , kHeadBack}, {0x8791EB35  , kHeadBack}, {0xE7A05F8B  , kHeadBack},
                        {0x018F0FD3  , kLegsBack}, {0xDEB5F3ED  , kLegsBack}, {0x7A163ED2  , kLegsBack},
                        {0xF6100A7B  , kLegsBack}, {0xE5566208  , kLegsBack}, {0xE0F9E5D7  , kLegsBack}};
constexpr View viewOf(uint32_t item) {
    for (const Own& o : kOwn) if (o.item == item) return o.view;
    return kAsShot;
}

struct Num { uint16_t at; float game, ours; bool known = true; };
struct Whole { uint16_t at; uint32_t game, ours; bool known = true; };
struct Fix { View view; uint32_t area; bool male; std::span<const Num> nums; std::span<const Whole> wholes; const char* what; bool timeOnly = false; };

constexpr bool isSide(uint32_t shot) { return shot == kSideRight || shot == kSideLeft; }
constexpr bool glides(uint32_t from, uint32_t to) {
    const auto torso = [](uint32_t s) { return isSide(s) || s == kChest || s == kStomach || s == kFront; };
    return from != to && torso(from) && torso(to) && (isSide(from) || isSide(to));
}
constexpr uint16_t kBlendTime = 0x74, kBlendCurve = 0x78;

constexpr Num kSide[] = {
    {0x08, 0.f, -0.08f}, {0x0C, 0.f, 0.24f}, {0x10, 0.f, 0.f}, {0x18, 0.f, -0.08f}, {0x1C, 0.f, 0.24f}, {0x20, 0.f, 0.f},
    {0x28, 0.f, -0.1f}, {0x2C, 0.f, 0.1f}, {0x30, 0.f, 0.f}, {0x34, 0.f, 1.752005f}, {0x38, -1.553f, -1.499995f}, {0x3C, -1.553f, 0.f},
    {0x40, -1.553f, -1.5f}, {0x44, 0.f, 1.752f}, {0x48, 0.f, 0.f, false}, {0x4C, 0.f, -1.4f, false}, {0x50, 0.9f, 0.9f}, {0x58, -0.131f, 0.f}, {0x5C, -0.16f, 0.f},
    {0x64, 0.f, 0.7f}, {0x68, 0.f, 1.3f}, {0x70, 51.282f, 30.f}, {0x7C, 5.f, 30.f}, {0x80, 0.75f, 1.428f}, {0xA4, 0.f, 0.1f, false}};

constexpr Whole kSideWhole[] = {{0x6C, 2150399, 7000063, false}, {kBlendTime, 0, 250}, {kBlendCurve, 0, 6}};

constexpr Num kSideL[] = {{0x08, 0.061f, 0.061f}, {0x0C, 0.132f, 0.132f}, {0x18, 0.061f, 0.061f}, {0x1C, 0.132f, 0.132f}, {0x50, 0.9f, 0.9f}, {0x70, 30.f, 30.f}};
constexpr Whole kSideLWhole[] = {{kBlendTime, 0, 250}, {kBlendCurve, 0, 6}};

constexpr uint16_t kOrigin = 0xB8;
constexpr uint32_t kFromPed = 0x1ED05E56;
constexpr Num kFootL[] = {
    {0x08, 0.15f, 0.21f}, {0x0C, -1.209f, -1.04f}, {0x10, 1.445f, -0.24f}, {0x18, 0.15f, 0.21f}, {0x1C, -1.209f, -1.04f}, {0x20, 1.445f, -0.24f},
    {0x28, 0.7f, 0.1f}, {0x2C, 0.7f, 0.1f}, {0x38, -1.553343f, 0.f}, {0x3C, -1.553343f, 0.f}, {0x40, -1.553f, 0.f}, {0x44, 0.056f, 1.2f},
    {0x48, 0.f, 1.2f, false}, {0x4C, 0.f, -0.5f, false}, {0x50, 0.f, 0.9f}, {0x64, 0.f, 0.5f}, {0x68, 0.f, 1.4f}, {0x70, 51.282f, 30.f},
    {0x7C, 0.f, 30.f, false}, {0x80, 0.f, 0.f, false}, {0xA4, 0.f, 0.1f, false}};
constexpr Whole kFootWhole[] = {{0x6C, 2101247, 7000063, false}, {0xBC, 0, 2, false}, {kOrigin, 0, kFromPed, false}};

constexpr Num kLegsHim[] = {{0x08, 0.095f, 0.f}, {0x0C, -0.901f, -0.55f}, {0x10, -0.051f, -0.03f}, {0x18, 0.095f, 0.f}, {0x1C, -0.901f, -0.55f}, {0x20, -0.051f, -0.03f},
                            {0x4C, -0.985f, -1.25f}, {0x50, 0.8f, 1.6f}, {0x64, 0.5f, 0.8f}, {0x68, 1.1f, 2.f}, {0x70, 25.f, 40.f}};
constexpr Num kLegsHer[] = {{0x08, 0.156f, 0.f}, {0x0C, -0.492f, -0.3f}, {0x10, -0.057f, -0.03f}, {0x18, 0.156f, 0.f}, {0x1C, -0.492f, -0.3f}, {0x20, -0.057f, -0.03f},
                            {0x4C, -1.224f, -1.25f}, {0x50, 0.8f, 1.4f}, {0x64, 0.5f, 0.8f}, {0x68, 1.2f, 1.8f}, {0x70, 29.f, 40.f}};

constexpr Num kNeckHim[] = {{0x08, 0.007f, 0.007f}, {0x0C, 0.419f, 0.56f}, {0x10, 0.031f, 0.031f}, {0x1C, 0.419f, 0.56f}, {0x50, 0.8f, 0.8f}, {0x70, 32.f, 32.f}};
constexpr Num kNeckHer[] = {{0x08, -0.000015f, -0.000015f}, {0x0C, 0.576f, 0.715f}, {0x10, 0.009f, 0.009f}, {0x1C, 0.576f, 0.715f}, {0x50, 0.6f, 0.6f}, {0x70, 23.f, 23.f}};
constexpr Fix kFixes[] = {
    {kAsShot, kSideRight, true, kSide, kSideWhole, "sideright had no aim, it gets the middle of his right ribs"},
    {kAsShot, kSideLeft, true, kSideL, kSideLWhole, "sideleft glides instead of cutting", true},
    {kAsShot, kFootLeft, true, kFootL, kFootWhole, "footleft was a fixed camera above him, it gets a proper one"},
    {kHeadBack, kNeckBack, true, kNeckHim, {}, "back of the head, neckback with a higher aim"},
    {kHeadBack, kNeckBack, false, kNeckHer, {}, "back of the head, neckback with a higher aim"},
    {kLegsBack, kCalfRight, true, kLegsHim, {}, "back of both legs, calfright from further away"},
    {kLegsBack, kCalfRight, false, kLegsHer, {}, "back of both legs, calfright from further away"}};
constexpr int kMostNums = 32;
static_assert(std::size(kSide) <= kMostNums && std::size(kFootL) <= kMostNums);
inline bool same(float a, float b) { return std::fabs(a - b) < 0.0015f; }

bool tick(uint64_t thread, uint64_t scene, bool stands, bool male);
}
