// Wardrobe Studio: no phone calls while one of our pages is open. All rights reserved.
#pragma once
#include <cstdint>

namespace phonehold {
struct Game {
    int (*activate)();
    void (*release)(int);
    void (*link)();
    bool (*quiet)();
};
enum class Change { None, Held, HeldAgain, Refused, Released };

class Hold {
public:
    static constexpr uint64_t kLookEvery = 500;
    static constexpr int kMostTries = 3;
    int id() const { return id_; }

    Change tick(bool page, uint64_t now, const Game& g) {
        if (!page) {
            tries_ = 0;
            if (!id_) return Change::None;
            drop(g);
            return Change::Released;
        }
        if (tries_ >= kMostTries || (id_ && now - looked_ < kLookEvery)) return Change::None;
        looked_ = now;
        if (id_ && g.quiet()) return Change::None;
        const bool again = id_ != 0;
        drop(g);
        if (!linked_ || again) g.link(), linked_ = true;
        id_ = g.activate();
        if (id_ && !g.quiet()) {
            drop(g);
            g.link();
            id_ = g.activate();
        }
        if (id_ && g.quiet()) return again ? Change::HeldAgain : Change::Held;
        if (++tries_ < kMostTries) return Change::None;
        drop(g);
        return Change::Refused;
    }
private:
    void drop(const Game& g) {
        if (id_) g.release(id_);
        id_ = 0;
    }
    int id_ = 0, tries_ = 0;
    bool linked_ = false;
    uint64_t looked_ = 0;
};

void load();
void tick();
}
