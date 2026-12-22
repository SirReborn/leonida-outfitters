// Wardrobe Studio: how fast the white room is made. All rights reserved.
#pragma once
#include <cstdint>

struct BuildPace {
    enum Mode { Fast, Gentle, Ahead, Stopped };
    static constexpr uint64_t kRestMs = 60, kAheadRestMs = 300;
    Mode mode = Fast;
    uint64_t last = 0;
    bool mayTake(int atWork, uint64_t now) const { return mode == Fast || ((mode == Gentle || mode == Ahead) && !atWork && now - last >= (mode == Ahead ? kAheadRestMs : kRestMs)); }
    void made(uint64_t now) { last = now; }

    uint64_t limit(uint64_t until, uint64_t now, uint64_t whole) const { return mode == Gentle || mode == Ahead ? now + whole : until; }
};

struct AheadWatch {
    static constexpr uint64_t kFirstCalmMs = 10000, kCalmMs = 4000, kStoodStillMs = 1000;
    static constexpr int kMostTries = 3;
    struct Seen { bool player, dead, loading, switching, black, cutscene, page, busy; };
    enum Do { Nothing, Start, Stop };
    uint64_t since = 0, last = 0;
    bool started = false, running = false, done = false;
    int tries = 0, pauses = 0;
    Do step(const Seen& s, uint64_t now) {
        const bool stood = last && now - last > kStoodStillMs;
        last = now;
        const bool other = !s.player || s.dead || s.loading || s.switching;
        if (other || s.black || s.cutscene || s.page || stood) {
            since = 0;
            if (other || s.cutscene || stood) done = false;
            if (other) tries = 0;
            if (!running) return Nothing;
            running = false;
            ++pauses;
            return Stop;
        }
        if (!since) since = now;
        if (running || done || s.busy || tries >= kMostTries || now - since < (started ? kCalmMs : kFirstCalmMs)) return Nothing;
        started = running = true;
        return Start;
    }
    void ended(bool whole) {
        if (!running) return void(done = done || whole);
        running = false;
        done = whole;
        if (!whole) ++tries;
    }
};
