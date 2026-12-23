// Wardrobe Studio: does the page zoom while the mouse button is held? Told once per page, for the log. Without the game. All rights reserved.
#pragma once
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
