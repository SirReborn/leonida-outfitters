// Wardrobe Studio: the plan of the wardrobe's own room. Which prop, where its middle is (metres from the middle of the floor), how it is turned. No game calls.
#pragma once
#include <cmath>
#include <cstdint>
#include <vector>

namespace room_plan {
struct V { float x = 0, y = 0, z = 0; };
enum Group { SHELL, PAPER, DISC, LAMP, PANEL, SOLID, THING };
struct Piece {
    Group group;
    uint64_t key;
    V size;
    V at;
    float pitch, yaw;

    float roll = 0;
    bool origin = false;
    bool must = true;
    bool loose = false;
    int tint = -1;
    uint32_t state = 0;
};
constexpr uint64_t kBlock = 0x77CAC227B9F81819ull;

constexpr uint64_t kSheet = 0xBE792E7661074772ull;
constexpr uint64_t kSheetFull = 0xE029B9C8285583DEull;
constexpr uint64_t kDisc = 0xD1A1B61D2D6A525Eull;
constexpr uint64_t kSoftbox = 0xA717D14357068406ull;
constexpr uint64_t kUmbrella = 0xB53647402D887B9Eull;
constexpr uint64_t kPanel = 0x9FB2EDE5DFF11094ull;
constexpr V kPanelSize{1.47f, 0.72f, 0.06f};

constexpr uint64_t kRug = 0xA1E932C0FE175A2Cull;
constexpr uint64_t kBlind = 0x469E37744F182147ull;
constexpr uint64_t kGate = 0x1231ECF3E8E441BCull;
constexpr V kRugSize{3.78f, 6.70f, 0.02f}, kBlindSize{5.36f, 0.07f, 2.60f}, kGateSize{10.02f, 0.21f, 9.97f};
constexpr V kBlockSize{4.18f, 1.80f, 4.19f}, kSheetSize{1.22f, 2.44f, 0.02f}, kDiscSize{6.61f, 6.61f, 0.03f};
constexpr float kDiscTop = 0.0255f;
constexpr float kDiscSurface = 0.0455f;
constexpr float kShellHalf = 1.5f * 4.18f, kCeiling = 4.10f, kPaperHalf = 4.88f;

inline V turn(V p, float pitch, float yaw, float roll = 0) {
    if (roll) {
        const float t = roll * 0.01745329252f, c = std::cos(t), s = std::sin(t);
        p = {p.x * c + p.z * s, p.y, p.z * c - p.x * s};
    }
    const float d = 0.01745329252f, cp = std::cos(pitch * d), sp = std::sin(pitch * d), cy = std::cos(yaw * d), sy = std::sin(yaw * d);
    const V a{p.x, p.y * cp - p.z * sp, p.y * sp + p.z * cp};
    return {a.x * cy - a.y * sy, a.x * sy + a.y * cy, a.z};
}

inline void manySheets(std::vector<Piece>& r) {

    for (int i = -1; i <= 1; ++i)
        for (int j = -1; j <= 1; ++j) r.push_back({SHELL, kBlock, kBlockSize, {i * 4.18f, j * 4.18f, -0.90f}, 90, 0});
    for (int i = -1; i <= 1; ++i) {
        const float s = i * 4.18f, o = kShellHalf + 0.90f, z = 4.19f / 2 - 0.02f;
        r.push_back({SHELL, kBlock, kBlockSize, {s, o, z}, 0, 0});
        r.push_back({SHELL, kBlock, kBlockSize, {s, -o, z}, 0, 180});
        r.push_back({SHELL, kBlock, kBlockSize, {o, s, z}, 0, -90});
        r.push_back({SHELL, kBlock, kBlockSize, {-o, s, z}, 0, 90});
    }
    for (int i = -1; i <= 1; ++i)
        for (int j = -1; j <= 1; ++j) r.push_back({SHELL, kBlock, kBlockSize, {i * 4.18f, j * 4.18f, kCeiling + 0.90f}, 90, 0});

    for (int i = 0; i < 8; ++i)
        for (int j = 0; j < 4; ++j) {
            const float x = -kPaperHalf + 1.22f * (i + 0.5f), y = -kPaperHalf + 2.44f * (j + 0.5f);
            r.push_back({PAPER, kSheet, kSheetSize, {x, y, 0.012f}, 0, 0});
            r.push_back({PAPER, kSheet, kSheetSize, {x, y, kCeiling - 0.012f}, 180, 0});
        }
    for (int i = 0; i < 8; ++i)
        for (int k = 0; k < 2; ++k) {
            const float s = -kPaperHalf + 1.22f * (i + 0.5f), z = 2.44f * (k + 0.5f);
            r.push_back({PAPER, kSheet, kSheetSize, {s, kPaperHalf, z}, 90, 0});
            r.push_back({PAPER, kSheet, kSheetSize, {s, -kPaperHalf, z}, 90, 180});
            r.push_back({PAPER, kSheet, kSheetSize, {kPaperHalf, s, z}, 90, -90});
            r.push_back({PAPER, kSheet, kSheetSize, {-kPaperHalf, s, z}, 90, 90});
        }
}

constexpr float kFloorFace = 0.022f, kCeilingFace = kCeiling - 0.022f, kWallFace = kPaperHalf - 0.010f;
inline void fewLarge(std::vector<Piece>& r, uint64_t key, V size, int across, int along) {

    for (const float x : {-2.09f, 2.09f})
        for (const float y : {-2.095f, 2.095f}) r.push_back({SHELL, kBlock, kBlockSize, {x, y, -0.90f}, 90, 0});

    const float t = kGateSize.y / 2, o = kWallFace + 0.09f + t, m = kCeiling / 2;
    r.push_back({SHELL, kGate, kGateSize, {0, 0, -0.06f - t}, 90, 0});
    r.push_back({SHELL, kGate, kGateSize, {0, 0, kCeiling + 0.06f + t}, 90, 0});
    r.push_back({SHELL, kGate, kGateSize, {0, o, m}, 0, 0});
    r.push_back({SHELL, kGate, kGateSize, {0, -o, m}, 0, 180});
    r.push_back({SHELL, kGate, kGateSize, {o, 0, m}, 0, -90});
    r.push_back({SHELL, kGate, kGateSize, {-o, 0, m}, 0, 90});

    const bool lies = size.z < size.y;
    const float w = size.x, h = lies ? size.y : size.z, thick = (lies ? size.z : size.y) / 2;
    const float flat = lies ? 0.f : 90.f, up = lies ? 90.f : 0.f;
    for (int i = 0; i < across; ++i)
        for (int j = 0; j < along; ++j) {
            const float x = w * (i - (across - 1) / 2.f), y = h * (j - (along - 1) / 2.f);
            r.push_back({PAPER, key, size, {x, y, kFloorFace - thick}, flat, 0});
            r.push_back({PAPER, key, size, {x, y, kCeilingFace + thick}, flat + 180, 0});
        }
    const int rows = h > kCeiling + 0.1f ? 1 : 2;
    for (int i = 0; i < across; ++i)
        for (int k = 0; k < rows; ++k) {
            const float s = w * (i - (across - 1) / 2.f), z = h * (k + 0.5f) - 0.05f, d = kWallFace + thick;
            r.push_back({PAPER, key, size, {s, d, z}, up, 0});
            r.push_back({PAPER, key, size, {s, -d, z}, up, 180});
            r.push_back({PAPER, key, size, {d, s, z}, up, -90});
            r.push_back({PAPER, key, size, {-d, s, z}, up, 90});
        }
}

inline std::vector<Piece> room(int plan) {
    std::vector<Piece> r;
    if (plan == 1) manySheets(r);
    else if (plan == 3) fewLarge(r, kBlind, kBlindSize, 2, 4);
    else fewLarge(r, kRug, kRugSize, 3, 2);
    r.push_back({DISC, kDisc, kDiscSize, {0, 0, 0.040f}, 0, 0});

    r.push_back({SOLID, kBlock, kBlockSize, {0, 0, kDiscSurface - 0.90f}, 90, 0});

    r.push_back({LAMP, kSoftbox, {0.95f, 1.09f, 2.68f}, {4.1f, 4.1f, 0.03f + 1.34f}, 0, -45});
    r.push_back({LAMP, kSoftbox, {0.95f, 1.09f, 2.68f}, {-4.1f, 4.1f, 0.03f + 1.34f}, 0, 45});
    r.push_back({LAMP, kUmbrella, {1.76f, 1.45f, 2.73f}, {3.9f, -3.9f, 0.03f + 1.365f}, 0, -135});
    r.push_back({LAMP, kUmbrella, {1.76f, 1.45f, 2.73f}, {-3.9f, -3.9f, 0.03f + 1.365f}, 0, 135});

    const float step = 2 * kPaperHalf / 3;
    for (int i = -1; i <= 1; ++i)
        for (int j = -1; j <= 1; ++j)
            if (i || j) r.push_back({PANEL, kPanel, kPanelSize, {step * i, step * j, kCeiling - 0.030f - kPanelSize.z / 2}, 0, 0});
    return r;
}

inline std::vector<V> lights() { return {{2.8f, 2.8f, 3.0f}, {-2.8f, 2.8f, 3.0f}, {2.8f, -2.8f, 3.0f}, {-2.8f, -2.8f, 3.0f}}; }
}
