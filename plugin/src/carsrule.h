// Wardrobe Studio: when a vehicle of our store is made, taken away or let go. All rights reserved.
#pragma once
#include <cstdint>

namespace storecars {
constexpr float kNear = 150.f, kFar = 230.f;
constexpr float kLost = 200.f;
constexpr uint64_t kAgain = 60000;

struct Around {
    float dist = 1e9f;
    bool loading = false, busy = false, store = false;
    bool exists = false;
    bool inside = false;
    float away = 0.f;
    bool taken = false;
    uint64_t now = 0;
};
enum class Do { Nothing, Make, Remove, Release };

class Stand {
public:
    Do look(const Around& a) {
        if (have_ && !a.exists) have_ = taken_ = false;
        if (have_ && (a.inside || a.taken)) taken_ = true;
        if (a.loading) {
            done_ = false;
            if (!have_) return Do::Nothing;
            return let();
        }
        if (a.dist > kFar) {
            if (!have_) return done_ = false, Do::Nothing;
            if (!taken_) return done_ = false, let();
        }
        if (have_ && taken_ && !a.inside && a.away > kLost) return let();
        if (have_ || done_ || a.dist > kNear || a.busy || !a.store || a.now < next_) return Do::Nothing;
        done_ = true;
        return Do::Make;
    }
    void made(bool ok, uint64_t now) {
        have_ = ok, taken_ = false;
        if (!ok) done_ = false, next_ = now + kAgain;
    }
    void later(uint64_t now) { done_ = false, next_ = now + 5000; }
    bool have() const { return have_; }
    bool taken() const { return taken_; }

private:
    Do let() {
        const bool theirs = taken_;
        have_ = taken_ = false;
        return theirs ? Do::Release : Do::Remove;
    }
    bool have_ = false, taken_ = false, done_ = false;
    uint64_t next_ = 0;
};
}
