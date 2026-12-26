// Wardrobe Studio: keeps the file with the wardrobe's camera shots loaded while our page is up. All rights reserved.

#pragma once
#include <cstdint>

struct SceneFile {
    static constexpr uint32_t kFile = 0x63D7AA03u;
    enum Home { kUnknown, kFree, kHolds };
    enum Say { kNothing = 0, kHomeLetGo = 1, kGone = 2, kBack = 4 };
    bool missing = false, ready = false;
    Home home = kUnknown;
    uint32_t losses = 0;

    int step(bool loaded, Home now) {
        int say = kNothing;
        if (home == kHolds && now == kFree) say |= kHomeLetGo;
        if (now != kUnknown) home = now;
        if (loaded) {
            if (missing) say |= kBack;
            missing = false, ready = true;
        } else if (ready && !missing) {
            missing = true, ++losses, say |= kGone;
        }
        return say;
    }
};
