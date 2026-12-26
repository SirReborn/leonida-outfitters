// Wardrobe Studio: does the page zoom while the mouse button is held? Told once per page, for the log. Without the game. All rights reserved.
#pragma once
#include <cmath>
#include <cstdint>

struct ZoomWatch {
    enum What { kNothing, kWorks, kDead };
    static constexpr uint64_t kWaitMs = 1000;
    bool held = false, judged = false, toldWorks = false, toldDead = false;
    uint64_t since = 0;
    What step(bool holds, bool zoomed, uint64_t now) {
        if (holds && !held) since = now, judged = zoomed;
        held = holds;
        if (!holds || judged) return kNothing;
        if (zoomed) {
            judged = true;
            if (toldWorks) return kNothing;
            toldWorks = true;
            return kWorks;
        }
        if (now - since < kWaitMs) return kNothing;
        judged = true;
        if (toldDead) return kNothing;
        toldDead = true;
        return kDead;
    }
};

struct ZoomNowhere {
    static constexpr int kFrames = 3;
    int seen = 0;
    static bool same(float idle, float zoom) { return idle > 0.5f && idle < 6.f && std::fabs(idle - zoom) < 0.01f; }
    bool step(bool framings, bool settled, float idle, float zoom) {
        seen = !framings && settled && same(idle, zoom) ? seen + 1 : 0;
        return seen >= kFrames;
    }
};
