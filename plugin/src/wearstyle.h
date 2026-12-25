// Wardrobe Studio: Wear Style on the store page, the rules without the game. All rights reserved.
#pragma once
#include <cstdint>

namespace wearstyle {
constexpr uint32_t kRaised = 0xEBFD59B5u, kDown = 0x026594CDu, kNoBelt = 0x0CA9532Au;
constexpr uint32_t kTextStyle = 0x9BECCE82u, kTextBelt = 0xD5021592u;
constexpr uint32_t kRowView = 0x66DB07CAu, kRowSwitchView = 0xEFD9668Au;
constexpr int kMost = 40;

inline int indexOf(const uint32_t* names, int n, uint32_t name) {
    for (int i = 0; i < n; i++) if (names[i] == name) return i;
    return -1;
}

inline bool choice(const uint32_t* names, int n) {
    return n >= 2 && n <= kMost && indexOf(names, n, kRaised) < 0 && indexOf(names, n, kDown) < 0;
}

inline bool toFront(uint32_t* names, int n, uint32_t chosen) {
    const int at = indexOf(names, n, chosen);
    if (at < 0) return false;
    for (int i = at; i > 0; i--) names[i] = names[i - 1];
    names[0] = chosen;
    return true;
}

inline void answer(uint32_t* names, int n, uint32_t chosen, uint32_t worn) {
    if (!choice(names, n)) return;
    if (chosen) toFront(names, n, chosen);
    else if (worn) toFront(names, n, worn);
}
inline int step(int at, int n, int by) { return n > 0 ? ((at + by) % n + n) % n : 0; }
inline uint32_t label(const uint32_t* names, int n) { return n == 2 && indexOf(names, n, kNoBelt) >= 0 ? kTextBelt : kTextStyle; }
inline bool hasPrompt(uint32_t view) { return view == kRowView || view == kRowSwitchView; }

struct Piece {
    uint32_t item = 0, kit = 0, names[kMost] = {};
    int count = 0;
    int shown = 0;
    bool ours = false;
    int natural(uint32_t worn) const { const int i = worn ? indexOf(names, count, worn) : -1; return i < 0 ? 0 : i; }

    bool settle(uint32_t worn) {
        if (!count) return false;
        const int own = natural(worn);
        if (ours) { if (worn && names[shown] == worn) ours = false; return false; }
        if (shown == own) return false;
        shown = own;
        return true;
    }
    void press(int by, uint32_t worn) {
        shown = step(shown, count, by);
        ours = shown != natural(worn);
    }
};
}
