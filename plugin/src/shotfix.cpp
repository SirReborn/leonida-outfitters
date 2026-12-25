// Wardrobe Studio: puts our numbers into the shots of shotfix.h and lets the scene show them. All rights reserved.
#include "shotfix.h"

#include <cstring>

#include "common.h"
#include "mousezoom.h"
#include "pagecall.h"

namespace shotfix {
namespace {
constexpr uint32_t kFnShow = 0x318746;
constexpr uint64_t kShotHash = 0xF46039C0A1F8A7E0ull, kSizeHash = 0x8221CCC72C4174A2ull;
constexpr uint16_t kSized[] = {0x08, 0x0C, 0x10, 0x50, 0x58, 0x5C};
const Fix* g_stand = nullptr;
uint32_t g_due = 0;
bool g_off = false;
uint32_t g_said = 0;
uint32_t g_before = 0;
uint32_t g_odd = 0;
struct { const Fix* of = nullptr; uint32_t nums[kMostNums], wholes[4]; } g_was;
float num(uint64_t p) {
    const uint32_t u = pagecall::f32(p);
    float v;
    memcpy(&v, &u, sizeof v);
    return v;
}
template <class T> void put(uint64_t p, T v) { static_assert(sizeof v == 4); memcpy(reinterpret_cast<void*>(p), &v, 4); }

struct Size {
    float by = 1.f;
    uint32_t bits = 0;
    bool on(uint16_t at) const {
        if (at == 0x80) return bits & 4;
        if (bits & 1) for (const uint16_t p : kSized) if (p == at) return true;
        return false;
    }
    float after(uint16_t at, float v, int shows) const {
        if (on(at)) while (shows--) v *= by;
        return v;
    }
};
Size sizeOf(uint64_t scene) {
    const uint64_t o = pagecall::f64(scene + 0x108);
    if (pagecall::typeHash(o) != kSizeHash) return {};
    const Size s{num(o + 0x30), pagecall::f32(o + 0x34)};
    return s.by > 0.5f && s.by < 2.f ? s : Size{};
}
void unshow(uint64_t shot, const Size& z) {
    for (const uint16_t at : kSized) if (z.on(at)) put(shot + at, num(shot + at) / z.by);
    if (z.on(0x80)) put(shot + 0x80, num(shot + 0x80) / z.by);
}
constexpr int kMostShows = 2;

uint16_t differsAt(uint64_t shot, const Fix& f, bool ours, const Size& z, int shows) {
    for (const Num& n : f.nums) {
        if (n.at == 0x64 || n.at == 0x68 || (!ours && !n.known)) continue;
        if (!same(num(shot + n.at), z.after(n.at, ours ? n.ours : n.game, shows))) return n.at;
    }
    for (const Whole& n : f.wholes) {
        if ((n.at == kBlendTime || n.at == kBlendCurve) && !f.timeOnly) continue;
        if (!(ours ? n.at == 0x6C : !n.known) && pagecall::f32(shot + n.at) != (ours ? n.ours : n.game)) return n.at;
    }
    return 0;
}
bool isFix(uint64_t shot, const Fix& f, bool ours, const Size& z) {
    for (int i = 0; i <= kMostShows; ++i) if (!differsAt(shot, f, ours, z, i)) return true;
    return false;
}
void putOurs(uint64_t shot, const Fix& f) {
    g_was.of = &f;
    for (size_t i = 0; i < f.nums.size(); ++i) g_was.nums[i] = pagecall::f32(shot + f.nums[i].at), put(shot + f.nums[i].at, f.nums[i].ours);
    for (size_t i = 0; i < f.wholes.size(); ++i) g_was.wholes[i] = pagecall::f32(shot + f.wholes[i].at), put(shot + f.wholes[i].at, f.wholes[i].ours);
}
void putGame(uint64_t shot, const Fix& f) {
    for (size_t i = 0; i < f.nums.size(); ++i) {
        if (f.nums[i].known) put(shot + f.nums[i].at, f.nums[i].game);
        else if (g_was.of == &f) put(shot + f.nums[i].at, g_was.nums[i]);
    }
    for (size_t i = 0; i < f.wholes.size(); ++i) {
        if (f.wholes[i].known) put(shot + f.wholes[i].at, f.wholes[i].game);
        else if (g_was.of == &f) put(shot + f.wholes[i].at, g_was.wholes[i]);
    }
}
const Fix* find(uint64_t shot, bool male, bool ours, const Size& z) {
    for (const Fix& f : kFixes) if (f.male == male && isFix(shot, f, ours, z)) return &f;
    return nullptr;
}
const Fix* wanted(uint32_t area, bool male, View view) {
    const Fix* plain = nullptr;
    for (const Fix& f : kFixes) {
        if (f.area != area || f.male != male) continue;
        if (f.view == view) return &f;
        if (f.view == kAsShot) plain = &f;
    }
    return plain;
}

void sayOdd(uint64_t shot, uint32_t shown, bool male, const Size& z) {
    for (const Fix& f : kFixes) {
        const uint32_t bit = 1u << (&f - kFixes);
        if (f.area != shown || f.male != male || g_odd & bit) continue;
        g_odd |= bit;
        int shows = 0;
        for (int i = 1; i <= kMostShows; ++i) if (differsAt(shot, f, false, z, i) > differsAt(shot, f, false, z, shows)) shows = i;
        const uint16_t at = differsAt(shot, f, false, z, shows);
        for (const Num& n : f.nums) if (n.at == at) ws::log("tattoo shot: %08X left as it is: +0x%X is %.4f, expected %.4f, height factor %.4f (%s)", shown, at, num(shot + at), z.after(at, n.game, shows), z.by, f.what);
        for (const Whole& n : f.wholes) if (n.at == at) ws::log("tattoo shot: %08X left as it is: +0x%X is %u, expected %u (%s)", shown, at, pagecall::f32(shot + at), n.game, f.what);
    }
}
}

bool tick(uint64_t thread, uint64_t scene, bool stands, bool male) {
    uint64_t shot = scene ? pagecall::f64(scene + 0x78) : 0;
    if (pagecall::typeHash(shot) != kShotHash) shot = 0;
    const Size size = shot ? sizeOf(scene) : Size{};
    const Fix* now = shot ? find(shot, male, true, size) : nullptr;
    if (!stands) {
        if (now) {
            mousezoom::widen(scene, false);
            putGame(shot, *now);
        }
        g_stand = nullptr;
        g_due = 0;
        g_before = 0;
        g_off = false;
        return false;
    }
    if (!shot || g_off) return false;
    const uint32_t shown = pagecall::f32(scene + 0x1A4);
    if (g_stand && shown != g_stand->area) g_stand = nullptr;
    if (shown != g_due) g_due = 0;
    const bool glide = glides(g_before, shown);
    g_before = shown;
    const View view = viewOf(pagecall::f32(scene + 0x8C));
    const Fix* game = now ? nullptr : find(shot, male, false, size);
    uint32_t area = 0;
    bool fresh = false;
    if (const Fix* any = now ? now : game) {
        const Fix* want = wanted(any->area, male, view);
        if (now && now != want) {
            if (!(pagecall::f32(scene + 0x60) & 64)) {
                putGame(shot, *now);
                if (want) putOurs(shot, *want);
                now = want;
                area = any->area;
                fresh = true;
            }
        } else if (!now && want) {
            putOurs(shot, *want);
            now = want;
            area = any->area;
            fresh = true;
            const uint32_t bit = 1u << (want - kFixes);
            if (!(g_said & bit)) g_said |= bit, ws::log("tattoo shot: %s", want->what);
        } else if (!now && g_stand && g_stand->area == any->area) area = any->area;
    }
    if (!now && !game && pagecall::f32(scene + 0x1B0) == 0xFFFFFFFFu && !(pagecall::f32(scene + 0x60) & 64)) sayOdd(shot, shown, male, size);
    if (glide && !fresh) unshow(shot, size);
    if (glide || (area && shown == area)) g_due = shown;
    if (!g_due && now && shown == now->area) g_stand = now;
    if (!g_due || pagecall::f32(scene + 0x1B0) != 0xFFFFFFFFu) return false;
    g_due = 0;
    g_stand = now && shown == now->area ? now : nullptr;
    const uint64_t a[1] = {scene};
    uint64_t r[4] = {};
    if (!pagecall::call(thread, pagecall::shared(), kFnShow, "tattoo shot func_318746", a, 1, r, 0, true)) {
        g_off = true;
        ws::log("tattoo shot: the call failed, shots stay as the game has them");
    }
    return true;
}
}
