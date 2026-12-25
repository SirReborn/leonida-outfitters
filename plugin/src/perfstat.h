// Wardrobe Studio: the performance monitor's sums, verdicts and report. All rights reserved.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

#include "perf.h"

namespace perfstat {
using perf::kPlaces;

enum State : uint8_t { kPlaying, kMaking, kStands, kAdding, kBox, kMoving, kOpening, kPageUp, kClosing, kSalon, kTattoo, kStates };
inline constexpr const char* kStateName[kStates] = {
    "playing, no room made", "playing, the room is being made", "playing, the room stands", "adding pieces", "choice box", "on the way to or from the room",
    "wardrobe page opening", "wardrobe page up", "wardrobe page closing", "salon page", "tattoo page"};
inline bool active(State s) { return s != kPlaying && s != kStands; }

constexpr double kGapMs = 5000;
constexpr double kSlowMs = 50;
constexpr int kFine = 1000, kCoarse = 490;

struct Times {
    uint32_t bin[kFine + kCoarse] = {};
    uint64_t n = 0;
    double sum = 0, worst = 0, ours = 0, page = 0, other = 0;
    static int at(double ms) { return ms < 100 ? int(std::max(ms, 0.0) * 10) : std::min(kFine + int((ms - 100) / 10), kFine + kCoarse - 1); }
    static double value(int i) { return i < kFine ? (i + 0.5) / 10 : 100 + (i - kFine + 0.5) * 10; }
    void add(double ms) { ++bin[at(ms)], ++n, sum += ms, worst = std::max(worst, ms); }
    double mean() const { return n ? sum / double(n) : 0; }
    double part(double p) const {
        if (!n) return 0;
        const uint64_t want = uint64_t(std::ceil(p * double(n)));
        uint64_t seen = 0;
        for (int i = 0; i < kFine + kCoarse; ++i)
            if ((seen += bin[i]) >= std::max<uint64_t>(want, 1)) return value(i);
        return worst;
    }
    double slowest(double p) const {
        uint64_t want = std::max<uint64_t>(uint64_t(double(n) * p), 1), got = 0;
        double s = 0;
        for (int i = kFine + kCoarse - 1; i >= 0 && got < want; --i) {
            const uint64_t k = std::min<uint64_t>(bin[i], want - got);
            s += double(k) * value(i), got += k;
        }
        return got ? s / double(got) : 0;
    }
};

struct Frame {
    double at = 0, ms = 0;
    double own[kPlaces] = {};
    double other = 0;
    State state = kPlaying, before = kPlaying;
    uint32_t freeMb = 0;
};
enum Verdict : uint8_t { kOurs, kPartly, kPageWork, kMaybe, kNotOurs, kGap, kVerdicts };
inline constexpr const char* kVerdictName[kVerdicts] = {"OURS", "PARTLY OURS", "THE GAME'S PAGE (opened by us)", "NOT OUR CODE, but we had something going on", "NOT OURS", "NO FRAMES (loading, pause or a freeze outside our code)"};

struct Top { uint16_t place = 0; float ms = 0; };
struct Slow {
    float at = 0, ms = 0, ours = 0, page = 0, other = 0, usual = 0;
    Top top[4];
    State state = kPlaying, before = kPlaying;
    Verdict verdict = kNotOurs;
    uint32_t freeMb = 0;
};
struct PlaceSum { double frames = 0, worstFrame = 0, own = 0; };

constexpr int kLatest = 120, kWorst = 40, kRecent = 127;

struct Stats {
    Times all, byState[kStates];
    PlaceSum place[kPlaces];
    double seconds = 0, gapMs = 0, usual = 0;
    uint64_t gaps = 0, slow[kVerdicts] = {};
    float recent[kRecent] = {};
    uint32_t recentAt = 0, sinceUsual = 0, freeLow = 0, freeNow = 0;
    Slow latest[kLatest], worst[kWorst], ourWorst;
    uint64_t slowN = 0;
    int worstN = 0;

    static Verdict judge(double ms, double usual, double ours, double page, State now, State before) {

        const double extra = std::max(ms - usual, 1.0);
        if (ours >= extra * 0.5) return kOurs;
        if (page >= extra * 0.5 || (page + ours >= extra * 0.5 && page > ours)) return kPageWork;
        if (ours >= extra * 0.15 && ours >= 5) return kPartly;
        if (page + ours >= extra * 0.15 && page + ours >= 5) return kPageWork;
        if (active(now) || active(before)) return kMaybe;
        return ms > kGapMs ? kGap : kNotOurs;
    }
    void add(const Frame& f) {
        double ours = 0, page = 0;
        for (int i = 0; i < kPlaces; ++i) {
            const double v = f.own[i];
            if (v <= 0) continue;
            (perf::kAbout[i].kind == perf::kPage ? page : ours) += v;
            PlaceSum& p = place[i];
            p.own += v, p.frames += 1, p.worstFrame = std::max(p.worstFrame, v);
        }
        if (f.ms <= 0) return;
        seconds += f.ms / 1000;
        if (f.freeMb) freeNow = f.freeMb, freeLow = freeLow ? std::min(freeLow, f.freeMb) : f.freeMb;
        const bool late = usual > 0 && f.ms > kSlowMs && f.ms > 2 * usual;
        if (late) {
            Slow s;
            s.at = float(f.at), s.ms = float(f.ms), s.ours = float(ours), s.page = float(page), s.other = float(f.other), s.usual = float(usual);
            s.state = f.state, s.before = f.before, s.freeMb = f.freeMb;
            s.verdict = judge(f.ms, usual, ours, page, f.state, f.before);
            for (int i = 0; i < kPlaces; ++i) {
                Top t{uint16_t(i), float(f.own[i])};
                for (Top& have : s.top) if (t.ms > have.ms) std::swap(t, have);
            }
            ++slow[s.verdict];
            latest[slowN++ % kLatest] = s;
            if (worstN < kWorst) worst[worstN++] = s;
            else if (Slow* least = std::min_element(worst, worst + kWorst, [](const Slow& a, const Slow& b) { return a.ms < b.ms; }); least->ms < s.ms) *least = s;
            if (s.ours > ourWorst.ours) ourWorst = s;
        }
        if (f.ms > kGapMs) { ++gaps, gapMs += f.ms; return; }
        for (Times* t : {&all, &byState[f.state]}) t->add(f.ms), t->ours += ours, t->page += page, t->other += f.other;
        recent[recentAt++ % kRecent] = float(f.ms);
        if (recentAt >= 31 && (usual <= 0 || ++sinceUsual >= 16)) {
            sinceUsual = 0;
            float s[kRecent];
            const int n = int(std::min<uint32_t>(recentAt, kRecent));
            std::copy(recent, recent + n, s);
            std::nth_element(s, s + n / 2, s + n);
            usual = s[n / 2];
        }
    }
};

constexpr int kRounds = 6;
constexpr double kBlockMs = 15000, kSettleMs = 1000;
struct Difference { double mean = 0, spread = 0; bool real = false; };
struct Compare {
    enum How : uint8_t { kNever, kRuns, kDone, kBroken };
    How how = kNever;
    bool withFirst[kRounds] = {};
    int block = 0;
    double inBlock = 0;
    std::vector<float> frame[2 * kRounds];
    double value[3][2][kRounds] = {};
    const char* why = "";
    char place[64] = {};

    static bool with(const bool* first, int block) { return first[block / 2] == (block % 2 == 0); }
    bool isWith() const { return with(withFirst, block); }
    bool leaveOut() const { return how == kRuns && !isWith(); }
    void start(uint32_t seed) {
        *this = Compare{};
        how = kRuns;

        for (int i = 0; i < kRounds; ++i) withFirst[i] = i < kRounds / 2;
        for (int i = kRounds - 1; i > 0; --i) {
            seed = seed * 1664525u + 1013904223u;
            std::swap(withFirst[i], withFirst[(seed >> 16) % uint32_t(i + 1)]);
        }
        for (auto& f : frame) f.reserve(4096);
    }
    void stop(const char* because) { if (how == kRuns) how = kBroken, why = because; }
    void add(double ms) {
        if (how != kRuns) return;
        inBlock += ms;
        if (inBlock - ms >= kSettleMs) frame[block].push_back(float(ms));
        if (inBlock < kBlockMs) return;
        inBlock = 0;
        if (++block < 2 * kRounds) return;
        finish();
    }
    void finish() {
        for (int b = 0; b < 2 * kRounds; ++b) {
            auto& f = frame[b];
            if (f.size() < 100) { how = kBroken, why = "too few frames"; return; }
            std::sort(f.begin(), f.end());
            const int w = with(withFirst, b);
            const double p[3] = {0.5, 0.95, 0.99};
            for (int k = 0; k < 3; ++k) value[k][w][b / 2] = f[std::min(f.size() - 1, size_t(p[k] * double(f.size())))];
        }
        how = kDone;
    }
    Difference difference(int k) const {
        double d[kRounds], mean = 0, var = 0;
        for (int i = 0; i < kRounds; ++i) mean += d[i] = value[k][1][i] - value[k][0][i];
        mean /= kRounds;
        for (const double v : d) var += (v - mean) * (v - mean);
        const double spread = 2.571 * std::sqrt(var / (kRounds - 1) / kRounds);
        return {mean, spread, std::fabs(mean) > spread && std::fabs(mean) >= 0.1};
    }
    double mean(int k, int w) const { double s = 0; for (const double v : value[k][w]) s += v; return s / kRounds; }
};

struct Row { uint64_t calls = 0, other = 0, late = 0; double otherMs = 0, worstOne = 0; };
struct Shared { char name[36] = {}; uint64_t calls = 0; double ms = 0, worst = 0; };
struct About {
    Shared shared[16];
    char version[32] = {}, loader[64] = {}, room[96] = {};
    uint32_t threads = 0;
    double drawnPerFrame = 0;
    bool details = false;
};
inline constexpr size_t kMostBytes = 64 * 1024;

struct Text {
    std::string s;
    void line(const char* f, ...) {
        char b[600];
        va_list a;
        va_start(a, f);
        const int n = vsnprintf(b, sizeof b, f, a);
        va_end(a);
        if (n > 0) s.append(b, size_t(std::min(n, int(sizeof b) - 1)));
        s += "\r\n";
    }
};
inline double fps(double ms) { return ms > 0 ? 1000 / ms : 0; }
inline void slowLine(Text& t, const Slow& s) {
    std::string parts;
    for (const Top& p : s.top) {
        if (p.ms < 0.05f) continue;
        char b[160];
        snprintf(b, sizeof b, "%s%s %.1f", parts.empty() ? "" : "; ", perf::kAbout[p.place].name, double(p.ms));
        parts += b;
    }
    const char* was = s.before != s.state ? kStateName[s.before] : "";
    t.line("%5d:%02d  %7.0f ms (usual %.0f)  %s | our code %.1f, game page %.1f, other threads %.1f | %s%s%s | free memory %u MB%s%s", int(s.at) / 60, int(s.at) % 60, double(s.ms),
           double(s.usual), kVerdictName[s.verdict], double(s.ours), double(s.page), double(s.other), was, *was ? " -> " : "", kStateName[s.state], s.freeMb, parts.empty() ? "" : " | ", parts.c_str());
}
inline std::string report(const Stats& s, const Row* row, const Compare& c, const About& a) {
    Text t;
    const Times& all = s.all;
    const double n = double(std::max<uint64_t>(all.n, 1)), own = all.ours / n, page = all.page / n;
    t.line("Leonida Outfitters: performance report. No names, no folders, no save data in here: it can be sent as it is.");
    t.line("");
    t.line("SHORT");
    if (all.n < 300) t.line("  Too short to say anything yet (%llu frames). Play a few minutes, then look again.", (unsigned long long)all.n);
    t.line("  Version %s, ViceHook %s, watched for %.0f min %.0f s", a.version, a.loader, std::floor(s.seconds / 60), std::fmod(s.seconds, 60.0));
    t.line("  Frames: %.0f a second on average, 1 %% low %.0f, usual frame %.1f ms, 95 %% under %.1f ms, 99 %% under %.1f ms", fps(all.mean()), fps(all.slowest(0.01)), all.part(0.5), all.part(0.95), all.part(0.99));
    t.line("  Our code: %.3f ms a frame on average = %.2f %% of the frame", own, all.sum > 0 ? 100 * all.ours / all.sum : 0);
    if (all.page > 0) t.line("  The game's own page code, run by our page: %.3f ms a frame on average, all frames together", page);
    if (s.ourWorst.ours > 0)
        t.line("  Our worst moment: %.0f ms of our code in a frame of %.0f ms, %s", double(s.ourWorst.ours), double(s.ourWorst.ms), kStateName[s.ourWorst.state]);
    else t.line("  Our worst moment: none, no slow frame had our code in it");
    uint64_t slow = 0;
    for (const uint64_t v : s.slow) slow += v;
    t.line("  Slow frames (over 50 ms and over twice the usual): %llu", (unsigned long long)slow);
    for (int v = 0; v < kVerdicts; ++v)
        if (s.slow[v]) t.line("    %5llu  %s", (unsigned long long)s.slow[v], kVerdictName[v]);
    if (s.gaps) t.line("  Without any frame for more than 5 s: %llu times, %.0f s in all (not in the averages)", (unsigned long long)s.gaps, s.gapMs / 1000);
    t.line("  Free memory of the PC: %u MB now, %u MB at the lowest%s", s.freeNow, s.freeLow, s.freeLow && s.freeLow < 1500 ? " (LOW: Windows then reads memory back from disk, which stutters in every part of the game)" : "");
    t.line("  White room: %s", a.room);
    t.line("");
    t.line("COMPARISON: with and without what we do every frame (Page Up, standing still, 3 minutes)");
    if (c.how == Compare::kNever) t.line("  Not done.");
    if (c.how == Compare::kRuns) t.line("  Running: block %d of %d.", c.block + 1, 2 * kRounds);
    if (c.how == Compare::kBroken) t.line("  Broken off: %s. Press Page Up to start again.", c.why);
    if (c.how == Compare::kDone) {
        static const char* const kWhat[3] = {"usual frame", "95 % under", "99 % under"};
        t.line("  %s; %d rounds of 15 s with and 15 s without, order shuffled", c.place, kRounds);
        for (int k = 0; k < 3; ++k) {
            const Difference d = c.difference(k);
            t.line("  %-12s with %.2f ms, without %.2f ms: %s (%+.2f ms, chance alone gives up to %.2f)", kWhat[k], c.mean(k, 1), c.mean(k, 0),
                   d.real ? d.mean > 0 ? "SLOWER WITH US" : "faster with us" : "no measurable difference", d.mean, d.spread);
        }
        t.line("  Left out in the \"without\" blocks: list of our pieces, salon slots, body parts, no filler, ring / thigh / body hair camera, worn pieces log.");
        t.line("  Not left out: payout check, vest, take off and saved outfits (they protect the save), and all hooks. Their cost is in the table below.");
    }
    t.line("");
    t.line("BY WHAT WAS GOING ON (work of ours that only slows the game shows here, not in our own time)");
    t.line("  %-34s %8s %7s %8s %8s %8s %8s %9s %9s", "", "frames", "fps", "usual", "95 %", "99 %", "worst", "our code", "game page");
    for (int i = 0; i < kStates; ++i) {
        const Times& b = s.byState[i];
        if (!b.n) continue;
        t.line("  %-34s %8llu %7.1f %8.1f %8.1f %8.1f %8.0f %9.3f %9.3f", kStateName[i], (unsigned long long)b.n, fps(b.mean()), b.part(0.5), b.part(0.95), b.part(0.99), b.worst, b.ours / double(b.n), b.page / double(b.n));
    }
    t.line("");
    t.line("BY PART, script thread, largest first (ms; own time only, so the lines can be added up)");
    t.line("  %-54s %10s %9s %9s %9s %9s %10s", "", "calls", "ms/frame", "in frames", "worst fr.", "longest", "total");
    std::vector<int> order;
    for (int i = 0; i < kPlaces; ++i) if (row[i].calls || s.place[i].own > 0) order.push_back(i);
    std::sort(order.begin(), order.end(), [&](int x, int y) { return s.place[x].own > s.place[y].own; });
    for (const int i : order)
        t.line("  %-54s %10llu %9.4f %9.0f %9.2f %9.2f %10.0f", perf::kAbout[i].name, (unsigned long long)row[i].calls, s.place[i].own / n, s.place[i].frames, s.place[i].worstFrame, row[i].worstOne, s.place[i].own);
    bool any = false;
    for (const Shared& x : a.shared) any |= x.calls != 0;
    if (any) {
        t.line("");
        t.line("OUR OTHER PLUGINS (script thread, counted as ours above)");
        for (const Shared& x : a.shared)
            if (x.calls) t.line("  %-54s %10llu %9.4f %9s %9s %9.2f %10.0f", x.name, (unsigned long long)x.calls, x.ms / n, "", "", x.worst, x.ms);
    }
    any = false;
    for (int i = 0; i < kPlaces; ++i) any |= row[i].other != 0 || row[i].late != 0;
    if (any) {
        t.line("");
        t.line("ON OTHER THREADS OF THE GAME (runs beside the frame: the game may or may not have waited for it)");
        for (int i = 0; i < kPlaces; ++i)
            if (row[i].other || row[i].late)
                t.line("  %-54s %10llu calls, %.4f ms a frame%s", perf::kAbout[i].name, (unsigned long long)(row[i].other + row[i].late), row[i].otherMs / n, row[i].late ? " (some counted, not timed)" : "");
    }
    t.line("");
    t.line("HOW TO READ IT");
    t.line("  A frame here is one round of the game's scripts; the game counted %.2f frames of its own per round. Frames made by frame generation are not seen.", a.drawnPerFrame);
    t.line("  \"longest\" is one single call with everything timed inside it. Not seen as ours: loading, memory and drawing that our props and clothes cause.");
    t.line("  Hooks that run very often are timed once in 4 to 64 calls and scaled up. Threads seen: %u.%s", a.threads, a.details ? " [Log] details = 1 was on: more lines in ViceHook.log than usual." : "");
    t.line("");
    t.line("SLOW FRAMES, the %d worst (minute:second since the start)", s.worstN);
    std::vector<Slow> w(s.worst, s.worst + s.worstN);
    std::sort(w.begin(), w.end(), [](const Slow& x, const Slow& y) { return x.ms > y.ms; });
    for (const Slow& x : w) slowLine(t, x);
    t.line("");
    const uint64_t have = std::min<uint64_t>(s.slowN, kLatest);
    t.line("SLOW FRAMES, the latest %llu of %llu, newest first", (unsigned long long)have, (unsigned long long)s.slowN);
    for (uint64_t i = 0; i < have && t.s.size() < kMostBytes - 800; ++i) slowLine(t, s.latest[(s.slowN - 1 - i) % kLatest]);
    if (t.s.size() > kMostBytes) t.s.resize(kMostBytes);
    return std::move(t.s);
}
}
