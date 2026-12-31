// Wardrobe Studio: what the plugin draws itself: fade, toasts, progress. Styled by theme.h.
// All rights reserved.
#pragma once
#include "common.h"

#include <vector>

namespace ui {
void onKey(DWORD key, WORD repeats, BYTE scanCode, BOOL isExtended, BOOL isWithAlt, BOOL wasDownBefore, BOOL isUpNow);
void tick();
void toastFor(const std::string& msg, uint64_t ms);
void toast(const std::string& msg);

void progress(const std::string& text, float done, const std::string& widest);
void progressEnd();
void fade(bool black, uint64_t ms = 0);

void blackNow();
void waitFrame();
bool faded();

struct ChoiceRow { const char* name; const char* line; const char* icon; float iconPx; };
bool choiceBox(const char* title, const std::vector<ChoiceRow>& rows, int sel, uint64_t ageMs, int pad);

void pagePrompt(const char* words, const char* key);
}
