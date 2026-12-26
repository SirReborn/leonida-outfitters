#pragma once

#include <atomic>
#include <cstdint>

namespace stackbase {
enum Kind { kGame, kFiber, kUnknown, kLend };
struct Pair { uint64_t high = 0, low = 0; };

struct NotOwn {
    static constexpr uint64_t kForMs = 100;
    struct Row { std::atomic<uint64_t> top{0}, until{0}; } row[16];
    Row& at(uint64_t top) { return row[(top >> 16) & 15]; }
    bool known(uint64_t top, uint64_t now) { Row& r = at(top); return r.top.load() == top && now < r.until.load(); }
    void add(uint64_t top, uint64_t now) { Row& r = at(top); r.until = 0; r.top = top; r.until = now + kForMs; }
};

template <typename Own>
Kind kindOf(uint64_t stored, uint64_t top, Own&& own) {
    if (stored == top) return kGame;
    if (!own()) return kFiber;
    return stored ? kLend : kGame;
}

class Lend {
    uint64_t* at_ = nullptr;
    Pair old_, ours_;
public:
    Lend() = default;
    Lend(const Lend&) = delete;
    Lend& operator=(const Lend&) = delete;
    void begin(uint64_t* cells, Pair right) {
        at_ = cells;
        old_ = {cells[0], cells[1]};
        ours_ = right;
        cells[0] = right.high;
        cells[1] = right.low;
    }
    ~Lend() {
        if (at_ && at_[0] == ours_.high && at_[1] == ours_.low) at_[0] = old_.high, at_[1] = old_.low;
    }
};
}
