// Wardrobe Studio: the close view of her hand while a nail tile is in focus, and of her foot on a toenail tile. All rights reserved.
#include "handview.h"

#include <algorithm>
#include <cmath>
#include <cstdio>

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

constexpr float kDriftBody = 0.04f;
constexpr uint64_t kAwayMs = 800;
constexpr uint64_t kGlideMs = 700, kEnterMs = 450;
constexpr uint64_t kFirstMs = 1000, kAgainMs = 400, kOtherMs = 100;
constexpr uint64_t kOffMs = 250;
constexpr int kViewKey = 'H';
constexpr uint32_t kViewBone[3] = {kBoneRight, kBoneLeft, kBoneHead};
const char* const kViewName[7][3] = {{"", "", "face"}, {"right hand", "left hand", "face"}, {"right foot", "left foot", "face"}, {"chest", "chest", "face"},
                                     {"right armpit", "left armpit", "face"}, {"body", "body", "face"}, {"right leg", "left leg", "face"}};
const char* const kKeyWord[7][2] = {{"", ""}, {"HAND", "OTHER HAND"}, {"FOOT", "OTHER FOOT"}, {"CHEST", "CHEST"}, {"ARMPIT", "OTHER ARMPIT"}, {"BODY", "BODY"}, {"LEG", "OTHER LEG"}};

struct Aim { Vector3 at; float az, el, dist, fov = kFov; };
OwnCam g_own{"WARDROBESTUDIO_SALON_CAM", "salon"};
int g_view = 2, g_best = 0;
Kind g_kind = viewlogic::kNone;
Kind g_shown = viewlogic::kNone;
bool g_camGivenUp = false, g_auto = false, g_glide = false;
uint64_t g_glideAt = 0, g_glideMs = kGlideMs, g_chooseAt = 0, g_nailsAt = 0;
uint64_t g_begunAt = 0;
bool g_nailsOn = false, g_noFeet = false;
float g_heading = 0.f;
uint32_t g_faceItem = 0;
bool g_back = false;
bool g_stood = false;
Aim g_from{}, g_to{};
Vector3 g_camAt{};
float g_floor = 0.f;
bool g_real = false;
const char* g_tag = "salon";
Aim g_home{};
bool g_hasHome = false, g_leaving = false;
int g_swing = 0;
Ped g_other{};
int g_placedFor = -1;
constexpr float kSwing = 0.7f;
constexpr float kRealLegEl = 0.90f;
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

bool jointsOf(const Ped& p, int side, viewlogic::Joints* j) {
    constexpr uint32_t kNeck = joaat("skel_neck1"), kSpine = joaat("skel_spine3"), kArm[2] = {joaat("skel_r_upperarm"), joaat("skel_l_upperarm")};
    Vector3 neck, spine, arm[2], hip[2], knee, ankle;
    for (int i = 0; i < 2; ++i) if (!namedBone(p, kArm[i], &arm[i]) || !namedBone(p, kLeg[i].hip, &hip[i])) return false;
    if (!namedBone(p, kNeck, &neck) || !namedBone(p, kSpine, &spine) || !namedBone(p, kLeg[side].knee, &knee) || !namedBone(p, kLeg[side].ankle, &ankle)) return false;
    *j = {plain(neck), plain(spine), plain(arm[side]), viewlogic::plus(plain(hip[0]), viewlogic::minus(plain(hip[1]), plain(hip[0])), 0.5f), plain(knee), plain(ankle), plain(arm[1 - side])};
    return true;
}
viewlogic::Spot hairNow(const Ped& p, Kind kind, int side) {
    viewlogic::Joints j;
    return jointsOf(p, side, &j) ? viewlogic::hairSpot(kind, j, frontOf(p)) : viewlogic::Spot{};
}
void logHair(const Ped& p) {
    const Vector3 o = ENTITY::GET_ENTITY_COORDS(p, FALSE);
    const viewlogic::V f = frontOf(p);
    for (int i = 0; i < (viewlogic::hasSides(g_kind) ? 2 : 1); ++i) {
        const viewlogic::Spot s = hairNow(p, g_kind, i);
        const viewlogic::V d = viewlogic::minus(s.at, plain(o));
        ws::log("%s: body hair: %s: %s, %.2f ahead %.2f left %.2f over the floor, camera %.2f m away, %.2f rad to the side, %.2f up", g_tag, kViewName[g_kind][i], s.ok ? "found" : "joints NOT as expected",
                double(d.x * f.x + d.y * f.y), double(d.y * f.x - d.x * f.y), double(s.at.z - g_floor), double(s.dist), double(std::remainder(s.look.az - std::atan2(f.y, f.x), 6.2831853f)), double(s.look.el));
    }
}
Hand partOf(const Ped& p, Kind kind, int side) {
    if (viewlogic::isHair(kind)) {
        const viewlogic::Spot s = hairNow(p, kind, side);
        Hand h{};
        h.fingers = s.ok;
        h.at = world(s.at);
        h.nails = world(frontOf(p));
        return h;
    }
    if (kind != viewlogic::kFoot) return handOf(p, side);
    const FootNow n = footNow(p, side);
    Hand h{};
    h.fingers = n.foot.ok;
    h.at = world(n.foot.toes);
    h.nails = world(n.foot.nails);
    return h;
}
Aim aimFor(const Ped& p, Kind kind, int side, const Vector3& at, const Vector3& nails) {
    if (viewlogic::isHair(kind)) {
        const viewlogic::Spot s = hairNow(p, kind, side);
        const float el = g_real && kind == viewlogic::kLeg ? std::max(s.look.el, kRealLegEl) : s.look.el;
        return Aim{at, s.look.az + float(g_swing) * kSwing, el, s.dist > 0.f ? s.dist : 1.f, s.fov};
    }
    if (kind != viewlogic::kFoot) return aimOf(at, nails);
    const FootNow n = footNow(p, side);
    viewlogic::Foot f = n.foot;
    f.toes = plain(at), f.nails = plain(nails);
    const viewlogic::Look l = viewlogic::footLook(f, frontOf(p));
    return Aim{at, l.az, l.el, viewlogic::kFootDist};
}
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
int nextView() { return viewlogic::nextView(g_view, g_best, g_kind); }

constexpr uint64_t kModelMeasured = 0x1F7526F65BF39EC9ull;
constexpr uint64_t kRestEvery = 100;
viewlogic::Sunk g_sunk;
int g_sunkFor = -1;
uint64_t g_sunkNext = 0;
viewlogic::V g_sunkAt{};
const char* g_sunkPart = "";

void restDone() {
    if (g_sunkFor < 0) return;
    const char* const hand = kViewName[viewlogic::kHand][g_sunkFor];
    if (!g_sunk.seen) ws::log("salon: arm rest: %s: not measured (another chair, or a joint not found)", hand);
    else if (g_sunk.most <= -1.f) ws::log("salon: arm rest: %s: never over the rest, %.1f s", hand, double(g_sunk.all) / 1000.);
    else ws::log("salon: arm rest: %s: %s %.0f mm %s the rest at most (chair's space %.3f %.3f %.3f); in it %.1f of %.1f s, 10 mm or more %.1f s, longest clear %.1f s", hand, g_sunkPart,
                 double(std::fabs(g_sunk.most) * 1000.f), g_sunk.most >= 0.f ? "INSIDE" : "clear of", double(g_sunkAt.x), double(g_sunkAt.y), double(g_sunkAt.z), double(g_sunk.in) / 1000.,
                 double(g_sunk.all) / 1000., double(g_sunk.deep) / 1000., double(g_sunk.clear) / 1000.);
    g_sunkFor = -1;
}
void restTick(const Ped& p, int side, const Entity& chair, uint64_t now) {
    if (g_sunkFor != side) {
        restDone();
        g_sunk = {};
        g_sunkFor = side;
        g_sunkNext = 0;
    }
    if (now < g_sunkNext) return;
    g_sunkNext = now + kRestEvery;
    if (!ws::exists(chair) || vh::invoke<uint64_t>(0x6DEF2C9A2589560Cull, chair) != kModelMeasured) return;
    const viewlogic::V at = plain(ENTITY::GET_ENTITY_COORDS(chair, FALSE));
    const float heading = ENTITY::GET_ENTITY_HEADING(chair);
    static const char* const part[4] = {"index finger", "middle finger", "ring finger", "little finger"};
    float deepest = -1.f;
    for (int f = 0; f < 4; ++f) {
        Vector3 j[4];
        for (int k = 0; k < 3; ++k) if (!namedBone(p, kFinger[side][f][k], &j[k])) return;
        j[3] = add(j[2], unit(add(j[2], j[1], -1.f)), 0.02f);
        for (const Vector3& q : j) {
            const viewlogic::V local = viewlogic::inChair(plain(q), at, heading);
            const float d = viewlogic::restDepth(local);
            if (d > std::max(g_sunk.most, deepest)) g_sunkAt = local, g_sunkPart = part[f];
            deepest = std::max(deepest, d);
        }
    }
    g_sunk.see(deepest, now);
}

bool drawnAim(const Ped& p, Aim* a) {
    Vector3 cam, rot;
    float fov = 0;
    drawnCam(&cam, &rot, &fov);
    const float dist = apart(cam, bonePos(p, kBoneHead));
    if (!(fov > 5.f && fov < 90.f && dist > 0.2f && dist < 3.f && std::fabs(rot.y) < 0.05f && std::fabs(rot.x) < 1.2f)) return false;
    const float yaw = rot.z - std::atan(g_side * std::tan(fov / 57.29578f * 0.5f));
    const Vector3 look = vec(-std::sin(yaw) * std::cos(rot.x), std::cos(yaw) * std::cos(rot.x), std::sin(rot.x));
    *a = Aim{add(cam, look, dist), std::atan2(-look.y, -look.x), -rot.x, dist, fov};
    return true;
}
Aim eased(uint64_t now) {
    if (!g_glide) return g_to;
    float t = std::clamp(float(now - g_glideAt) / float(g_glideMs), 0.f, 1.f);
    if (t >= 1.f) g_glide = false;
    t = t * t * (3.f - 2.f * t);
    return Aim{add(g_from.at, add(g_to.at, g_from.at, -1.f), t), g_from.az + std::remainder(g_to.az - g_from.az, 6.2831853f) * t, g_from.el + (g_to.el - g_from.el) * t, g_from.dist + (g_to.dist - g_from.dist) * t, g_from.fov + (g_to.fov - g_from.fov) * t};
}
void put(const Aim& a) {
    const float el = std::clamp(a.el + kRaise, -1.2f, 1.45f), az = a.az + kAround;
    g_camAt = add(a.at, vec(std::cos(az) * std::cos(el), std::sin(az) * std::cos(el), std::sin(el)), a.dist);
    g_own.place(g_camAt, add(a.at, g_camAt, -1.f), a.dist, a.fov, g_side);
}

bool inTheWay(const Ped& p, Kind kind, int side, int swing) {
    if (!ws::exists(g_other)) return false;
    const int was = g_swing;
    g_swing = swing;
    const Hand h = partOf(p, kind, side);
    const Aim a = aimFor(p, kind, side, h.at, h.nails);
    g_swing = was;
    const Vector3 cam = add(a.at, vec(std::cos(a.az) * std::cos(a.el), std::sin(a.az) * std::cos(a.el), std::sin(a.el)), a.dist);
    return h.fingers && viewlogic::between(plain(cam), plain(a.at), plain(ENTITY::GET_ENTITY_COORDS(g_other, FALSE)));
}

bool freeView(const Ped& p, Kind kind, int first, int* side, int* swing) {
    for (const int turn : {0, 1, -1})
        for (int i = 0; i < (viewlogic::hasSides(kind) ? 2 : 1); ++i)
            if (!inTheWay(p, kind, i ? 1 - first : first, turn)) return *side = i ? 1 - first : first, *swing = turn, true;
    return false;
}

void leave(uint64_t now, const char* why) {
    static const char* reason = "";
    if (!g_own.on()) return;
    if (!g_hasHome) return end(why);
    if (!g_leaving) {
        g_leaving = true;
        reason = why;
        g_from = eased(now);
        g_to = g_home;
        g_glide = true;
        g_glideMs = kEnterMs;
        g_glideAt = now;
        g_placedFor = -1;
    }
    put(eased(now));
    if (!g_glide) return end(reason);
    if (!g_own.keep(now, g_camAt, kNearMax)) g_camGivenUp = true, g_shown = viewlogic::kNone;
}
}

bool on() { return g_own.on(); }
Kind shown() { return g_own.on() ? g_shown : viewlogic::kNone; }

void end(const char* why) {
    restDone();
    if (g_own.on() && viewlogic::isHair(g_shown)) ws::log("%s: view: off the %s: %s", g_tag, kViewName[g_shown][0], why);
    g_own.end(why);
    g_shown = viewlogic::kNone;
    g_leaving = g_hasHome = false;
}

void load() {
    g_own.load();
}

void other(const Ped& p) { g_other = p; }

void begin(float heading, float floor) {
    g_real = false;
    g_own.page = g_tag = "salon";
    g_other = Ped{};
    g_swing = 0;
    g_leaving = g_hasHome = false;
    g_floor = floor;
    g_kind = g_shown = viewlogic::kNone;
    g_view = 2;
    g_auto = g_camGivenUp = g_glide = g_nailsOn = g_noFeet = g_back = g_stood = false;
    g_heading = heading;
    g_nailsAt = 0;
    g_begunAt = ws::now();
    g_chooseAt = g_begunAt + kFirstMs;
}

void beginReal(float heading, float floor) {
    begin(heading, floor);
    g_real = true;
    g_own.page = g_tag = "real salon";
}

void tick(const Ped& p, Kind tile, uint32_t item, bool turning, const Entity& chair) {
    static Vector3 at{}, nails{};
    static int of = -1;
    static uint64_t last = 0, begun = 0, calm = 0, away = 0, still = 0;
    static Vector3 stillAt{};
    const uint64_t now = ws::now();

    if (tile != viewlogic::kNone) {
        if (g_nailsOn && tile != g_kind) {
            g_auto = g_noFeet = false;
            g_back = g_stood;
            g_view = 2;
            g_chooseAt = now + kOtherMs;
        }
        g_kind = tile;
        if (!g_nailsOn && now >= g_chooseAt) g_chooseAt = now + (viewlogic::isNail(tile) || g_real ? kOtherMs : kAgainMs);
        g_nailsOn = true;
        g_nailsAt = now;
    } else if (g_nailsOn && now - g_nailsAt > kOffMs) {
        g_nailsOn = g_auto = g_noFeet = g_back = false;
        g_view = 2;
        if (g_real) leave(now, "another section");
        else end("no nail tile in focus");
    }
    if (g_leaving) {
        if (!g_nailsOn || g_noFeet || (g_view == 2 && g_auto && item == g_faceItem)) return leave(now, "");
        g_leaving = false;
        if (!g_auto) g_chooseAt = now;
        g_back = true;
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
        bool read[2];
        const bool hand = g_kind == viewlogic::kHand;
        if (g_kind == viewlogic::kFoot) logFeet(p);
        if (viewlogic::isHair(g_kind)) logHair(p);
        const Vector3 seen = hand ? g_face : world(frontOf(p));
        for (int i = 0; i < 2; ++i) {
            const Hand h = partOf(p, g_kind, i);
            read[i] = h.fingers;
            score[i] = !hand && !h.fingers ? -2.f : dot(h.nails, unit(add(seen, vec(0.f, 0.f, 1.f), 0.7f)));
        }
        g_best = score[1] > score[0] ? 1 : 0;
        if (hand) g_best = read[1] && !read[0] ? 1 : 0;
        if (score[g_best] < -1.5f) {
            g_view = 2;
            g_noFeet = true;
            end("the place could not be found");
            return ws::log("salon: view: the %s could not be found: the game's own view stays", kViewName[g_kind][0]);
        }
        g_view = g_best;
        if (g_real && !freeView(p, g_kind, g_best, &g_view, &g_swing)) {
            g_view = 2;
            g_noFeet = true;
            leave(now, "the stylist is in the way");
            return ws::log("real salon: view: the stylist stands before the %s on every side: the game's own view stays", kViewName[g_kind][0]);
        }
        if (g_real && (g_view != g_best || g_swing)) ws::log("real salon: view: the stylist is in the way: the %s, %.1f rad to the side", kViewName[g_kind][g_view], double(float(g_swing) * kSwing));
        ws::detail("salon: view: the %s (right %.2f, left %.2f)", kViewName[g_kind][g_view], double(score[0]), double(score[1]));
    }
    if (g_auto && !g_noFeet && g_view == 2 && tile != viewlogic::kNone && item != g_faceItem) {
        g_view = g_best;
        g_back = true;
        ws::detail("salon: view: another tile: the %s again", kViewName[g_kind][g_view]);
    }

    const bool usable = g_auto && !g_camGivenUp && !g_noFeet;
    static bool wasH = false;
    const bool h = usable && keyDown(kViewKey);
    if (h && !wasH) {
        if (g_view == 2) g_back = true;
        g_view = nextView();
        if (g_view == 2) g_faceItem = item;
        ws::detail("salon: view: H: %s", kViewName[g_kind][g_view]);
    }
    wasH = h;
    if (usable && uikitKeyDown()) ui::pagePrompt(nextView() == 2 ? "FACE" : kKeyWord[g_kind][g_view == 2 ? 0 : 1], "H");
    if (g_view == 2 || !usable) { of = -1; return g_real ? leave(now, "face asked") : end("face asked"); }
    if (!ws::exists(p)) return end("the ped on the screen is gone");

    static uint64_t blocked = 0;
    if (g_real && g_own.on() && inTheWay(p, g_kind, g_view, g_swing)) {
        int side = g_view, swing = g_swing;
        if (!blocked) blocked = now;
        if (now - blocked >= kAwayMs && freeView(p, g_kind, g_view, &side, &swing)) {
            ws::log("real salon: view: the stylist walked into it: the %s, %.1f rad to the side", kViewName[g_kind][side], double(float(swing) * kSwing));
            g_view = side, g_swing = swing, blocked = 0;
        }
    } else blocked = 0;
    const int id = (int(g_kind) * 4 + g_view) * 4 + g_swing + 1;
    const Hand raw = partOf(p, g_kind, g_view);
    if (g_kind != viewlogic::kHand && !raw.fingers) return of == id ? void() : end("the place could not be found");
    if (of != id) { of = id; at = raw.at; nails = raw.nails; begun = calm = still = now; stillAt = raw.at; away = 0; last = now; }
    const float dt = std::clamp(float(now - last) / 1000.f, 0.f, 0.1f), k = 1.f - std::exp(-dt / kSmooth);
    last = now;
    at = add(at, add(raw.at, at, -1.f), k);
    nails = unit(add(nails, add(raw.nails, nails, -1.f), k));
    if (apart(raw.at, at) > kCalm) calm = now;
    if (apart(raw.at, stillAt) > viewlogic::kStill) stillAt = raw.at, still = now;
    const bool settled = viewlogic::settled(g_kind, g_own.on() ? g_shown : viewlogic::kNone, now - begun, now - calm, now - still,
                                             g_back || ((viewlogic::isNail(g_kind) || g_real) && now - g_begunAt >= viewlogic::kSeatedMs));
    static Vector3 nailsAt{};
    if (!g_own.on()) {
        g_placedFor = -1;
        if (!settled) return;
    }
    const bool other = g_placedFor != id && (g_shown != g_kind ? settled : now - begun >= (g_real ? 100u : 500u));
    if (g_placedFor == id && !turning && dot(nails, nailsAt) < std::cos(kAway)) { if (!away) away = now; } else away = 0;
    static uint64_t drift = 0;
    if (g_placedFor == id && !g_glide && apart(at, g_to.at) > (viewlogic::isHair(g_kind) ? kDriftBody : kDrift)) { if (!drift) drift = now; } else drift = 0;
    const bool moveNow = other || (away && now - away >= kAwayMs) || (drift && now - drift >= 500);
    const bool fresh = !g_own.on();
    if (fresh || moveNow) {
        if (g_shown != g_kind) at = raw.at, nails = raw.nails;
        const Aim was = eased(now), to = aimFor(p, g_kind, g_view, at, nails);
        g_from = was;
        g_to = to;
        g_glide = fresh ? (viewlogic::isNail(g_kind) || g_real) && drawnAim(p, &g_from) : g_real || g_shown == g_kind;
        if (fresh && g_real) g_hasHome = g_glide, g_home = g_from;
        g_glideMs = fresh ? kEnterMs : kGlideMs;
        g_glideAt = now;
        away = 0;
        g_placedFor = id;
        g_back = false;
        g_stood = true;
        if (g_shown != g_kind && !fresh) ws::log("%s: view: from the %s to the %s, %d ms after it was chosen", g_tag, kViewName[g_shown][0], kViewName[g_kind][g_view], int(now - begun));
        g_shown = g_kind;
        nailsAt = nails;
    }
    if (fresh) {
        if (!g_own.make()) { g_camGivenUp = true; return ws::log("salon: own camera: the game made none"); }
    }
    if (g_kind == viewlogic::kHand) restTick(p, g_view, chair, now); else restDone();
    put(eased(now));
    if (fresh) {
        g_own.show(now);
        const auto say = g_real ? &ws::log : &ws::detail;
        return say("%s: own camera at the %s, %.2f m over the floor, %d ms after the choice%s", g_tag, kViewName[g_kind][g_view], double(g_camAt.z - g_floor), int(now - begun), g_glide ? ", gliding" : "");
    }
    if (!g_own.keep(now, g_camAt, kNearMax)) g_camGivenUp = true, g_shown = viewlogic::kNone;
}
}
