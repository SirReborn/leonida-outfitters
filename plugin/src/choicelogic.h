// Wardrobe Studio: the choice box's rules without the game. All rights reserved.
#pragma once
#include <cstdint>

namespace choicelogic {
enum Button { Up, Down, Select, Back, kButtons };

constexpr uint64_t ACCEPT_AFTER_MS = 150;
constexpr uint64_t REPEAT_FIRST_MS = 400, REPEAT_NEXT_MS = 130;
constexpr uint64_t GAP_MS = 1000;
constexpr uint64_t IDLE_MS = 120000;
constexpr uint64_t NOT_SHOWN_MS = 1500;
constexpr uint64_t RELEASE_MAX_MS = 2000;

struct Buttons { bool down[kButtons] = {}; bool any() const { for (bool d : down) if (d) return true; return false; } };

class Presses {
public:
    void open(uint64_t now) { *this = Presses{}; born_ = now; }
    void disarm() { for (int i = 0; i < kButtons; i++) armed_[i] = was_[i] = false; }

    void step(const Buttons& b, uint64_t now, bool out[kButtons]) {
        for (int i = 0; i < kButtons; i++) {
            out[i] = false;
            if (!b.down[i]) { armed_[i] = true; was_[i] = false; continue; }
            if (!armed_[i]) continue;
            const bool move = i == Up || i == Down;
            if (!was_[i]) {
                was_[i] = true;
                next_[i] = now + REPEAT_FIRST_MS;
                if (!move && now - born_ < ACCEPT_AFTER_MS) armed_[i] = false;
                else out[i] = true;
            } else if (move && now >= next_[i]) {
                next_[i] = now + REPEAT_NEXT_MS;
                out[i] = true;
            }
        }
    }
private:
    uint64_t born_ = 0, next_[kButtons] = {};
    bool armed_[kButtons] = {}, was_[kButtons] = {};
};

enum class Out { Stay, Choose, Back };

struct Menu {
    int rows = 0, sel = 0;
    Out step(const bool p[kButtons]) {
        if (rows <= 0) return Out::Back;
        if (p[Button::Back]) return Out::Back;
        if (p[Up] != p[Down]) sel = (sel + (p[Down] ? 1 : rows - 1)) % rows;
        return p[Select] ? Out::Choose : Out::Stay;
    }
};

struct World {
    int health = 0;
    bool exists = true, otherPlayer = false, dead = false, switching = false, fadedOut = false, cutscene = false, otherMenu = false;
};

inline const char* giveWay(const World& start, const World& now, uint64_t sinceLastTick, uint64_t sinceInput) {
    if (sinceLastTick > GAP_MS) return "the game stood still (pause menu or loading)";
    if (!now.exists) return "no player";
    if (now.dead) return "the player is dead";
    if (now.switching) return "a character switch";
    if (now.otherPlayer) return "another character";
    if (now.fadedOut) return "the game's screen is black";
    if (now.cutscene && !start.cutscene) return "a cutscene";
    if (now.health < start.health) return "the player was hurt";
    if (now.otherMenu) return "another menu of ours has the screen";
    if (sinceInput > IDLE_MS) return "nothing pressed for two minutes";
    return nullptr;
}
}
