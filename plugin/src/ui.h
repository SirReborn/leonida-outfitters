// Wardrobe Studio: what the plugin draws itself: fade, toasts, progress. Styled by theme.h.
// All rights reserved.
#pragma once
#include "common.h"

namespace ui {
void onKey(DWORD key, WORD repeats, BYTE scanCode, BOOL isExtended, BOOL isWithAlt, BOOL wasDownBefore, BOOL isUpNow);
void tick();
void toast(const std::string& msg);

void progress(const std::string& text, float done, const std::string& widest);
void progressEnd();
void fade(bool black);
void blackNow();
bool faded();
}
