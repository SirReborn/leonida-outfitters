// Wardrobe Studio: what our own cameras on the game's pages share (handview.cpp): places of bones, the drawn camera, one
// scripted camera that is made, kept on the screen and taken away. Our fiber only, no memory reads. All rights reserved.
#pragma once
#include "common.h"
#include "viewlogic.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>

namespace camkit {
constexpr uint32_t kBoneHead = 21030, kBoneRight = 22798, kBoneLeft = 34606;
constexpr uint64_t kDrawnAt = 0x13D4BE90ACAD1FDAull, kDrawnRot = 0x7A22D9359FD97A42ull, kDrawnFov = 0xE1AF7095FB508868ull, kDrawnNear = 0x5C1AA3DF0CD60C71ull;

constexpr uint64_t kSetFocus = 0xE48A98CDEE0CD449ull;
constexpr uint32_t kCamType = 0x019286A9u;

inline Vector3 vec(float x, float y, float z) { return Vector3{x, y, z, 0.f}; }
inline viewlogic::V plain(const Vector3& a) { return {a.x, a.y, a.z}; }
inline Vector3 world(const viewlogic::V& a) { return vec(a.x, a.y, a.z); }
constexpr uint32_t joaat(const char* s) {
    uint32_t h = 0;
    for (; *s; ++s) { h += uint8_t(*s); h += h << 10; h ^= h >> 6; }
    h += h << 3; h ^= h >> 11; h += h << 15;
    return h;
}
inline Vector3 add(const Vector3& a, const Vector3& b, float k = 1.f) { return vec(a.x + b.x * k, a.y + b.y * k, a.z + b.z * k); }
inline float dot(const Vector3& a, const Vector3& b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
inline Vector3 cross(const Vector3& a, const Vector3& b) { return vec(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x); }
inline Vector3 unit(const Vector3& a) { const float l = std::sqrt(dot(a, a)); return l > 1e-5f ? vec(a.x / l, a.y / l, a.z / l) : vec(0.f, 0.f, 0.f); }
inline float apart(const Vector3& a, const Vector3& b) { const Vector3 d = add(a, b, -1.f); return std::sqrt(dot(d, d)); }
inline Vector3 bonePos(const Ped& p, uint32_t bone) { return ENTITY::GET_WORLD_POSITION_OF_ENTITY_BONE(p, PED::GET_PED_BONE_INDEX(p, int(bone))); }
inline bool namedBone(const Ped& p, uint32_t name, Vector3* out) {
    const int i = ENTITY::GET_ENTITY_BONE_INDEX_BY_NAME(p, int(name));
    if (i < 0) return false;
    *out = ENTITY::GET_WORLD_POSITION_OF_ENTITY_BONE(p, i);
    return true;
}
struct Leg { uint32_t hip, knee, ankle, ball; };
constexpr Leg kLeg[2] = {{joaat("skel_r_thigh"), joaat("skel_r_calf"), joaat("skel_r_foot"), joaat("skel_r_toe0")},
                         {joaat("skel_l_thigh"), joaat("skel_l_calf"), joaat("skel_l_foot"), joaat("skel_l_toe0")}};
static_assert(kLeg[1].ankle == 0x3EC3BB37u && kLeg[0].ball == 0xC5AE0503u && kLeg[1].ball == 0x7E92B994u);

inline viewlogic::V lapOf(const Ped& p) {
    Vector3 h[2], k[2];
    for (int i = 0; i < 2; ++i) if (!namedBone(p, kLeg[i].hip, &h[i]) || !namedBone(p, kLeg[i].knee, &k[i])) return {};
    const viewlogic::V d{k[0].x + k[1].x - h[0].x - h[1].x, k[0].y + k[1].y - h[0].y - h[1].y, 0.f};
    return viewlogic::len(d) > 0.2f ? viewlogic::unit(d) : viewlogic::V{};
}
inline void drawnCam(Vector3* at, Vector3* rot, float* fov) {
    *at = vh::invoke<Vector3>(kDrawnAt);
    *rot = vh::invoke<Vector3>(kDrawnRot, 2);
    if (std::fabs(rot->x) > 1.7f || std::fabs(rot->z) > 3.3f) { rot->x /= 57.29578f; rot->y /= 57.29578f; rot->z /= 57.29578f; }
    *fov = vh::invoke<float>(kDrawnFov);
}

inline bool keyDown(int vk) {
    const UiKeyDownFn down = uikitKeyDown();
    if (!down) return false;
    blockGameKey(vk);
    DWORD pid = 0;
    const HWND w = GetForegroundWindow();
    return w && GetWindowThreadProcessId(w, &pid) && pid == GetCurrentProcessId() && down(vk) != 0;
}

struct OwnCam {
    const char* var;
    const char* page;
    int cam = -1, lost = 0;
    bool ok = false;
    uint64_t check = 0;

    bool on() const { return cam >= 0; }
    bool make() {
        lost = 0;
        ok = false;
        cam = CAM::CREATE_CAMERA(kCamType, FALSE);
        if (cam < 0) { cam = -1; return false; }
        SetEnvironmentVariableA(var, ws::fmt("%d", cam).c_str());
        CAM::SET_CAM_ACTIVE(cam, TRUE);
        return true;
    }
    void end(const char* why) {
        if (cam < 0) return;
        CAM::RENDER_SCRIPT_CAMS(FALSE, FALSE, 0, TRUE, FALSE, 0);
        CAM::SET_CAM_ACTIVE(cam, FALSE);
        CAM::DESTROY_CAM(cam, FALSE);
        cam = -1;
        SetEnvironmentVariableA(var, nullptr);
        ws::detail("%s: own camera ended (%s); asked again %d time(s)", page, why, lost);
    }
    void load() {
        char v[32] = {};
        if (!GetEnvironmentVariableA(var, v, sizeof v)) return;
        cam = atoi(v);
        end("the plugin was loaded again");
    }

    void place(const Vector3& at, const Vector3& look, float dist, float fov, float side) {
        const float aside = std::atan(side * std::tan(fov / 57.29578f * 0.5f));
        CAM::SET_CAM_COORD(cam, at, FALSE);
        CAM::SET_CAM_ROT(cam, vec(std::atan2(look.z, std::sqrt(look.x * look.x + look.y * look.y)), 0.f, std::atan2(-look.x, look.y) + aside), 2, FALSE);
        CAM::SET_CAM_FOV(cam, fov);
        vh::invoke<int>(kSetFocus, cam, dist);
    }
    void show(uint64_t now) {
        CAM::RENDER_SCRIPT_CAMS(TRUE, FALSE, 0, TRUE, FALSE, 0);
        check = now + 600;
    }

    bool keep(uint64_t now, const Vector3& at, float nearMax) {
        if (now < check) return true;
        const float off = apart(vh::invoke<Vector3>(kDrawnAt), at);
        const bool shown = CAM::IS_CAM_RENDERING(cam) && off < 0.5f;
        check = now + (shown ? 250 : 600);
        if (shown) {
            if (!ok) {
                const float nearAt = vh::invoke<float>(kDrawnNear);
                if (nearAt > nearMax && nearAt < 10.f) CAM::SET_CAM_NEAR_CLIP(cam, nearMax);
                ws::detail("%s: own camera is drawn", page);
            }
            return ok = true;
        }
        if (++lost == 1) ws::log("%s: own camera not drawn (%.2f m off): asked again", page, double(off));
        if (lost > 40) { end("the game takes the view back each time: given up"); return false; }
        CAM::SET_CAM_ACTIVE(cam, TRUE);
        CAM::RENDER_SCRIPT_CAMS(TRUE, FALSE, 0, TRUE, FALSE, 0);
        return true;
    }
};
}
