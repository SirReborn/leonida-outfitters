// Leonida Outfitters: the opening look at the whole real studio room, off unless [Shop] studio_opening = 1. Part of room.cpp, like realroom.h. All rights reserved.
constexpr uint64_t kSweepMs = 3500, kSweepWaitMs = 10000;
constexpr V kSweepFrom{-4.0f, 3.1f, 2.35f}, kSweepAt{0.4f, -1.0f, 1.0f};
constexpr float kSweepFov = 62.f;
bool anyKeyNew(bool first) {
    static bool was[256], pad = false;
    bool fresh = false;
    const auto look = [&](bool& old, bool down) { fresh |= down && !old && !first, old = down; };
    for (int k = 1; k < 255; ++k) look(was[k], (GetAsyncKeyState(k) & 0x8000) != 0);
    VhPadState s{};
    look(pad, getPadState(&s) && s.buttons);
    return fresh;
}
struct Sweep {
    bool wanted = false, asked = false;
    camkit::OwnCam cam{"WARDROBESTUDIO_OPENING_CAM", "opening look"};
    Vector3 at0{}, at1{}, rot1{};
    float fov1 = 0, dist1 = 2.f;
    uint64_t made = 0, from = 0;
    void ask() { asked = wanted && g_real.in; }
    void end(const char* why) {
        asked = false;
        cam.end(why);
    }
    static Vector3 aim(const Vector3& rot) { return vec(-std::sin(rot.z) * std::cos(rot.x), std::cos(rot.z) * std::cos(rot.x), std::sin(rot.x)); }
    void begin(uint64_t now) {
        asked = false;
        camkit::drawnCam(&at1, &rot1, &fov1);
        const Vector3 stand = world({0, 0, 1.f});
        dist1 = camkit::apart(at1, stand);
        if (dist1 > 6.f || fov1 < 5.f || fov1 > 120.f) return ws::log("opening look: left out: the page's camera is not where it should be (%.1f m away, %.0f degrees)", dist1, fov1);
        at0 = world(kSweepFrom);
        if (!cam.make()) return ws::log("opening look: left out: the game made no camera");
        place(0.f);
        cam.show(now);
        made = now, from = 0;
        anyKeyNew(true);
        ws::log("opening look: from the corner to the page's camera %.2f m before the disc", dist1);
    }
    void place(float t) {
        t = t * t * (3.f - 2.f * t);
        const Vector3 at = camkit::add(at0, camkit::add(at1, at0, -1.f), t), a = camkit::unit(camkit::add(world(kSweepAt), at0, -1.f)), b = aim(rot1);
        cam.place(at, camkit::unit(camkit::add(a, camkit::add(b, a, -1.f), t)), std::max(1.f, camkit::apart(at, world({0, 0, 1.f}))), kSweepFov + (fov1 - kSweepFov) * t, 0.f);
        now_ = at;
    }
    Vector3 now_{};
    void tick() {
        const uint64_t now = ws::now();
        if (asked) return begin(now);
        if (!cam.on()) return;
        if (anyKeyNew(false)) return end("a key");
        if (!from) {
            if (!ui::faded()) from = now;
            else if (now - made > kSweepWaitMs) return end("the picture did not come back");
            return;
        }
        if (ui::faded()) return end("black again");
        const float t = float(now - from) / float(kSweepMs);
        if (t >= 1.f) return end("done");
        place(t);
        if (!cam.keep(now, now_, 0.1f) || cam.lost > 3) end("the game keeps its own view");
    }
} g_sweep;
