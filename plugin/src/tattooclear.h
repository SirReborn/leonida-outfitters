// Wardrobe Studio, our own tattoo page: hold one button to take off all tattoos. All rights reserved.
#pragma once
#include "common.h"
#include "pagecall.h"

namespace tattooclear {
void begin(bool studio = false);
void tick(bool stands);
void step(uint64_t thread, const pagecall::Found& page, bool stands);
void mark(const pagecall::Found& page);
void finished();
void end();
void unload();

constexpr uint32_t kHoldShow = 0x29B370, kHoldEnable = 0x29B427, kHoldLabel = 0x29B4DE;
bool borrow(const char* text);

using Listener = void (*)(uint32_t app, const uint32_t* message);
bool listen(Listener to);

bool wheelWord(bool on);
void wheelThree(bool three);
unsigned wheelWordAsked(bool items);

bool rows(bool on);
bool held();
void giveBack();
uint32_t label();
}
