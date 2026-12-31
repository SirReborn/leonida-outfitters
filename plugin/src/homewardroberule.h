// Wardrobe Studio: the game's own wardrobe at the changing rooms of our store: only the order of things and the time limits, without the game (homewardrobe.cpp has it, tests\vaultbuy.cpp tries this). All rights reserved.
#pragma once
#include <cstdint>

namespace homewardrobe {

struct Now {
    bool same = true, dead = false, arrested = false, switching = false, mission = false;
    bool wanted = false, fight = false, vehicle = false;
    float gone = 0.f;
};
class Reason {
public:
    static constexpr float kGone = 4.f;
    static constexpr uint64_t kMissionMs = 2000;
    void clear() { missionAt_ = 0; }

    const char* look(const Now& n, bool up, uint64_t now) {
        if (!n.mission) missionAt_ = 0;
        else if (!missionAt_) missionAt_ = now ? now : 1;
        if (!n.same) return "another character is played";
        if (n.dead) return "the player died";
        if (n.arrested) return "the player is arrested";
        if (n.switching) return "the character is being switched";
        if (missionAt_ && now - missionAt_ >= kMissionMs) return "a mission began";
        if (up) return nullptr;
        if (n.wanted) return "the player is wanted";
        if (n.fight) return "the player fights";
        if (n.vehicle) return "the player sits in a vehicle";
        if (n.gone > kGone) return "the player walked away";
        return nullptr;
    }

private:
    uint64_t missionAt_ = 0;
};

class Stopper {
public:
    static constexpr uint64_t kAgain = 500;
    void clear() { calls_ = 0, at_ = 0; }
    int calls() const { return calls_; }
    bool call(uint32_t flags, bool idle, uint64_t now) {
        if (idle || !(flags & 4) || (flags & 2) || (calls_ && now - at_ < kAgain)) return false;
        return ++calls_, at_ = now, true;
    }

private:
    int calls_ = 0;
    uint64_t at_ = 0;
};

class Visit {
public:
    enum Do { Nothing, Stop, GiveBack, GiveUp, Over };
    enum Page { Opening, Stands, Leaving, Done, Failed };
    static constexpr uint64_t kOpenMs = 20000, kStopMs = 8000, kGiveMs = 1500;
    bool on() const { return state_ != kOff; }
    void begin(uint64_t now) { state_ = kUp, at_ = now, stopAt_ = 0; }

    Do step(uint64_t now, Page page, bool alive, bool files, bool given) {
        if (state_ == kUp) {
            if (page == Done || page == Failed) return files ? (state_ = kGiving, at_ = now, GiveBack) : (state_ = kOff, Over);
            if (stopAt_) return now - stopAt_ > kStopMs ? (state_ = kOff, GiveUp) : Nothing;
            if (!alive || (page == Opening && now - at_ > kOpenMs)) return stopAt_ = now, Stop;
        } else if (state_ == kGiving && (given || now - at_ > kGiveMs)) {
            return state_ = kOff, Over;
        }
        return Nothing;
    }

private:
    enum { kOff, kUp, kGiving } state_ = kOff;
    uint64_t at_ = 0, stopAt_ = 0;
};
}
