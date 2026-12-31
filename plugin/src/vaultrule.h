// Wardrobe Studio: the two watch boxes in the vault of our own store: where a player stands to look at one, and when the prompt is up. All rights reserved.
#pragma once
#include <cmath>
#include <cstdint>

#include "goodsrule.h"

namespace vaultbuy {

constexpr float kAt[3] = {-400.4505f, 2171.5397f, 2.30f}, kTurn = 5.f * 3.14159265f / 180.f;

struct Goods {
    uint32_t storeMale, storeFemale, node, label, typeMale, typeFemale;
};
struct Spot {
    const char* name;
    float box[3];
    float x0, x1, y0, y1;
    float page[2], yaw;

    uint32_t male, female;
    Goods goods;
};
constexpr uint32_t kWatchStand = 0x20A74F16u, kStoreName = 0x46DE01ABu, kViewWatch = 0x080BD2D3u;
constexpr Spot kSpots[] = {
    {"Gator", {11.632f, 15.950f, 1.115f}, 11.2f, 13.4f, 15.6f, 17.4f, {12.75f, 16.60f}, 270.f, 0xA3561DE0u, 0x39DE4A8Eu, {0xC6EA46E9u, 0xAD2964EAu, kWatchStand, kStoreName, 0xE2A55683u, 0xECB5FABBu}},
    {"Apex", {16.108f, 15.950f, 1.115f}, 14.34f, 16.54f, 15.6f, 17.4f, {15.00f, 16.60f}, 90.f, 0x61F8E8C5u, 0xE4946E06u, {0xABA8D2C9u, 0x99FE89A7u, kWatchStand, kStoreName, 0x87A74D68u, 0x33DF71DEu}},
};
constexpr int kCount = int(sizeof kSpots / sizeof *kSpots);

inline void toWorld(const float in[3], float out[3]) {
    const float c = std::cos(kTurn), s = std::sin(kTurn);
    out[0] = kAt[0] + in[0] * c - in[1] * s;
    out[1] = kAt[1] + in[0] * s + in[1] * c;
    out[2] = kAt[2] + in[2];
}
inline void toStore(const float in[3], float out[3]) {
    const float c = std::cos(kTurn), s = std::sin(kTurn), x = in[0] - kAt[0], y = in[1] - kAt[1];
    out[0] = x * c + y * s;
    out[1] = -x * s + y * c;
    out[2] = in[2] - kAt[2];
}
inline float pageHeading(const Spot& s) {
    constexpr float kPi = 3.14159265f;
    float h = s.yaw * kPi / 180.f + kTurn;
    while (h >= 2 * kPi) h -= 2 * kPi;
    return h;
}

class Bought {
public:
    void open(int count) { last_ = count; }
    bool look(int count) {
        const bool more = last_ >= 0 && count > last_;
        last_ = count;
        return more;
    }

private:
    int last_ = -1;
};
constexpr float kKeep = 0.25f;

inline int spotAt(const float ped[3], int now) {
    float p[3];
    toStore(ped, p);
    if (!(p[2] > 0.2f && p[2] < 2.2f)) return -1;
    for (int i = 0; i < kCount; ++i) {
        const Spot& s = kSpots[i];
        const float k = i == now ? kKeep : 0.f;
        if (p[0] > s.x0 - k && p[0] < s.x1 + k && p[1] > s.y0 && p[1] < s.y1 + k) return i;
    }
    return -1;
}

constexpr float kReach = 1.45f, kNearer = 0.15f;

constexpr uint32_t kChangingRoom = 0x1435DF9Fu;
constexpr float kCabins[][3] = {{17.95f, 18.90f, 1.30f}, {20.20f, 18.90f, 1.30f}, {17.95f, 21.20f, 1.30f}, {20.20f, 21.20f, 1.30f}};
constexpr int kCabinCount = int(sizeof kCabins / sizeof *kCabins), kFirstRoom = kCount + kRackCount, kChanging = 7;
constexpr bool sayIs(const char* a, const char* b) { return *a == *b && (!*a || sayIs(a + 1, b + 1)); }
static_assert(sayIs(kRooms[kChanging].say, "changing rooms"));
inline bool isRoom(int spot) { return spot >= kFirstRoom; }
inline const float* placeOf(int spot) { return spot < kCount ? kSpots[spot].box : isRoom(spot) ? kCabins[spot - kFirstRoom] : kRacks[spot - kCount].at; }
struct Wants { bool boxes = true, racks = false, female = false; };
inline const char* nameOf(int spot) { return spot < 0 ? "?" : spot < kCount ? kSpots[spot].name : isRoom(spot) ? "changing room" : kRacks[spot - kCount].name; }
inline uint32_t rackOf(int spot, bool female) { return spot < kCount ? kWatchStand : isRoom(spot) ? 0 : female ? kRacks[spot - kCount].female : kRacks[spot - kCount].male; }
inline Goods goodsOf(int spot, bool female) {
    if (spot < kCount) return kSpots[spot].goods;
    return {kOurStore[0], kOurStore[1], rackOf(spot, female), kStoreName, kOurStore[2], kOurStore[3]};
}
inline uint32_t promptOf(int spot, bool female) { return spot < kCount ? kViewWatch : isRoom(spot) ? kChangingRoom : rackOf(spot, female); }
inline int nearestRack(const float ped[3], int now, bool female) {
    float p[3];
    toStore(ped, p);
    if (!(p[2] > 0.2f && p[2] < 2.2f)) return -1;
    int best = -1;
    float least = 1e9f;
    for (int i = 0; i < kRackCount + kCabinCount; ++i) {
        const bool cabin = i >= kRackCount;
        const float* at = placeOf(i + kCount);
        const Room& m = kRooms[cabin ? kChanging : kRacks[i].room];
        if (!(cabin || (female ? kRacks[i].female : kRacks[i].male)) || p[0] < m.x0 || p[0] > m.x1 || p[1] < m.y0 || p[1] > m.y1) continue;
        const bool up = i + kCount == now;
        const float d = std::hypot(p[0] - at[0], p[1] - at[1]);
        if (d > kReach + (up ? kKeep : 0.f) || d - (up ? kNearer : 0.f) >= least) continue;
        best = i + kCount, least = d - (up ? kNearer : 0.f);
    }
    return best;
}
inline int spotOf(const float ped[3], int now, const Wants& w) {
    const int box = w.boxes ? spotAt(ped, now) : -1;
    return box >= 0 || !w.racks ? box : nearestRack(ped, now, w.female);
}

constexpr int kAll = kFirstRoom + kCabinCount, kMost = 12, kVault = 9;
static_assert(sayIs(kRooms[kVault].say, "vault"));
constexpr float kShowKeep = 0.5f;

inline int spotsOf(const float ped[3], const int* ids, const Wants& w, float reach, int out[kMost]) {
    float p[3], rank[kMost];
    toStore(ped, p);
    if (!(p[2] > 0.2f && p[2] < 2.2f)) return 0;
    int n = 0;
    for (int i = 0; i < kAll; ++i) {
        if (i < kCount ? !w.boxes : !w.racks) continue;
        const Room& m = kRooms[i < kCount ? kVault : isRoom(i) ? kChanging : kRacks[i - kCount].room];
        if ((!isRoom(i) && !rackOf(i, w.female)) || p[0] < m.x0 || p[0] > m.x1 || p[1] < m.y0 || p[1] > m.y1) continue;
        const float* at = placeOf(i);
        const float d = std::hypot(p[0] - at[0], p[1] - at[1]) - (ids[i] ? kShowKeep : 0.f);
        if (d > reach || (n == kMost && d >= rank[n - 1])) continue;
        int k = n < kMost ? n++ : n - 1;
        for (; k > 0 && rank[k - 1] > d; --k) rank[k] = rank[k - 1], out[k] = out[k - 1];
        rank[k] = d, out[k] = i;
    }
    return n;
}
inline void pageAt(int spot, float out[2], float* heading) {
    if (spot < kCount) {
        out[0] = kSpots[spot].page[0], out[1] = kSpots[spot].page[1], *heading = pageHeading(kSpots[spot]);
        return;
    }
    const Room& m = kRooms[isRoom(spot) ? kChanging : kRacks[spot - kCount].room];
    Spot s{};
    s.yaw = m.yaw;
    out[0] = m.page[0], out[1] = m.page[1], *heading = pageHeading(s);
}

inline uint64_t nextLook(const float ped[3]) {
    float p[3];
    toStore(ped, p);
    const float dx = p[0] - 13.87f, dy = p[1] - 16.5f;
    return dx * dx + dy * dy > 30.f * 30.f ? 500 : 100;
}

struct Game {
    int (*add)(int spot);
    bool (*there)(int id);
    bool (*pressed)(int id);
    void (*remove)(int id);
    bool (*open)(int spot);
};
enum class Said { Nothing, Up, NoPrompt, Down, Lost, Opened, Refused };

class Prompt {
public:
    static constexpr uint64_t kAgain = 1500;
    int id() const { return id_; }
    int spot() const { return spot_; }

    Said tick(int at, uint64_t now, const Game& g) {
        if (id_ && !g.there(id_)) {
            id_ = 0, spot_ = -1, again_ = now + kAgain;
            return Said::Lost;
        }
        if (id_ && at != spot_) {
            drop(g);
            return Said::Down;
        }
        if (id_) {
            const bool down = g.pressed(id_), hit = down && !was_;
            was_ = down;
            if (!hit) return Said::Nothing;
            last_ = spot_;
            drop(g);
            again_ = now + kAgain;
            return g.open(last_) ? Said::Opened : Said::Refused;
        }
        if (at < 0 || now < again_) return Said::Nothing;
        id_ = g.add(at);
        if (!id_) {
            again_ = now + kAgain;
            return Said::NoPrompt;
        }
        spot_ = at, last_ = at, was_ = true;
        return Said::Up;
    }
    int last() const { return last_; }
    void wait(uint64_t until) { if (until > again_) again_ = until; }
private:
    void drop(const Game& g) {
        g.remove(id_);
        id_ = 0, spot_ = -1;
    }
    int id_ = 0, spot_ = -1, last_ = -1;
    bool was_ = false;
    uint64_t again_ = 0;
};

class Prompts {
public:
    const int* ids() const { return id_; }
    bool any() const { for (const int i : id_) if (i) return true; return false; }
    int last() const { return last_; }
    void wait(uint64_t until) { if (until > again_) again_ = until; }

    Said tick(const int* at, int n, uint64_t now, const Game& g) {
        bool want[kAll] = {}, lost = false, less = false;
        int press = -1;
        for (int k = 0; k < n; ++k) want[at[k]] = true;
        for (int i = 0; i < kAll; ++i) {
            if (!id_[i]) continue;
            if (!g.there(id_[i])) { id_[i] = 0, lost = true; continue; }
            if (!want[i]) { g.remove(id_[i]), id_[i] = 0, less = true; continue; }
            const bool down = g.pressed(id_[i]);
            if (down && !was_[i] && press < 0) press = i;
            was_[i] = down;
        }
        if (press >= 0) {
            last_ = press;
            for (int& i : id_) if (i) g.remove(i), i = 0;
            again_ = now + Prompt::kAgain;
            return g.open(press) ? Said::Opened : Said::Refused;
        }
        if (lost) { again_ = now + Prompt::kAgain; return Said::Lost; }
        if (now >= again_)
            for (int k = 0; k < n; ++k) {
                if (id_[at[k]]) continue;
                last_ = at[k], id_[at[k]] = g.add(at[k]), was_[at[k]] = true;
                if (id_[at[k]]) return Said::Up;
                again_ = now + Prompt::kAgain;
                return Said::NoPrompt;
            }
        return less ? Said::Down : Said::Nothing;
    }
private:
    int id_[kAll] = {}, last_ = -1;
    bool was_[kAll] = {};
    uint64_t again_ = 0;
};
}
