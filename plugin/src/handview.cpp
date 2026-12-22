// Wardrobe Studio: the close view of her hand while a nail tile is in focus, and of her foot on a toenail tile. All rights reserved.
#include "handview.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>

#include "camkit.h"
#include "ui.h"

namespace handview {
namespace {
using namespace camkit;
using viewlogic::Kind;
constexpr float kDist = 0.36f;
constexpr float kRaise = 0.f;
constexpr float kAround = 0.f;
constexpr float kFov = 28.f;
constexpr float kNearMax = 0.10f;
constexpr float kElMin = 0.35f, kElMax = 1.15f;
constexpr float kFaceShare = 0.6f;
constexpr float kSmooth = 0.6f;
constexpr float kCalm = 0.03f;
constexpr float kAway = 0.35f;
constexpr float kDrift = 0.012f;

constexpr uint64_t kAwayMs = 800;
constexpr uint64_t kSettleMs = 1200, kSettleMaxMs = 4000, kGlideMs = 700;
constexpr uint64_t kFirstMs = 1000, kAgainMs = 400;
constexpr uint64_t kOffMs = 250;
constexpr int kViewKey = 'H';
constexpr uint32_t kViewBone[3] = {kBoneRight, kBoneLeft, kBoneHead};
const char* const kViewName[3][3] = {{"", "", "face"}, {"right hand", "left hand", "face"}, {"right foot", "left foot", "face"}};

struct Aim { Vector3 at; float az, el, dist; };
OwnCam g_own{"WARDROBESTUDIO_SALON_CAM", "salon"};
int g_view = 2, g_best = 0;
Kind g_kind = viewlogic::kNone;
Kind g_shown = viewlogic::kNone;
bool g_camGivenUp = false, g_auto = false, g_glide = false;
uint64_t g_glideAt = 0, g_chooseAt = 0, g_nailsAt = 0;
bool g_nailsOn = false, g_noFeet = false;
float g_heading = 0.f;
Aim g_from{}, g_to{};
Vector3 g_camAt{};
float g_side = 0.f;

static_assert(joaat("skel_l_finger12") == 0x05280537u && joaat("skel_r_finger20") == 0x20103C31u);
constexpr uint32_t kFinger[2][4][3] = {
    {{joaat("skel_r_finger10"), joaat("skel_r_finger11"), joaat("skel_r_finger12")}, {joaat("skel_r_finger20"), joaat("skel_r_finger21"), joaat("skel_r_finger22")},
     {joaat("skel_r_finger30"), joaat("skel_r_finger31"), joaat("skel_r_finger32")}, {joaat("skel_r_finger40"), joaat("skel_r_finger41"), joaat("skel_r_finger42")}},
    {{joaat("skel_l_finger10"), joaat("skel_l_finger11"), joaat("skel_l_finger12")}, {joaat("skel_l_finger20"), joaat("skel_l_finger21"), joaat("skel_l_finger22")},
     {joaat("skel_l_finger30"), joaat("skel_l_finger31"), joaat("skel_l_finger32")}, {joaat("skel_l_finger40"), joaat("skel_l_finger41"), joaat("skel_l_finger42")}}};

struct Hand { Vector3 at, nails; bool fingers, turned; };
Hand handOf(const Ped& p, int side) {
    Hand h{};
    const Vector3 wrist = bonePos(p, kViewBone[side]);
    h.at = wrist;
    h.nails = vec(0.f, 0.f, 1.f);
    Vector3 j[4][3];
    for (int f = 0; f < 4; ++f)
        for (int k = 0; k < 3; ++k) {
            const int i = ENTITY::GET_ENTITY_BONE_INDEX_BY_NAME(p, int(kFinger[side][f][k]));
            if (i < 0) return h;
            j[f][k] = ENTITY::GET_WORLD_POSITION_OF_ENTITY_BONE(p, i);
            if (apart(j[f][k], wrist) > 0.3f) return h;
        }
    Vector3 ends = vec(0.f, 0.f, 0.f), along = ends, bend = ends;
    for (const auto& f : j) {
        const Vector3 a = unit(add(f[1], f[0], -1.f)), b = unit(add(f[2], f[1], -1.f));
        ends = add(ends, f[2], 0.25f);
        along = add(along, b);
        bend = add(bend, add(b, a, -1.f));
    }
    const Vector3 across = add(j[3][0], j[0][0], -1.f);
    Vector3 n = unit(side == 0 ? cross(across, along) : cross(along, across));
    if (dot(n, n) < 0.5f) return h;
    if (dot(bend, bend) > 0.16f && dot(unit(bend), n) > 0.3f) { n = vec(-n.x, -n.y, -n.z); h.turned = true; }
    h.at = ends;
    h.nails = n;
    h.fingers = true;
    return h;
}
Vector3 g_face{};
Aim aimOf(const Vector3& at, const Vector3& nails) {
    const Vector3 d = unit(add(unit(nails), g_face, kFaceShare));
    const float flat = std::sqrt(d.x * d.x + d.y * d.y);
    Aim a{at, std::atan2(d.y, d.x), std::clamp(std::atan2(d.z, flat), kElMin, kElMax), kDist};
    const float home = std::atan2(g_face.y, g_face.x);
    const float off = std::remainder(a.az - home, 6.2831853f);
    a.az = home + std::clamp(flat > 0.1f ? off : 0.f, -1.2f, 1.2f);
    return a;
}

struct FootNow { viewlogic::Foot foot; viewlogic::V knee, ankle; bool named = false; };
FootNow footNow(const Ped& p, int side) {
    FootNow n;
    Vector3 k, a, b;
    if (!namedBone(p, kLeg[side].knee, &k) || !namedBone(p, kLeg[side].ankle, &a) || !namedBone(p, kLeg[side].ball, &b)) return n;
    n.named = true;
    n.knee = plain(k), n.ankle = plain(a);
    n.foot = viewlogic::footOf(n.knee, n.ankle, plain(b));
    return n;
}
viewlogic::V frontOf(const Ped& p) {
    const viewlogic::V lap = lapOf(p);
    return viewlogic::len(lap) > 0.5f ? lap : plain(g_face);
}
Hand partOf(const Ped& p, Kind kind, int side) {
    if (kind != viewlogic::kFoot) return handOf(p, side);
    const FootNow n = footNow(p, side);
    Hand h{};
    h.fingers = n.foot.ok;
    h.at = world(n.foot.toes);
    h.nails = world(n.foot.nails);
    return h;
}
Aim aimFor(const Ped& p, Kind kind, int side, const Vector3& at, const Vector3& nails) {
    if (kind != viewlogic::kFoot) return aimOf(at, nails);
    const FootNow n = footNow(p, side);
    viewlogic::Foot f = n.foot;
    f.toes = plain(at), f.nails = plain(nails);
    const viewlogic::Look l = viewlogic::footLook(f, frontOf(p));
    return Aim{at, l.az, l.el, viewlogic::kFootDist};
}
float g_floor = 0.f;
void logFeet(const Ped& p) {
    const viewlogic::V f = frontOf(p);
    const Vector3 o = ENTITY::GET_ENTITY_COORDS(p, FALSE);
    for (int i = 0; i < 2; ++i) {
        const FootNow n = footNow(p, i);
        const auto put = [&](const viewlogic::V& b) {
            const viewlogic::V d = viewlogic::minus(b, plain(o));
            return ws::fmt("%.2f %.2f %.2f", double(d.x * f.x + d.y * f.y), double(d.y * f.x - d.x * f.y), double(b.z - g_floor));
        };
        ws::detail("salon: feet: %s: bones %s, foot %s; toes %s | ankle %s | knee %s; nails face up %.2f", kViewName[viewlogic::kFoot][i], n.named ? "found" : "NOT found",
                n.foot.ok ? "read" : "NOT as expected", put(n.foot.toes).c_str(), put(n.ankle).c_str(), put(n.knee).c_str(), double(n.foot.nails.z));
    }
}

bool onScreen(const Vector3& p, float* right, float* up, float* dist) {
    Vector3 at, rot;
    float fov = 0;
    drawnCam(&at, &rot, &fov);
    const Vector3 f = vec(-std::sin(rot.z) * std::cos(rot.x), std::cos(rot.z) * std::cos(rot.x), std::sin(rot.x)), r = vec(std::cos(rot.z), std::sin(rot.z), 0.f);
    const Vector3 u = cross(r, f), d = add(p, at, -1.f);
    const float depth = dot(d, f), t = std::tan(std::clamp(fov, 5.f, 120.f) / 57.29578f * 0.5f);
    *dist = std::sqrt(dot(d, d));
    if (depth < 0.01f) return false;
    *right = dot(d, r) / depth / t;
    *up = dot(d, u) / depth / t;
    return true;
}

int nextView() { return g_view == g_best ? 1 - g_best : g_view == 2 ? g_best : 2; }
}

bool on() { return g_own.on(); }
bool onFeet() { return g_own.on() && g_shown == viewlogic::kFoot; }

void end(const char* why) {
    g_own.end(why);
    g_shown = viewlogic::kNone;
}

void load() { g_own.load(); }

void begin(float heading, float floor) {
    g_floor = floor;
    g_kind = g_shown = viewlogic::kNone;
    g_view = 2;
    g_auto = g_camGivenUp = g_glide = g_nailsOn = g_noFeet = false;
    g_heading = heading;
    g_nailsAt = 0;
    g_chooseAt = ws::now() + kFirstMs;
}

void tick(const Ped& p, Kind tile, bool turning) {
    static Vector3 at{}, nails{};
    static int of = -1;
    static uint64_t last = 0, begun = 0, calm = 0, away = 0;
    const uint64_t now = ws::now();

    if (tile != viewlogic::kNone) {
        if (g_nailsOn && tile != g_kind) {
            g_auto = g_noFeet = false;
            g_view = 2;
            g_chooseAt = now + kAgainMs;
        }
        g_kind = tile;
        if (!g_nailsOn && now >= g_chooseAt) g_chooseAt = now + kAgainMs;
        g_nailsOn = true;
        g_nailsAt = now;
    } else if (g_nailsOn && now - g_nailsAt > kOffMs) {
        g_nailsOn = g_auto = g_noFeet = false;
        g_view = 2;
        end("no nail tile in focus");
    }
    if (g_view == 2 && !g_auto) {
        of = -1;
        if (!g_nailsOn || now < g_chooseAt || g_camGivenUp || !ws::exists(p)) return;
        g_auto = true;
        if (!g_own.on()) {
        Vector3 cam, rot;
        float fov = 0, up = 0, d = 0;
        drawnCam(&cam, &rot, &fov);
        const Vector3 head = bonePos(p, kBoneHead);
        g_face = unit(vec(cam.x - head.x, cam.y - head.y, 0.f));
        if (dot(g_face, g_face) < 0.5f) g_face = vec(-std::sin(g_heading), std::cos(g_heading), 0.f);
        g_side = 0.f;
        if (onScreen(head, &g_side, &up, &d)) g_side = std::clamp(g_side, -1.f, 1.f);
        }
        float score[2];
        if (g_kind == viewlogic::kFoot) logFeet(p);
        const Vector3 seen = g_kind == viewlogic::kFoot ? world(frontOf(p)) : g_face;
        for (int i = 0; i < 2; ++i) {
            const Hand h = partOf(p, g_kind, i);
            score[i] = g_kind == viewlogic::kFoot && !h.fingers ? -2.f : dot(h.nails, unit(add(seen, vec(0.f, 0.f, 1.f), 0.7f)));
        }
        g_best = score[1] > score[0] ? 1 : 0;
        if (score[g_best] < -1.5f) {
            g_view = 2;
            g_noFeet = true;
            end("her feet could not be found");
            return ws::log("salon: view: her feet could not be found: the game's own view stays");
        }
        g_view = g_best;
        ws::detail("salon: view: the %s (right %.2f, left %.2f)", kViewName[g_kind][g_view], double(score[0]), double(score[1]));
    }

    const bool usable = g_auto && !g_camGivenUp && !g_noFeet;
    static bool wasH = false;
    const bool h = usable && keyDown(kViewKey);
    if (h && !wasH) {
        g_view = nextView();
        ws::detail("salon: view: H: %s", kViewName[g_kind][g_view]);
    }
    wasH = h;
    if (usable && uikitKeyDown()) ui::pagePrompt(nextView() == 2 ? "FACE" : g_kind == viewlogic::kFoot ? (g_view == 2 ? "FOOT" : "OTHER FOOT") : g_view == 2 ? "HAND" : "OTHER HAND", "H");
    if (g_view == 2 || !usable) { of = -1; return end("face asked"); }
    if (!ws::exists(p)) return end("the ped on the screen is gone");

    const int id = int(g_kind) * 4 + g_view;
    const Hand raw = partOf(p, g_kind, g_view);
    if (g_kind == viewlogic::kFoot && !raw.fingers) return of == id ? void() : end("her foot could not be found");
    if (of != id) { of = id; at = raw.at; nails = raw.nails; begun = calm = now; away = 0; last = now; }
    const float dt = std::clamp(float(now - last) / 1000.f, 0.f, 0.1f), k = 1.f - std::exp(-dt / kSmooth);
    last = now;
    at = add(at, add(raw.at, at, -1.f), k);
    nails = unit(add(nails, add(raw.nails, nails, -1.f), k));
    if (apart(raw.at, at) > kCalm) calm = now;
    const bool settled = (now - begun >= kSettleMs && now - calm >= 400) || now - begun >= kSettleMaxMs;
    static int placedFor = -1;
    static Vector3 nailsAt{};
    if (!g_own.on()) {
        placedFor = -1;
        if (!settled) return;
    }
    const bool other = placedFor != id && (g_shown != g_kind ? settled : now - begun >= 500);
    if (placedFor == id && !turning && dot(nails, nailsAt) < std::cos(kAway)) { if (!away) away = now; } else away = 0;
    static uint64_t drift = 0;
    if (placedFor == id && !g_glide && apart(at, g_to.at) > kDrift) { if (!drift) drift = now; } else drift = 0;
    const bool moveNow = other || (away && now - away >= kAwayMs) || (drift && now - drift >= 500);
    const auto eased = [&] {
        if (!g_glide) return g_to;
        float t = std::clamp(float(now - g_glideAt) / float(kGlideMs), 0.f, 1.f);
        if (t >= 1.f) g_glide = false;
        t = t * t * (3.f - 2.f * t);
        return Aim{add(g_from.at, add(g_to.at, g_from.at, -1.f), t), g_from.az + std::remainder(g_to.az - g_from.az, 6.2831853f) * t, g_from.el + (g_to.el - g_from.el) * t, g_to.dist};
    };
    const bool fresh = !g_own.on();
    if (fresh || moveNow) {
        const Aim was = eased(), to = aimFor(p, g_kind, g_view, at, nails);
        g_from = was;
        g_to = to;
        g_glide = !fresh && g_shown == g_kind;
        g_glideAt = now;
        away = 0;
        placedFor = id;
        if (g_shown != g_kind && !fresh) ws::detail("salon: own camera goes to the %s", kViewName[g_kind][g_view]);
        g_shown = g_kind;
        nailsAt = nails;
    }
    if (fresh) {
        if (!g_own.make()) { g_camGivenUp = true; return ws::log("salon: own camera: the game made none"); }
    }
    const Aim a = eased();
    const float el = std::clamp(a.el + kRaise, -0.2f, 1.45f), az = a.az + kAround;
    g_camAt = add(a.at, vec(std::cos(az) * std::cos(el), std::sin(az) * std::cos(el), std::sin(el)), a.dist);
    g_own.place(g_camAt, add(a.at, g_camAt, -1.f), a.dist, kFov, g_side);
    if (fresh) {
        g_own.show(now);
        return ws::detail("salon: own camera at the %s, %.2f m over the floor", kViewName[g_kind][g_view], double(g_camAt.z - g_floor));
    }
    if (!g_own.keep(now, g_camAt, kNearMax)) g_camGivenUp = true, g_shown = viewlogic::kNone;
}
}
