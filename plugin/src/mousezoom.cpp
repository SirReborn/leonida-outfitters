#include "mousezoom.h"

#include <cstring>

#include "camkit.h"
#include "pagecall.h"
#include "ui.h"

namespace mousezoom {
namespace {
constexpr uint64_t kSetControl = 0x045C4FA1175DA798ull;
constexpr uint32_t kAccept[] = {0xC7B5340Au, 0x43DBF61Fu, 0x5734A944u};
struct Button { int vk; uint32_t action; TriggerRamp ramp; bool armed = false, used = false; };
Button g_b[2] = {{VK_RBUTTON, 0x26E9DC00u}, {VK_LBUTTON, 0x8CC9CD42u}};
uint64_t g_last = 0;

constexpr uint64_t kShotHash = 0xF46039C0A1F8A7E0ull, kCamHash = 0x4DF821B19A4208A4ull, kSlotHash = 0x5FFE46B65CB6CE33ull;
struct Ends { float in = -1.f, out = -1.f, wideIn = -1.f, wideOut = -1.f; } g_ends;
int g_said = 0;
float num(uint64_t p) {
    const uint32_t u = pagecall::f32(p);
    float v;
    memcpy(&v, &u, sizeof v);
    return v;
}
void put(uint64_t p, float v) { memcpy(reinterpret_cast<void*>(p), &v, sizeof v); }
bool isAbout(float a, float b) { return std::fabs(a - b) < 0.0005f; }
void slot(uint64_t cam, uint32_t off, float from, float to) {
    const uint64_t s = pagecall::f64(cam + off);
    if (from > 0.f && pagecall::typeHash(s) == kSlotHash && isAbout(num(s + 0x20), from)) put(s + 0x20, to);
}
}

RoomWalls g_walls;
void walls(const RoomWalls& w) { g_walls = w; }
void widen(uint64_t scene, bool stands) {
    const uint64_t shot = scene ? pagecall::f64(scene + 0x78) : 0, cam = scene ? pagecall::f64(scene + 0x1A8) : 0;
    const bool fits = pagecall::typeHash(shot) == kShotHash && pagecall::typeHash(cam) == kCamHash && !(pagecall::f32(cam + 0x14C) & 512);
    if (!fits) {
        g_ends = {};
        if (stands && !(g_said & 1)) g_said |= 1, ws::log("tattoo zoom: shot %llX, camera %llX: not what we know, left alone", (unsigned long long)pagecall::typeHash(shot), (unsigned long long)pagecall::typeHash(cam));
        return;
    }
    const float in = num(shot + 0x64), out = num(shot + 0x68);
    const bool ours = g_ends.wideOut >= 0.f && isAbout(in, g_ends.wideIn) && isAbout(out, g_ends.wideOut);
    if (!stands) {
        if (ours) {
            put(shot + 0x64, g_ends.in), put(shot + 0x68, g_ends.out);
            slot(cam, 0x158, g_ends.wideIn, g_ends.in > 0.f ? g_ends.in : num(shot + 0x50));
            slot(cam, 0x168, g_ends.wideOut, g_ends.out > 0.f ? g_ends.out : num(shot + 0x50));
        }
        g_ends = {};
        return;
    }
    if (!ours) {

        const float tilt = std::min(num(shot + 0x40), num(shot + 0x4C)), most = std::min(g_walls.most(num(shot + 0x08), num(shot + 0x0C), num(shot + 0x44), tilt), g_walls.most(num(shot + 0x08), num(shot + 0x0C), num(shot + 0x48), tilt));
        const ShotRange r{std::min(num(shot + 0x40), num(shot + 0x4C)), num(shot + 0x10), num(shot + 0x50), in, out, num(shot + 0x70), most};
        g_ends = {};
        if (!r.usable()) {
            if (!(g_said & 2)) g_said |= 2, ws::log("tattoo zoom: a shot without a zoom of the usual kind (distance %.2f, in %.2f, out %.2f, view %.0f): left alone", r.dist, in, out, r.fov);
            return;
        }
        g_ends = {in, out, r.wideIn(), r.wideOut()};
        put(shot + 0x64, g_ends.wideIn), put(shot + 0x68, g_ends.wideOut);
        ws::detail("tattoo zoom: distance %.2f, in %.2f -> %.2f, out %.2f -> %.2f", r.dist, in, g_ends.wideIn, out, g_ends.wideOut);
    }
    slot(cam, 0x158, g_ends.in, g_ends.wideIn);
    slot(cam, 0x168, g_ends.out, g_ends.wideOut);
}

bool tick(bool stands, bool right, bool tiles) {
    const uint64_t now = ws::now(), ms = now - g_last;
    g_last = now;
    bool held = false;
    for (Button& b : g_b) {
        const bool counts = stands && (right || b.vk != VK_RBUTTON);
        const bool down = counts && camkit::keyDown(b.vk);
        if (!counts) b.armed = false;
        else if (!down) b.armed = true;
        const float v = b.ramp.step(down && b.armed, ms);
        if (b.vk == VK_LBUTTON) held = down && b.armed;
        if (v <= 0.f) continue;
        for (const int pad : {0, 2}) vh::invoke<int>(kSetControl, pad, b.action, v);
        if (!b.used) b.used = true, ws::detail("mouse zoom: %s button feeds %08X", b.vk == VK_RBUTTON ? "right" : "left", b.action);
    }
    static uint64_t heldAt = 0;
    if (held) heldAt = now;
    if (tiles && heldAt && now - heldAt < 250)
        for (const int pad : {0, 2})
            for (const uint32_t a : kAccept) PAD::DISABLE_CONTROL_ACTION(pad, a, FALSE);
    return held;
}
}
