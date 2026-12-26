// Wardrobe Studio: what the game may add to a look of Jason or Lucia. No game calls, so tests\rule.cpp can run it.
// All rights reserved.
#pragma once
#include <algorithm>
#include <atomic>
#include <cstdint>
#include <iterator>

namespace fillrule {
constexpr uint32_t kNoBottom = 2, kNoTop = 4, kAddShoes = 0x80;
constexpr uint32_t kMark = 1;
constexpr uint32_t kAll = kNoBottom | kNoTop | kAddShoes;

constexpr uint32_t stopBefore(bool inUse, bool onePiece, uint32_t now, uint32_t left) {
    return !inUse ? left : onePiece ? now : kAll;
}

constexpr uint32_t flags(uint32_t given, uint32_t stopped) {
    const uint32_t game = given & kMark ? (given & ~(kMark | kNoBottom | kNoTop)) | kAddShoes : given;
    return (game | (stopped & (kNoBottom | kNoTop))) & ~(stopped & kAddShoes);
}

struct Lead {
    static constexpr uint64_t kHold = 1500;
    std::atomic<uint32_t> now{kAll};
    std::atomic<uint32_t> choice{kAll};
    std::atomic<bool> afterPiece{false};
    std::atomic<uint64_t> takenAt{0};
    std::atomic<uint32_t> named[16]{};
    std::atomic<uint32_t> at{0};
    std::atomic<uint32_t> pushed{0};
    uint32_t ids[128]{};
    int n = 0;

    void opens() { afterPiece.store(false, std::memory_order_relaxed); }

    uint32_t call(bool inUse, bool marked, uint32_t key, bool piece, uint32_t left, uint64_t time) {
        constexpr auto relaxed = std::memory_order_relaxed;
        if (marked) {
            afterPiece.store(piece, relaxed);
            if (!key) takenAt.store(time, relaxed);
            if (key && !piece) for (auto& k : named) k.store(0, relaxed);
            if (piece && named[(at.load(relaxed) - 1) % std::size(named)].load(relaxed) != key) named[at.fetch_add(1, relaxed) % std::size(named)].store(key, relaxed);
        }
        if (!inUse) return left;
        if (piece) return choice.load(relaxed);
        return !key && !marked && afterPiece.load(relaxed) && !justTaken(time) ? kAll & ~pushed.load(relaxed) : kAll;
    }

    uint32_t body(uint32_t missing, const uint32_t* worn, int count, uint64_t time) {
        const uint32_t gone = missing & ~now.load();
        uint32_t by = 0;
        if (gone && !justTaken(time))
            for (int i = 0; i < count && !by; i++)
                if (worn[i] && std::find(ids, ids + n, worn[i]) == ids + n && std::any_of(std::begin(named), std::end(named), [&](const auto& k) { return k.load() == worn[i]; })) by = worn[i];
        if (by) pushed |= gone;
        pushed &= missing;
        if (gone && !by && missing == kAll) pushed = 0;
        n = std::min(count, int(std::size(ids)));
        std::copy(worn, worn + n, ids);
        choice.store(missing & ~pushed);
        now.store(missing);
        return by;
    }

private:
    bool justTaken(uint64_t time) const {
        const uint64_t t = takenAt.load(std::memory_order_relaxed);
        return t && time - t < kHold;
    }
};
}
