// Wardrobe Studio: which way out did the barber page take? All rights reserved.
#pragma once
#include <cstdint>
#include <string>

namespace salonway {
struct Look {
    int32_t run = -1;
    int state = -1;
    int answer = -1;
    uint32_t flags = 0;
    bool back = false;
    bool scene = false, clone = false, app = false, menu = false, preload = false;
    uint32_t bits = 0;
    int tree = -1;
    uint32_t cond = 0;
    bool operator==(const Look&) const = default;
};
enum Cond : uint32_t { kDead = 1, kNotUsable = 2, kMelee = 4, kShot = 8, kCombat = 16, kOtherPed = 32, kRagdoll = 64 };
constexpr uint32_t kCloses = kDead | kNotUsable | kMelee | kShot | kCombat;

inline std::string condText(uint32_t c) {
    static const char* const n[] = {"dead", "not usable", "melee", "shot under 5 s ago", "in combat", "another ped", "ragdoll"};
    std::string s;
    for (int i = 0; i < 7; ++i) if (c >> i & 1) s += (s.empty() ? "" : ", ") + std::string(n[i]);
    return s.empty() ? "fine" : s;
}

class Trail {
public:
    void see(const Look& l, uint64_t ms) {
        if (l.run == -2) ran_ = true;
        if (l.run != -2) { if (ran_ && !ended_) ended_ = true, end_ = ms; return; }
        if (!(l.flags & 2)) armed_ = true;
        else if (armed_ && !stop_) stop_ = true, stopState_ = top_, stopScene_ = l.scene && (l.bits & 4);
        if (l.state > top_ && l.state <= 3) top_ = l.state;
        if (l.state == 5) own_ = true;
        if (l.state >= 1 && l.state <= 5 && l.answer >= 4 && l.answer <= 7) answer_ = l.answer;
        if (l.bits & 9) started_ = true;
        if (l.scene && (l.bits & 4)) asked_ = true;
        if (asked_ && l.scene && !(l.bits & 4) && !stop_ && l.state <= 3) sceneFirst_ = true;
        if (l.clone) clone_ = true;
        if (l.tree >= 0) tree_ = l.tree;
        cond_ |= l.cond;
    }
    bool ended() const { return ended_; }
    uint32_t cond() const { return cond_; }
    std::string way() const {
        static const char* const at[] = {"before loading", "while loading", "while the page was being made", "while standing"};
        const std::string where = at[top_ < 0 ? 0 : top_ > 3 ? 3 : top_];
        std::string s;
        if (!ran_) s = "never ran";
        else if (top_ < 1 && !stop_) s = "refused at the door: a start condition of the page";
        else if (own_) s = "its own way out (Back, exit, or a first level that cannot be opened)";
        else if (stop_) s = "told to stop " + where + (sceneFirst_ || !stopScene_ ? ": the scene had ended by itself" : ": not by its scene");
        else if (answer_ == 6) s = end_ >= 6500 ? "loading took longer than 7 s" : "loading failed";
        else if (answer_ == 7) s = "no page data";
        else if (top_ == 3 && !stop_) s = "a closing condition of the page";
        else s = "not known, ended " + where;
        s += started_ ? " | scene started" : " | scene never started";
        s += clone_ ? ", copy made" : ", no copy";
        s += tree_ < 0 ? " | stock list never made" : tree_ & 2 ? " | stock list NOT finished" : tree_ & 1 ? " | stock list built" : " | stock list given up";
        return s + " | player: " + condText(cond_);
    }
private:
    bool ran_ = false, ended_ = false, armed_ = false, stop_ = false, stopScene_ = false, own_ = false, started_ = false, asked_ = false, sceneFirst_ = false, clone_ = false;
    int top_ = -1, stopState_ = -1, answer_ = -1, tree_ = -1;
    uint64_t end_ = 0;
    uint32_t cond_ = 0;
};

constexpr uint64_t kMirrorWaitMs = 5000;
constexpr bool waitForMirror(bool preloadHeld, bool movedAway, uint64_t waited) { return preloadHeld && movedAway && waited < kMirrorWaitMs; }

constexpr bool worthAgain(bool menuSeen, bool seated, bool weClosed, uint32_t cond) { return !menuSeen && !seated && !weClosed && !(cond & kCloses); }
}
