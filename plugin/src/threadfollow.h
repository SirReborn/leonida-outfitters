#pragma once

#include <cstdint>

namespace threadfollow {
constexpr double kQuietMs = 1500;
constexpr uint32_t kFrames = 30;
constexpr int kMost = 16;
constexpr double kLookMs = 250;
struct Watch {
    struct One { uint64_t th = 0; int32_t frame = 0; uint32_t frames = 0; };
    One seen[kMost];
    double step = -1;
    void clear() { *this = {}; }

    bool other(uint64_t th, int32_t frame, double now, double lastStep) {
        if (lastStep != step) {
            clear();
            step = lastStep;
        }
        One* o = nullptr;
        for (One& x : seen)
            if (x.th == th) { o = &x; break; }
        if (!o)
            for (One& x : seen)
                if (!x.th) { o = &x; break; }
        if (!o) {

            o = &seen[0];
            for (One& x : seen)
                if (int32_t(uint32_t(x.frame) - uint32_t(o->frame)) < 0) o = &x;
            if (int32_t(uint32_t(frame) - uint32_t(o->frame)) < 2) return false;
            *o = {};
        }
        if (o->th != th) *o = {th, frame, 1};
        else if (o->frame != frame) o->frame = frame, ++o->frames;
        return o->frames >= kFrames && now - lastStep >= kQuietMs;
    }
};

enum Answer { kStep, kNotOurs, kForeign, kFollow };
struct Owner { uint64_t th = 0, root = 0; };
template <class Same, class Own>
Answer ask(Watch& w, const Owner& page, bool ticks, uint64_t th, uint64_t root, int32_t frame, double now, double lastStep, Same&& same, Own&& own) {
    if (th == page.th && (root == page.root || same(root))) return kStep;
    if (!ticks || now - lastStep < kLookMs) return kNotOurs;
    if (!page.root || root != page.root) return kForeign;
    if (!same(root) || !own()) return kNotOurs;
    return w.other(th, frame, now, lastStep) ? kFollow : kNotOurs;
}
}
