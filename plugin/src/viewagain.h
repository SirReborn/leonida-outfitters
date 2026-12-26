// Wardrobe Studio: a piece whose view has a close shot, but the camera got the whole figure. All rights reserved.

#pragma once
#include <cmath>
#include <cstdint>

struct ViewAgain {
    enum What { kNothing, kAsk, kCame, kGaveUp };
    enum Shows { kOther, kClose, kWhole };
    static constexpr int kFrames = 3, kTries = 2;
    static constexpr uint64_t kWaitMs = 400;
    uint64_t key = 0, askedAt = 0;
    int seen = 0, tries = 0;
    bool done = false;

    static constexpr bool hasShot(uint32_t view) {
        constexpr uint32_t k[] = {0x7EA8C1D8u, 0x8650F673u, 0x917311A8u, 0x1889D3B0u, 0x8F375C8Bu, 0x84533F51u, 0x01816757u, 0xD9DB2D7Cu, 0x5515A3F7u, 0xCD068C35u, 0xCCE30BF2u};
        for (const uint32_t v : k) if (v == view) return true;
        return false;
    }

    static Shows shows(bool framings, uint32_t view, float dist, float zoomDist) {
        if (framings || !hasShot(view) || !(dist > 0.1f && dist < 6.f)) return kOther;
        return std::fabs(dist - zoomDist) < 0.01f ? kWhole : kClose;
    }

    What step(uint64_t focus, Shows now, bool settled, uint64_t ms) {
        if (focus != key) key = focus, seen = tries = 0, done = false;
        if (!settled || now == kOther) return seen = 0, kNothing;
        if (done || ++seen < kFrames) return kNothing;
        if (now == kClose) return done = true, tries ? kCame : kNothing;
        if (tries >= kTries) return done = true, kGaveUp;
        if (tries && ms - askedAt < kWaitMs) return kNothing;
        ++tries, askedAt = ms, seen = 0;
        return kAsk;
    }
    bool busy(Shows now) const { return now == kWhole && !done; }
};
