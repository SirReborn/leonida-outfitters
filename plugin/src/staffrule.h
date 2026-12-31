// Wardrobe Studio: the cashier and the manager of our own store: who, where, when they are there, and what is reported. All rights reserved.
#pragma once
#include <cmath>
#include <cstdint>

namespace staff {

constexpr float kAt[3] = {-400.4505f, 2171.5397f, 2.30f}, kTurn = 5.f * 3.14159265f / 180.f;
constexpr float kMiddle[2] = {13.9f, 11.f};
constexpr uint64_t kInterior = 0xCB82E4D03BE4CAF7ull;

struct Zone { const char* say; bool off; float x0, x1, y0, y1; };
constexpr float kLow = -0.10f, kHigh = 2.80f;
constexpr Zone kZones[] = {
    {"store", false, 1.45f, 27.45f, 0.35f, 17.55f},
    {"back rooms", false, 6.05f, 26.40f, 17.55f, 22.95f},
    {"stock room", true, 6.05f, 11.05f, 17.90f, 22.95f},
    {"staff way", true, 9.75f, 11.05f, 15.45f, 17.90f},
    {"staff toilet", true, 11.05f, 16.54f, 21.45f, 22.95f},
    {"behind the till", true, 24.45f, 26.45f, 9.00f, 12.25f},
};
constexpr int kZoneCount = int(sizeof kZones / sizeof *kZones);
constexpr uint32_t kArea = 0x19F44469u;

constexpr uint32_t kBase = 0x44E21C90u;
struct Piece { uint32_t item, style; };
struct Outfit { const char* say; Piece wear[8]; uint32_t off[4]; };
constexpr Outfit kSuitWoman{"gray-green suit", {{0xE62D5228u, 0xDD6CF7CCu}, {0xED3BC54Bu, kBase}, {0xDAAE682Du, 0xA5366F0Eu}, {0x10A34FAAu, 0x788C69C1u}, {0x582CC99Au, kBase}}, {}};
constexpr Outfit kSuitMan{"gray-green suit", {{0x5F48C201u, 0xDD6CF7CCu}, {0x899D563Fu, kBase}, {0xA653F3FDu, 0xA5366F0Eu}, {0x1D504966u, 0x668EB5C3u}, {0x0237B7B3u, kBase}}, {}};
constexpr Outfit kGreenMan{"dark green dinner jacket", {{0x5F48C201u, 0xDD6CF7CCu}, {0x0E4CE3C3u, kBase}, {0x39DD7BD8u, kBase}, {0x8F343437u, kBase}, {0x0237B7B3u, kBase}, {0x3A17DC4Cu, kBase}},
                           {0xAD67515Eu, 0xC17DC169u, 0xA653F3FDu}};
constexpr Outfit kGreenWoman{"dark green dinner jacket", {{0xE62D5228u, 0xDD6CF7CCu}, {0xC5119723u, kBase}, {0x29163744u, kBase}, {0x58C8E5C4u, kBase}, {0x582CC99Au, kBase}, {0x2775B7D5u, kBase}}, {0xDAAE682Du}};
constexpr uint64_t kWoman = 0xB775D107FA76801Full, kMan = 0xBE57B6A7B8E40B8Cull;

struct Post { const char* say; float x, y, yaw; int role; uint64_t model; const Outfit* wear; };
constexpr int kKeeper = 4, kStaff = 11;
constexpr Post kPosts[] = {
    {"cashier", 24.95f, 10.70f, 90.f, kKeeper, kWoman, &kSuitWoman},
    {"manager", 11.30f, 12.40f, 192.f, kStaff, kMan, &kGreenMan},
};
constexpr int kPeople = int(sizeof kPosts / sizeof *kPosts);

inline void toWorld(const float in[3], float out[3]) {
    const float c = std::cos(kTurn), s = std::sin(kTurn);
    out[0] = kAt[0] + in[0] * c - in[1] * s, out[1] = kAt[1] + in[0] * s + in[1] * c, out[2] = kAt[2] + in[2];
}
inline void toStore(const float in[3], float out[3]) {
    const float c = std::cos(kTurn), s = std::sin(kTurn), x = in[0] - kAt[0], y = in[1] - kAt[1];
    out[0] = x * c + y * s, out[1] = -x * s + y * c, out[2] = in[2] - kAt[2];
}
inline float heading(const Post& p) {
    constexpr float kPi = 3.14159265f;
    float h = p.yaw * kPi / 180.f + kTurn;
    while (h > kPi) h -= 2 * kPi;
    return h;
}
inline float distance(const float world[3]) {
    float p[3];
    toStore(world, p);
    return std::hypot(p[0] - kMiddle[0], p[1] - kMiddle[1]);
}

inline int zoneAt(const float world[3]) {
    float p[3];
    toStore(world, p);
    int at = -1;
    if (!(p[2] > kLow && p[2] < kHigh)) return at;
    for (int i = 0; i < kZoneCount; ++i)
        if (const Zone& z = kZones[i]; p[0] >= z.x0 && p[0] <= z.x1 && p[1] >= z.y0 && p[1] <= z.y1 && (at < 0 || z.off)) at = i;
    return at;
}

constexpr float kNear = 45.f, kFar = 65.f;

struct Signs {
    bool change = false;
    bool scene = false;
    bool story = false;
    bool game = false;
    bool gameplayCam = true;
    bool seen = false;
    bool any() const { return change || scene || story; }
};
enum class Clear { No, Change, Scene, Mission };

class Clearing {
public:
    static constexpr uint64_t kLasts = 1000;
    Clear look(const Signs& s, uint64_t now) {
        const Clear c = s.change ? Clear::Change : s.scene && !s.gameplayCam ? Clear::Scene : s.story && !s.seen ? Clear::Mission : Clear::No;
        if (c != now_) now_ = c, since_ = now;
        return c != Clear::No && now - since_ >= kLasts ? c : Clear::No;
    }

private:
    Clear now_ = Clear::No;
    uint64_t since_ = 0;
};
struct Around {
    uint64_t now = 0;
    float dist = 1e9f;
    bool store = false;
    bool loading = false;
    bool busy = false;
    bool wait = false;
    int day = 0;
};
struct Body { bool there = false, dead = false, fleeing = false, inside = true; };
enum class Do { Nothing, Make, Remove };
enum class Why { None, Far, Busy, Loading, Gone, Died, Left, Fell };

class Shift {
public:
    Do look(const Around& a, const Body& b) {
        why = Why::None;
        if (a.loading) {
            const bool had = have_;
            *this = Shift{};
            why = Why::Loading;
            return had ? Do::Remove : Do::Nothing;
        }
        if (a.dist < kNear) visit_ = true;
        if (a.dist > kFar || (!visit_ && have_)) {
            const bool had = have_;
            if (had && b.there && b.fleeing) off(a.day);
            visit_ = tried_ = have_ = over_ = false;
            pause_ = quiet_ = 0;
            why = Why::Far;
            return had ? Do::Remove : Do::Nothing;
        }
        if (!visit_) return Do::Nothing;
        if (have_) {
            if (!b.there) return have_ = false, why = Why::Gone, Do::Nothing;
            if (!over_ && b.dead) over_ = true, off(a.day), why = Why::Died;
            else if (!over_ && !b.inside) over_ = true, off(a.day), why = b.fleeing ? Why::Left : Why::Fell;
            if (a.busy) {
                have_ = false;
                if (!over_) tried_ = false, pause_ = pause_ ? (pause_ * 2 < kLongest ? pause_ * 2 : kLongest) : kFirst, quiet_ = 0;
                why = Why::Busy;
                return Do::Remove;
            }
            return Do::Nothing;
        }
        if (a.busy || a.wait) return quiet_ = 0, Do::Nothing;
        if (!quiet_) quiet_ = a.now;
        if (tried_ || !a.store || offDay_ == a.day || a.now - quiet_ < pause_) return Do::Nothing;
        tried_ = true;
        return Do::Make;
    }
    void made(bool ok) { have_ = ok, over_ = false; }
    bool have() const { return have_; }
    bool works() const { return have_ && !over_; }
    bool visit() const { return visit_; }
    Why why = Why::None;

private:
    static constexpr uint64_t kFirst = 5000, kLongest = 60000;
    void off(int day) { offDay_ = day; }
    bool visit_ = false, tried_ = false, have_ = false, over_ = false;
    uint64_t pause_ = 0, quiet_ = 0;
    int offDay_ = -1;
};

struct At {
    uint64_t now = 0;
    bool able = false;
    bool busy = false;
    bool working = false;
    float off = 0.f;
    bool seen = false;
};
enum class Go { Nothing, Walk, Put, Back };
class Return {
public:
    static constexpr float kThere = 0.8f;
    static constexpr uint64_t kCalm = 6000, kWalk = 20000, kPause = 5000, kAgain = 60000;
    static constexpr int kWalks = 3;
    void clear() { *this = Return{}; }
    int walks() const { return walks_; }
    Go look(const At& a) {
        if (!a.able) return clear(), Go::Nothing;
        if (a.busy) return calm_ = 0, under_ = false, Go::Nothing;
        if (a.working && a.off <= kThere) {
            const bool was = walks_ > 0 || put_;
            clear();
            return was ? Go::Back : Go::Nothing;
        }
        if (!calm_) calm_ = a.now ? a.now : 1;
        if (under_ && a.now - began_ < kWalk) return Go::Nothing;
        if (under_) under_ = false, calm_ = a.now - kCalm + kPause;
        if (a.now - calm_ < kCalm) return Go::Nothing;
        if (walks_ < kWalks) return ++walks_, under_ = true, began_ = a.now, Go::Walk;
        if (a.seen || (put_ && a.now - began_ < kAgain)) return Go::Nothing;
        return put_ = true, began_ = a.now, Go::Put;
    }

private:
    uint64_t calm_ = 0, began_ = 0;
    int walks_ = 0;
    bool under_ = false, put_ = false;
};

enum Crime { kTrespass, kThreat, kHit, kAssault, kMurder, kCrimes };
struct Rule { const char* say; uint32_t name; uint32_t hold, wait; bool stops; };
constexpr Rule kRules[kCrimes] = {
    {"in an off-limits room", 0xAEDE8E35u, 2000, 8000, true},
    {"a gun is aimed at staff, or fired", 0x941C985Au, 600, 4000, false},
    {"staff was hit", 0x5098CC5Au, 0, 2500, false},
    {"staff was hurt with a weapon", 0x0BADC882u, 0, 2500, false},
    {"staff was killed", 0xE28ECE7Eu, 0, 2500, false},
};
constexpr uint64_t kOnce = 60000;

struct Seen {
    uint64_t now = 0;
    int zone = -1;
    bool armed = false, shot = false;
    bool aimed[kPeople] = {}, hurt[kPeople] = {}, dead[kPeople] = {}, able[kPeople] = {};
};
enum class Say { Nothing, Warn, Report, WouldReport, Stopped, NoOne };
struct Word { Say say = Say::Nothing; Crime crime = kTrespass; int by = -1; float at[3] = {}; };

class Watch {
public:
    void clear() { *this = Watch{}; }

    Word look(const Seen& s, bool reports, const float pos[3]) {
        const bool in = s.zone >= 0;
        int found = -1, victim = -1;
        const bool off = in && kZones[s.zone].off;
        if (!off) offSince_ = 0;
        else if (!offSince_) offSince_ = s.now;
        if (off && s.now - offSince_ >= kRules[kTrespass].hold) found = kTrespass;
        bool aim = false;
        for (int i = 0; i < kPeople; ++i) {
            if (in && s.aimed[i]) aim = true, victim = i;
            const bool fresh = s.hurt[i] && !hurt_[i], died = s.dead[i] && !dead_[i];
            hurt_[i] = s.hurt[i], dead_[i] = s.dead[i];
            if (!in) continue;
            if (const int c = s.armed ? kAssault : kHit; fresh && c > found) found = c, victim = i;
            if (died && s.hurt[i]) found = kMurder, victim = i;
        }
        if (!aim) aimSince_ = 0;
        else if (!aimSince_) aimSince_ = s.now;
        if (found < kThreat && in && ((aim && s.now - aimSince_ >= kRules[kThreat].hold) || s.shot)) found = kThreat;
        Word w;
        if (found >= 0 && found > now_ && !(last_ >= found && told_ && s.now - told_ < kOnce)) {
            const bool worse = now_ >= 0;
            const uint64_t due = s.now + kRules[found].wait;
            due_ = worse && due_ < due ? due_ : due;
            now_ = found, victim_ = victim;
            for (int k = 0; k < 3; ++k) at_[k] = pos[k];
            return fill(w, Say::Warn, reporter(s));
        }
        if (now_ < 0) return w;
        if (kRules[now_].stops && !off) {
            fill(w, Say::Stopped, -1);
            now_ = -1;
            return w;
        }
        if (s.now < due_) return w;
        const int by = reporter(s);
        fill(w, by < 0 ? Say::NoOne : reports ? Say::Report : Say::WouldReport, by);
        last_ = now_, told_ = s.now, now_ = -1;
        return w;
    }

private:
    int reporter(const Seen& s) const {
        if (victim_ >= 0 && s.able[victim_]) return victim_;
        for (int i = 0; i < kPeople; ++i)
            if (s.able[i]) return i;
        return -1;
    }
    Word& fill(Word& w, Say say, int by) const {
        w.say = say, w.crime = Crime(now_), w.by = by;
        for (int k = 0; k < 3; ++k) w.at[k] = at_[k];
        return w;
    }
    int now_ = -1, last_ = -1, victim_ = -1;
    uint64_t due_ = 0, told_ = 0, offSince_ = 0, aimSince_ = 0;
    bool hurt_[kPeople] = {}, dead_[kPeople] = {};
    float at_[3] = {};
};

enum class Law { Same, Game, Ours, Outside, Down };
class LawBook {
public:
    void reported(uint64_t now) { ours_ = now; }
    void clear() { *this = LawBook{}; }

    Law look(uint64_t now, int level, int score, bool incident, bool in) {
        const bool first = !known_, up = level > level_ || score > score_ || (incident && !incident_), down = level < level_ || (incident_ && !incident);
        if (in) in_ = now;
        known_ = true, level_ = level, score_ = score, incident_ = incident;
        if (first || (!up && !down)) return Law::Same;
        if (!up) return Law::Down;
        if (ours_ && now - ours_ < 15000) return Law::Ours;
        return in_ && now - in_ < 20000 ? Law::Game : Law::Outside;
    }

private:
    bool known_ = false, incident_ = false;
    int level_ = 0, score_ = 0;
    uint64_t ours_ = 0, in_ = 0;
};

struct alignas(16) Report {
    uint8_t pad[8] = {};
    uint8_t r[0xA8] = {};
};
static_assert(sizeof(Report) == 0xB0);
}
