// World outfits (Wardrobe Studio, Immersive version): the game side of a spot. All rights reserved.
#pragma once
#include <string>

#include "shared.h"
#include "spots.h"

namespace game {
spots::Game& get();
void setIgnoredStates(const std::string& names);
void setGameScene(bool on);
void setOpenLocker(bool on);
void setGlowCover(bool on);
void setBlockMelee(bool on);
void setHoldControl(bool on);
void setPopup(const std::string& words, const std::string& worn, float seconds);
void setPromptWords(const std::string& words, uint32_t holdDefinition, bool flags);

bool ground(spots::Pos* at, float* heading);
void cleanAfterReload();
void keepForReload(const spots::Runner& r);
extern std::wstring g_dir;
extern bool (*g_menuOpen)();
}
