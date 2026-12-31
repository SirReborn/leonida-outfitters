// Wardrobe Studio: the game's own clothes on our wardrobe page (2026-12-26). All rights reserved.
#pragma once
#include <cstdint>

namespace pagemarks {
enum Mode : uint8_t { kOpen, kShow, kHold };
constexpr uint8_t kNew = 0x01, kUnlocked = 0x02, kVisible = 0x04, kBuyable = 0x08, kAll = 0x0E, kNotSaved = 0x80;

constexpr uint8_t during(Mode m, uint8_t old, bool owned) {
    uint8_t v = old;
    if (m == kOpen) v = uint8_t(old | kAll);
    else if (m == kShow) { if (!(old & kAll)) v = uint8_t(old | kVisible); }
    else if (!owned) v = uint8_t((old & ~kAll) | kVisible);
    return v == old ? old : uint8_t(v | kNotSaved);
}

constexpr uint8_t after(uint8_t old, uint8_t wrote, uint8_t now) {
    return ((now ^ wrote) & ~kNew) ? now : uint8_t((old & ~kNew) | (now & kNew));
}

constexpr uint8_t kept(uint8_t old) { return (old & kVisible) ? old : uint8_t(old | kVisible | ((old & kAll) ? 0 : kNotSaved)); }

void load();
void on();
void tick(bool ourPage);
void onUnload(bool processExit);
}
