#include "spots.h"

#include <algorithm>
#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <sstream>

namespace spots {
namespace {
constexpr uint64_t kCheckMs = 500, kReportMs = 10000, kOwnedMs = 5000, kVerifyMs = 3000;

constexpr uint64_t kTurnMs = 3500, kTurning = 1500, kStartMs = 3000, kHeldStartMs = 1500, kOutMs = 3500, kLostMs = 600, kSpareMs = 3000;
constexpr uint64_t kWearMs = 5000;
constexpr uint64_t kFadeSpare = 1000;
constexpr uint64_t kWatchMs = 250, kPinMs = 2500, kLookMs = 2000;
constexpr float kPi = 3.14159265f, kTurnPerSecond = 2 * kPi, kMoved = 2.5f, kMaxSeconds = 20, kPinSpare = 8, kLeastCam = 0.9f;

constexpr float kSideShow = 70 * kPi / 180, kSideKeep = 80 * kPi / 180, kSideSpare = 0.15f;

std::string f(const char* fmt, ...) {
    char b[1000];
    va_list a;
    va_start(a, fmt);
    vsnprintf(b, sizeof b, fmt, a);
    va_end(a);
    return b;
}
float distance(const Pos& a, const Pos& b) {
    const float x = a.x - b.x, y = a.y - b.y, z = a.z - b.z;
    return std::sqrt(x * x + y * y + z * z);
}
float wrap(float a) { return std::remainder(a, 2 * kPi); }
const char* name(int who) { return who == 0 ? "Jason" : who == 1 ? "Lucia" : "nobody"; }
}

unsigned faceTo(float way, float heading) {
    const float a = wrap(way - heading), lx = -std::sin(a), ly = std::cos(a);
    return 1u << (std::fabs(lx) > std::fabs(ly) ? (lx > 0 ? 0 : 1) : (ly > 0 ? 2 : 3));
}
unsigned facesOf(const Spot& s) {
    unsigned out = 0;
    if (s.anySide) return 0;
    for (const float w : s.sides) out |= faceTo(w, s.heading);
    return out ? out : s.hasFront ? faceTo(s.front, s.heading) : 0;
}
float offSide(const Spot& s, const Box& b, const Pos& feet, float back) {
    if (s.anySide || (s.sides.empty() && !s.hasFront)) return 0;
    const float dx = feet.x - s.at.x, dy = feet.y - s.at.y;
    float least = kPi;
    if (!b.valid()) {
        if (dx * dx + dy * dy < 0.04f) return 0;
        const float way = std::atan2(-dx, dy);
        if (s.sides.empty()) return std::fabs(wrap(way - s.front));
        for (const float w : s.sides) least = std::min(least, std::fabs(wrap(way - w)));
        return least;
    }
    const float c = std::cos(s.heading), n = std::sin(s.heading);
    const float px = dx * c + dy * n - (b.mn.x + b.mx.x) / 2, py = -dx * n + dy * c - (b.mn.y + b.mx.y) / 2, hx = (b.mx.x - b.mn.x) / 2, hy = (b.mx.y - b.mn.y) / 2;
    const unsigned faces = facesOf(s);
    for (int k = 0; k < 4; ++k) {
        if (!(faces >> k & 1)) continue;
        const float before = (k == 0 ? px - hx : k == 1 ? -px - hx : k == 2 ? py - hy : -py - hy) + back;
        const float beside = std::max(0.f, k < 2 ? std::fabs(py) - hy : std::fabs(px) - hx);
        if (before >= 0) least = std::min(least, beside > 0 ? std::atan2(beside, before) : 0.f);
    }
    return least;
}
Anchor frontOf(const Box& b, const Pos& at, float heading, const Pos& feet, bool hasFront, float front, int keep) {
    return frontOf(b, at, heading, feet, hasFront ? faceTo(front, heading) : 0u, keep);
}
Anchor frontOf(const Box& b, const Pos& at, float heading, const Pos& feet, unsigned faces, int keep) {
    constexpr float outside = 0.12f, hand = 1.1f, wide = 1.25f, clearly = 0.3f, inset = 0.1f;
    const float c = std::cos(heading), s = std::sin(heading);
    const float cx = (b.mn.x + b.mx.x) / 2, cy = (b.mn.y + b.mx.y) / 2, hx = (b.mx.x - b.mn.x) / 2, hy = (b.mx.y - b.mn.y) / 2;
    const float dx = feet.x - at.x, dy = feet.y - at.y;
    const float px = dx * c + dy * s - cx, py = -dx * s + dy * c - cy;
    const float before[4] = {px - hx, -px - hx, py - hy, -py - hy};
    if (!faces) faces = hx >= hy * wide ? 12u : hy >= hx * wide ? 3u : 15u;
    int face = -1;
    for (int k = 0; k < 4; ++k)
        if (faces >> k & 1 && (face < 0 || before[k] > before[face])) face = k;
    if (keep >= 0 && faces >> keep & 1 && before[keep] + clearly >= before[face]) face = keep;
    const float nx = face == 0 ? 1.f : face == 1 ? -1.f : 0.f, ny = face == 2 ? 1.f : face == 3 ? -1.f : 0.f;
    const float x = cx + nx * (hx + outside), y = cy + ny * (hy + outside);
    const float low = at.z + b.mn.z, high = at.z + b.mx.z;
    Anchor out;
    out.face = face;
    out.at = {at.x + x * c - y * s, at.y + x * s + y * c, high - low < 2 * inset ? (low + high) / 2 : std::clamp(feet.z + hand, low + inset, high - inset)};

    float tx = std::clamp(px, -hx, hx) - px, ty = std::clamp(py, -hy, hy) - py;
    if (tx * tx + ty * ty < 0.01f) tx = -nx, ty = -ny;
    out.turn = wrap(std::atan2(-(tx * c - ty * s), tx * s + ty * c));
    return out;
}
Stand standAt(const Box& b, const Pos& at, float heading, const Pos& feet, bool hasFront, float front, float off) {
    return standAt(b, at, heading, feet, hasFront ? faceTo(front, heading) : 0u, off);
}
Stand standAt(const Box& b, const Pos& at, float heading, const Pos& feet, unsigned faces, float off) {
    const int face = frontOf(b, at, heading, feet, faces, -1).face;
    const float c = std::cos(heading), s = std::sin(heading), dx = feet.x - at.x, dy = feet.y - at.y;
    float x = dx * c + dy * s, y = -dx * s + dy * c;
    const auto along = [](float v, float lo, float hi) { const float in = std::min(0.4f, (hi - lo) / 2); return std::clamp(v, lo + in, hi - in); };
    float nx = 0, ny = 0;
    if (face < 2) nx = face == 0 ? 1.f : -1.f, x = face == 0 ? b.mx.x + off : b.mn.x - off, y = along(y, b.mn.y, b.mx.y);
    else ny = face == 2 ? 1.f : -1.f, y = face == 2 ? b.mx.y + off : b.mn.y - off, x = along(x, b.mn.x, b.mx.x);
    Stand out;
    out.feet = {at.x + x * c - y * s, at.y + x * s + y * c, feet.z};
    out.turn = wrap(std::atan2(nx * c - ny * s, -(nx * s + ny * c)));
    return out;
}
std::string sample(const Anchor& a, const Pos& feet) {
    constexpr const char* faces[] = {"none", "+x", "-x", "+y", "-y"};
    return f("button at %.2f %.2f %.2f on its %s face, %.2f m in front of you, %.2f m up, you turn to %.0f degrees", a.at.x, a.at.y, a.at.z, faces[a.face + 1],
             std::hypot(a.at.x - feet.x, a.at.y - feet.y), a.at.z - feet.z, a.turn * 180 / kPi);
}

void Runner::Cost::add(uint64_t v) { ++n, sum += v, worst = std::max(worst, v); }

int Runner::alive() const {
    int n = int(leaving.size());
    for (const Item& i : items) n += i.obj != Obj::None;
    return n;
}

std::vector<Handle> Runner::handles() const {
    std::vector<Handle> out;
    for (const auto* list : {&items, &leaving})
        for (const Item& i : *list)
            if (i.h.valid()) out.push_back(i.h);
    return out;
}

std::vector<Handle> Runner::lit() const {
    std::vector<Handle> out;
    for (const Item& i : items)
        if (i.lit) out.push_back(i.litOn);
    return out;
}
std::vector<int> Runner::pins() const {
    std::vector<int> out;
    for (const Item& i : items)
        if (i.pin) out.push_back(i.pin);
    return out;
}

const Box& Runner::boxOf(Item& i) {
    if (!i.boxAsked && i.s.objectKey) {
        i.boxAsked = g.box(i.s, &i.box);
        if (i.boxAsked) g.log(f("spot %s: %s is %.2f x %.2f x %.2f, its zero point %.2f %.2f %.2f from its middle", i.s.id.c_str(), i.s.object.c_str(), i.box.mx.x - i.box.mn.x,
                                i.box.mx.y - i.box.mn.y, i.box.mx.z - i.box.mn.z, -(i.box.mn.x + i.box.mx.x) / 2, -(i.box.mn.y + i.box.mx.y) / 2, -(i.box.mn.z + i.box.mx.z) / 2));
    }
    return i.box;
}
Anchor Runner::anchorOf(Item& i) {
    const Box& b = boxOf(i);
    if (i.s.mode == Mode::Spot && b.valid()) return frontOf(b, i.s.at, i.s.heading, p.at, facesOf(i.s), i.face);
    Anchor a;
    a.at = {i.s.at.x, i.s.at.y, i.s.at.z + 1.f};
    return a;
}

bool Runner::onSide(Item& i, const Pos& feet, bool keep, float* off) {
    const float a = i.s.anySide || (i.s.sides.empty() && !i.s.hasFront) ? 0 : offSide(i.s, boxOf(i), feet, keep ? kSideSpare : 0);
    if (off) *off = a;
    return a <= (keep ? kSideKeep : kSideShow);
}

void Runner::dark(Item& i, const char* why) {
    if (!i.lit) return;
    g.glow(i.litOn, i.litAs, false);
    i.lit = false;
    g.log(f("glow at %s: off, %s", i.s.id.c_str(), why));
}
void Runner::release(Item& i, const char* why) {
    dark(i, why);
    if (i.pin) g.unpin(i.pin);
    i.pin = 0, i.map = {}, i.looked = 0, i.pinAt = 0, i.lookAt = 0;
}
void Runner::glow(Item& i, uint64_t now, bool menu) {
    const bool may = st.glows && offered(i);
    if (!may || i.d > st.glowWithin + kPinSpare + (i.pin ? 2.f : 0.f)) return release(i, !st.glows ? "switched off" : !offered(i) ? "the outfit is taken or owned" : "too far away");
    if (i.s.mode == Mode::Spot && i.s.objectKey) {
        if (i.map.valid() && !g.exists(i.map)) {
            g.log(f("object of %s: the game took it away, looked for again", i.s.id.c_str()));
            release(i, "the object is gone");
        }
        if (!i.map.valid()) {
            if (!i.pin && i.looked < 10 && (!i.pinAt || now - i.pinAt >= kPinMs)) {
                i.pin = g.pin(i.s), i.pinAt = now;
                g.log(f("object of %s: %s asked for, pin %d, %.1f m away", i.s.id.c_str(), i.s.object.c_str(), i.pin, i.d));
            }
            if (i.pin && g.pinned(i.pin, i.s, &i.map)) {
                g.log(f("object of %s: FOUND by the pin after %llu ms, handle %llX %llX", i.s.id.c_str(), (unsigned long long)(now - i.pinAt), (unsigned long long)i.map.a, (unsigned long long)i.map.b));
            } else if (now >= i.lookAt && i.d <= st.glowWithin) {
                if (g.search(i.s, &i.map)) g.log(f("object of %s: FOUND by looking, handle %llX %llX", i.s.id.c_str(), (unsigned long long)i.map.a, (unsigned long long)i.map.b));
                else if (i.lookAt = now + (i.looked < 10 ? 0 : kLookMs), ++i.looked == 10) g.log(f("object of %s: NOT found yet, looked for again every 2 s", i.s.id.c_str()));
            }
        }
    }
    const Handle h = i.s.mode == Mode::Prop ? (i.obj == Obj::Up ? i.h : Handle{}) : i.map;
    const bool want = !menu && h.valid() && i.d <= st.glowWithin + (i.lit ? 1.f : 0.f);
    if (i.lit && !want) dark(i, menu ? "a menu is open" : "too far away");
    if (i.lit && !(i.litAs == st.look)) dark(i, "another look");
    if (!want || i.lit) return;
    i.litOn = h, i.litAs = st.look;
    if (g.glow(h, st.look, true)) {
        i.lit = true;
        g.log(f("glow at %s: on, %s (%.2f %.2f %.2f%s), %.1f m away", i.s.id.c_str(), st.look.name.c_str(), st.look.r, st.look.g, st.look.b, st.look.mark ? ", the game's mark" : "", i.d));
    } else {
        g.glow(h, st.look, false);
        st.glows = false;
        g.log(f("glow at %s: the game can't do it, no glow from here on", i.s.id.c_str()));
    }
}

bool Runner::takenNow(const Item& i) const { return st.ignoreOwned && taken.count(i.s.id + "/" + std::to_string(p.who)) != 0; }
bool Runner::offered(const Item& i) const {
    return forPlayer(i) && !takenNow(i) && (st.ignoreOwned || (i.own >= 0 && !ownedNow(i)));
}
bool Runner::wantObject(const Item& i) const {
    if (i.s.mode != Mode::Prop || !forPlayer(i)) return false;
    return !i.s.bagGoes || offered(i);
}
bool Runner::wantPrompt(const Item& i) const {
    return offered(i) && p.onFoot && (i.s.mode == Mode::Spot || i.obj == Obj::Up);
}

void Runner::set(std::vector<Spot> list, const Settings& s) {
    dropPrompt("the list changed");
    endTake("the list changed");
    for (Item& i : items) release(i, "the list changed");
    st = s;
    std::vector<Item> next;
    for (Spot& n : list) {
        Item item;

        for (Item& old : items)
            if (old.obj != Obj::None && old.s.id == n.id && old.s.key == n.key && old.s.mode == n.mode &&
                distance(old.s.at, n.at) < 0.01f && std::fabs(old.s.heading - n.heading) < 0.01f) {
                item = old;
                item.fails = 0, item.own = -1, item.boxAsked = false, item.box = {}, item.face = -1;
                old.obj = Obj::None, old.h = {};
            }
        item.s = std::move(n);
        next.push_back(std::move(item));
    }
    for (Item& old : items)
        if (old.obj != Obj::None) leaving.push_back(std::move(old));
    items = std::move(next);
    nextCheck = 0;
}

void Runner::letGo(Item& i, const char* why) {
    dark(i, "the bag goes");
    g.log(f("object of %s: taken away, %s", i.s.id.c_str(), why));
    g.remove(i.h);
    i.obj = Obj::Leaving;
}

void Runner::objects(Item& i) {
    if (i.obj == Obj::Making) {
        Handle h;
        switch (g.madeYet(i.ticket, &h)) {
        case Make::Running: return;
        case Make::Done:
            i.h = h, i.obj = Obj::Up, i.fails = 0;
            ++made;
            g.log(f("object of %s: made, %.1f m away (%d up)", i.s.id.c_str(), i.d, alive()));
            break;
        case Make::Stopped: i.obj = Obj::None; return;
        case Make::Lost: i.fails = st.tries; [[fallthrough]];
        case Make::Refused:
            i.obj = Obj::None;
            if (++i.fails >= st.tries)
                g.say(f("%s did not load: %s", i.s.outfit.c_str(), i.s.model.c_str()));
            return;
        }
    }
    if (i.obj == Obj::None) return;
    if (!g.exists(i.h)) {
        const bool ours = i.obj == Obj::Leaving;
        ours ? ++removed : ++gone;
        g.log(f("object of %s: %s", i.s.id.c_str(), ours ? "gone, as asked" : "the game took it, forgotten"));
        dark(i, "the object is gone");
        i.obj = Obj::None, i.h = {};
    } else if (i.obj == Obj::Leaving) {
        g.remove(i.h);
    }
}

int Runner::ownedOf(const Item& i, std::string* missing) {
    const auto& pieces = i.s.pieces[p.who];
    const int n = g.owned(pieces);
    missing->clear();
    if (n <= 0 || n >= int(pieces.size())) return n;
    bool clothes = false;
    for (uint32_t x : pieces) {
        if (g.owned({x}) > 0) continue;
        const bool nails = g.nails(x);
        clothes |= !nails;
        *missing += f(nails ? " %08X (nails or grillz)" : " %08X", x);
    }
    return clothes ? n : int(pieces.size());
}

void Runner::askOwned(uint64_t now) {
    if (st.ignoreOwned) return;
    int asked = 0;
    Item* oldest = nullptr;
    for (Item& i : items) {
        if (i.d > st.makeWithin || !forPlayer(i) || takenNow(i)) continue;
        if (i.own >= 0) {
            if (now - i.ownAt > kOwnedMs && (!oldest || i.ownAt < oldest->ownAt)) oldest = &i;
            continue;
        }
        if (asked == st.most) break;
        ++asked;
        std::string missing;
        i.own = ownedOf(i, &missing), i.ownAt = now;
        g.log(f("spot %s: %s owns %d of %d%s%s", i.s.id.c_str(), name(p.who), i.own, total(i), missing.empty() ? "" : ", not owned:", missing.c_str()));
    }
    if (asked || !oldest) return;
    std::string missing;
    const int n = ownedOf(*oldest, &missing);
    if (n != oldest->own)
        g.log(f("spot %s: %s now owns %d of %d (before: %d)%s%s", oldest->s.id.c_str(), name(p.who), n, total(*oldest), oldest->own, missing.empty() ? "" : ", not owned:", missing.c_str()));
    oldest->own = n, oldest->ownAt = now;
}

void Runner::dropPrompt(const char* why) {
    if (!prompt) return;
    if (g.promptValid(prompt)) g.promptRemove(prompt);
    g.log(f("prompt %d: off, %s", prompt, why));
    prompt = 0;
    downAt = 0, wasUp = pressSeen = false;
}

void Runner::choosePrompt() {
    size_t best = items.size();
    for (size_t k = 0; k < items.size(); ++k) {
        Item& i = items[k];
        const bool has = prompt && promptItem == k;
        if (i.d > i.s.reach + (has ? 0.5f : 0.f) || !wantPrompt(i)) {
            i.wrongSide = false;
            continue;
        }
        float off = 0;
        if (!onSide(i, p.at, has, &off)) {
            if (!i.wrongSide) g.log(f("spot %s: in reach, but %.0f degrees round from its side: no button", i.s.id.c_str(), off * 180 / kPi));
            i.wrongSide = true;
            continue;
        }
        i.wrongSide = false;

        const float d = i.d - (has ? 0.5f : 0.f);
        if (best == items.size() || d < items[best].d - (prompt && promptItem == best ? 0.5f : 0.f)) best = k;
    }
    if (prompt && best != promptItem) dropPrompt(items[promptItem].wrongSide ? "you are not before its side any more" : best == items.size() ? "out of reach" : "another spot is nearer");
    if (prompt && !downAt && !pressSeen && !g.promptValid(prompt)) {
        g.log(f("prompt %d: the game took it, made again", prompt));
        prompt = 0;
        wasUp = false;
    }
    if (best == items.size()) return;
    Item& i = items[best];
    const Anchor a = anchorOf(i);
    if (prompt && a.face != i.face) dropPrompt("you went round to another side");

    if (prompt && !downAt && !pressSeen && std::fabs(a.at.z - promptUp) > 0.2f) dropPrompt("you stand higher or lower now");
    if (prompt) return;
    i.face = a.face;
    prompt = g.promptAdd(i.s, i.h, a.at);
    promptItem = best, promptUp = a.at.z;
    g.log(prompt ? f("prompt %d: on at %s, %.1f m away; %s", prompt, i.s.id.c_str(), i.d, i.h.valid() ? "on our own object" : sample(a, p.at).c_str())
                 : f("prompt at %s: NOT made", i.s.id.c_str()));
}

void Runner::check() {
    const uint64_t now = g.ms();
    const char* was = stop;
    Player np;
    stop = g.stopped();
    if (!stop) {
        for (Item& i : leaving) {
            objects(i);
            if (i.obj == Obj::Up) letGo(i, "its spot is gone");
        }
        leaving.erase(std::remove_if(leaving.begin(), leaving.end(), [](const Item& i) { return i.obj == Obj::None; }), leaving.end());
    }
    if (!stop && !g.player(&np)) stop = "no player";
    if (!stop && np.who < 0) stop = "neither Jason nor Lucia";
    if (stop != was) g.log(stop ? f("stopped: %s", stop) : std::string("goes on"));
    if (stop) {
        dropPrompt(stop);
        endTake(stop);
        loadAhead(false);
        for (Item& i : items) release(i, stop);
        for (Item& i : items) i.own = -1;
        return;
    }
    p = np;
    if (p.who != lastWho) {
        g.log(f("played by %s", name(p.who)));
        lastWho = p.who;
        dropPrompt("other character");
        if (taking() && take.who != p.who) endTake("other character");
        for (Item& i : items) release(i, "other character");
        for (Item& i : items) i.own = -1;
    }
    for (Item& i : items) i.d = distance(p.at, i.s.at);
    for (Item& i : items) objects(i);
    askOwned(now);

    Item *farthest = nullptr, *next = nullptr;
    for (Item& i : items) {
        const bool want = wantObject(i);
        if (i.obj == Obj::Up && (!want || i.d > st.removeBeyond)) letGo(i, want ? "too far away" : "the outfit is taken");
        if (i.obj == Obj::Up && (!farthest || i.d > farthest->d)) farthest = &i;
        if (i.obj == Obj::None && want && i.fails < st.tries && i.d <= st.makeWithin && i.d >= st.notOnPlayer &&
            (!next || i.d < next->d))
            next = &i;
    }
    if (next && alive() < st.most) {
        next->ticket = g.startMake(next->s);
        if (next->ticket) next->obj = Obj::Making;
    } else if (next && farthest && farthest->d > next->d + (st.removeBeyond - st.makeWithin)) {
        letGo(*farthest, "a nearer spot needs the place");
    }
    const bool menu = st.glows && g.menu();
    for (Item& i : items) glow(i, now, menu);
    if (taking()) return;
    loadAhead(true);
    choosePrompt();
    speech(now);
    speechClose(now);
}

void Runner::loadAhead(bool allowed) {
    const Item* near = nullptr;
    if (allowed && p.onFoot)
        for (const Item& i : items)
            if (i.d <= st.loadWithin && offered(i) && (!near || i.d < near->d)) near = &i;
    const uint32_t anim = near ? near->s.anim[p.who] : 0;
    g.moveLoad(isMove(anim) ? anim : 0);
    if (near && st.holdMs > 0) g.wearLoad(near->s.pieces[p.who], near->s.outfitKey[p.who]);
    else g.wearLoad({}, 0);
}

const Line& Runner::nextLine(const std::vector<Line>& l) const {
    const size_t n = l.size(), last = size_t(std::find(l.begin(), l.end(), tried[p.who]) - l.begin());
    const size_t first = last < n ? last + 1 : 0;
    for (size_t k = 0; k < n; ++k)
        if (const Line& x = l[(first + k) % n]; !(x == heard[p.who])) return x;
    return l[first % n];
}

void Runner::giveWay(uint64_t now) {
    if (hushedAt && now - hushedAt >= 700) {
        hushedAt = 0;
        if (!g.talking()) ownIsTalk = true, g.log("line: no conversation was left after it was stopped, so the game counts our own line as one. Lines are not stopped any more");
    }
    if (!lineAt || ownIsTalk || now < nextListen) return;
    nextListen = now + 100;
    if (now - lineAt > st.lineLastsMs) { lineAt = 0; return; }
    if (!g.talking()) return;
    g.hush();
    g.log("line: stopped, a conversation began");
    lineAt = 0, cutMs = 0, talkAt = hushedAt = now;
}

void Runner::spoke(const Line& l, uint64_t now) {
    lineAt = spokeAt = now, nextListen = 0;
    cutMs = l.stopMs, cutAsked = now, cutFrom = 0;
}

void Runner::cutLine(uint64_t now) {
    if (!cutMs) return;
    const bool on = g.speaking();
    if (!cutFrom) {
        if (on) cutFrom = now;
        else if (now - cutAsked > 3000) cutMs = 0, g.log("line: its voice was not heard, so it is not cut");
        return;
    }
    if (on && now - cutFrom < uint64_t(cutMs)) return;
    if (on) g.hush();
    g.log(f("line: %s after %d ms (voice began %d ms after it was asked for)", on ? "cut" : "over by itself", int(now - cutFrom), int(cutFrom - cutAsked)));
    cutMs = 0, lineAt = 0;
}

void Runner::speechClose(uint64_t now) {
    if (!prompt || downAt || pressSeen || promptItem >= items.size() || !p.onFoot) return;
    Item& i = items[promptItem];
    const auto& l = i.s.closeLines[p.who];
    if (l.empty() || (!i.s.lines[p.who].empty() && !i.said[p.who].done)) return;
    if ((closeAt[p.who] && now - closeAt[p.who] < st.closeAgainMs) || (spokeAt && now - spokeAt < st.closeAfterMs)) return;
    if ((talkAt && now - talkAt < st.quietAfterMs) || g.speechBusy()) return;
    const auto at = std::find(l.begin(), l.end(), closeSaid[p.who]);
    const Line line = at == l.end() || at + 1 == l.end() ? l.front() : *(at + 1);
    const bool said = g.speak(line);
    closeAt[p.who] = now, closeSaid[p.who] = line;
    if (said) spoke(line, now);
    g.log(f("close line at %s: %s says %08X variation %d, %s", i.s.id.c_str(), name(p.who), line.context, line.variation, said ? "taken by the game" : "REFUSED by the game"));
}

void Runner::speech(uint64_t now) {
    if (g.talking()) talkAt = now;
    Item* nearest = nullptr;
    for (Item& i : items) {
        Item::Said& s = i.said[p.who];
        if (i.d > st.speakWithin) {
            s.refused = 0, s.waits.clear();
            if (s.done && (i.d > st.speakAgainBeyond || now - s.at > st.speakAgainMs)) s.done = false;
        } else if (!s.done && !i.s.lines[p.who].empty() && offered(i) && p.onFoot && (!nearest || i.d < nearest->d)) {
            nearest = &i;
        }
    }
    if (!nearest) return;
    Item::Said& s = nearest->said[p.who];
    if (const char* why = g.speechBusy()) {
        if (s.waits != why) g.log(f("line at %s: waits, %s", nearest->s.id.c_str(), why));
        s.waits = why;
        return;
    }
    if (talkAt && now - talkAt < st.quietAfterMs) return;
    const Line line = nextLine(nearest->s.lines[p.who]);
    const bool said = g.speak(line);
    if (said) spoke(line, now);
    tried[p.who] = line;
    if (said) heard[p.who] = line;
    g.log(f("line at %s: %s says %08X variation %d%s, %s (%.1f m away)", nearest->s.id.c_str(), name(p.who), line.context, line.variation,
            line.variation ? "" : " (the game picks)", said ? "taken by the game" : "REFUSED by the game", nearest->d));
    if (said || ++s.refused >= 3) s.done = true, s.at = now;
}

void Runner::buttons(uint64_t now) {
    pressSeen = g.promptPressed(prompt) || pressSeen;
    if (st.holdMs <= 0) { if (pressSeen) pressed(false); return; }
    if (st.wearButton) {
        if (g.promptHoldDone(prompt)) return pressed(true);
        if (pressSeen) pressed(false);
        return;
    }
    const bool held = g.promptHeld(prompt);
    if (!held) {
        wasUp = true;
        if (pressSeen) return pressed(false);
        if (downAt) downAt = 0, g.promptRing(prompt, 0);
        return;
    }
    if (!wasUp) return;
    if (!downAt) downAt = now;
    const float part = float(now - downAt) / float(st.holdMs);
    const bool game = g.promptHoldDone(prompt);
    if (part >= 1 || game) return g.log(f("prompt %d: held %llu ms, %s", prompt, (unsigned long long)(now - downAt), game ? "the game says done" : "by our own clock")), pressed(true);
    g.promptRing(prompt, part);
}
void Runner::pressed(bool equip) {
    Item& i = items[promptItem];
    Player np;
    if (g.stopped() || !g.player(&np) || np.who != p.who) return dropPrompt("pressed, but not as this player any more");
    if (distance(np.at, i.s.at) > i.s.reach + 1) return dropPrompt("pressed, but walked away");
    if (!onSide(i, np.at, true)) return dropPrompt("pressed, but not from its side");
    dropPrompt(equip ? "held" : "pressed");
    begin(i.s, boxOf(i), i.s.anim[p.who], false, "", equip);
}

bool Runner::tryOut(uint32_t anim, const std::string& what) {
    if (taking() && !take.tryOut) return g.say("Not now: an outfit is being taken"), false;
    Player np;
    const char* why = g.stopped();
    if (!why && (!g.player(&np) || np.who < 0)) why = "you are neither Jason nor Lucia";
    if (!why && !np.onFoot) why = "in a vehicle";
    if (why) return g.say(f("Not now: %s", why)), false;
    endTake("the next animation was asked for");
    Spot s;
    Box box;
    float best = 1e9f;
    bool behind = false;
    for (Item& i : items)
        if (const float d = distance(np.at, i.s.at); d <= i.s.reach && d < best && (i.s.mode == Mode::Spot || i.obj == Obj::Up)) {
            if (onSide(i, np.at, prompt && &i == &items[promptItem])) best = d, s = i.s, box = boxOf(i);
            else behind = true;
        }
    if (s.id.empty() && behind) return g.say("Not now: go round to the side it is taken from"), false;
    if (s.id.empty()) {
        const float h = g.facing();
        s.id = "no spot", s.at = {np.at.x - std::sin(h), np.at.y + std::cos(h), np.at.z};
    }
    dropPrompt("an animation is tried out");
    if (!st.tryCamera) s.camera = false;
    return begin(s, box, anim, true, what);
}

bool Runner::begin(const Spot& s, const Box& box, uint32_t anim, bool tryOut, const std::string& what, bool equip) {
    const uint64_t now = g.ms();
    Player np;
    if (!g.player(&np) || np.who < 0) return false;
    if (const char* why = !np.onFoot ? "in a vehicle" : g.disturbed(true)) return g.say(f("Not now: %s", why)), false;
    Take t;
    t.equip = equip;
    t.s = s, t.who = np.who, t.tryOut = tryOut, t.scenario = anim, t.name = what, t.from = np.at;
    t.s.seconds = std::isfinite(s.seconds) ? std::clamp(s.seconds, 0.f, kMaxSeconds) : 4.f;
    if (!tryOut) {
        t.before = g.owned(s.pieces[t.who]);
        g.log(f("take %s: %s really owns %d of %d before the press", s.id.c_str(), name(t.who), t.before, int(s.pieces[t.who].size())));
        if (t.before < 0) return g.say("Not taken: your inventory can't be read right now"), false;
    }
    const float dx = s.at.x - np.at.x, dy = s.at.y - np.at.y;
    t.box = box;
    t.target = s.hasStand ? s.stand : box.valid() ? frontOf(box, s.at, s.heading, np.at, facesOf(s), -1).turn : dx * dx + dy * dy > 0.01f ? std::atan2(-dx, dy) : g.facing();
    t.began = t.phaseAt = t.last = now;
    t.limit = now + kTurnMs + kTurning + kHeldStartMs + kStartMs + uint64_t(t.s.seconds * 1000) + kOutMs + kSpareMs;
    take = std::move(t);
    g.log(f("take %s: begins%s, player at %.2f %.2f %.2f, %.1f m from the spot, turns from %.0f to %.0f degrees, animation %08X %s", s.id.c_str(),
            tryOut ? " (try-out)" : "", np.at.x, np.at.y, np.at.z, distance(np.at, s.at), g.facing() * 180 / kPi, take.target * 180 / kPi, anim, what.c_str()));
    if (isMove(anim)) {
        constexpr float kBeforeFace = 0.06f;
        constexpr float off[kMoves] = {0.8f, 0.8f, 0.6f, 0.6f, 0.45f, 0.5f, 0.6f, 0.55f, 0.7f, 0.5f, 0.5f, 0.55f, 0.45f, 0.6f};
        const float usual = s.standOff >= 0 ? s.standOff : off[moveOf(anim)], far = std::sqrt(dx * dx + dy * dy);
        Pos eye = g.moveEye(anim);
        eye.x += s.shift[2], eye.y += s.shift[0], eye.z += s.shift[1];
        const auto up = [](Pos p, float h) { return p.z += h, p; };
        std::string aside;
        Stand to;
        const auto place = [&](float o, bool legs) {
            to = {np.at, take.target}, aside.clear();
            if (box.valid()) to = standAt(box, s.at, s.heading, np.at, facesOf(s), o);
            else if (far > 0.2f && s.id != "no spot") to.feet = {s.at.x - dx / far * (o + 0.25f), s.at.y - dy / far * (o + 0.25f), np.at.z};
            if (s.hasStand) to.turn = s.stand;
            if (distance(to.feet, np.at) >= 0.05f && (g.clear(up(np.at, 0.9f), up(to.feet, 0.9f)) < 1 || (legs && g.clear(up(np.at, 0.3f), up(to.feet, 0.3f)) < 1))) return false;

            const float rx = std::cos(to.turn), ry = std::sin(to.turn);
            float by = s.standSide;
            if (!std::isfinite(by)) {
                constexpr float look = 1.f, want = 0.6f, most = 0.35f;
                float room[2] = {look, look};
                for (int k = 0; k < 2; ++k)
                    for (const float h : {0.5f, 1.1f}) {
                        const float w = k ? look : -look;
                        const Pos a = up(to.feet, h), b{a.x + rx * w, a.y + ry * w, a.z};
                        room[k] = std::min(room[k], look * std::clamp(g.clear(a, b), 0.f, 1.f));
                    }
                const float left = std::max(0.f, want - room[0]), right = std::max(0.f, want - room[1]);
                by = left > 0 && right > 0 ? (room[1] - room[0]) / 2 : left > 0 ? std::min(left, room[1] - want) : -std::min(right, room[0] - want);
                by = std::clamp(by, -most, most);
                aside = f(", room left %.2f right %.2f", room[0], room[1]);
            }
            if (std::fabs(by) > 0.02f) {
                to.feet.x += rx * by, to.feet.y += ry * by;
                if (!s.hasStand) to.turn = wrap(to.turn + std::atan2(by, o + 0.15f));
                aside += f(", %.2f m to the %s", std::fabs(by), by > 0 ? "right" : "left");
            }
            return true;
        };
        const auto inside = [&](const Stand& at) {
            if (!box.valid()) return false;
            const float c = std::cos(at.turn), n = std::sin(at.turn), c2 = std::cos(s.heading), n2 = std::sin(s.heading);
            const float ex = at.feet.x + eye.x * c - eye.y * n - s.at.x, ey = at.feet.y + eye.x * n + eye.y * c - s.at.y, ez = at.feet.z + eye.z - s.at.z;
            const float x = ex * c2 + ey * n2, y = -ex * n2 + ey * c2;
            return x > box.mn.x && x < box.mx.x && y > box.mn.y && y < box.mx.y && ez > box.mn.z && ez < box.mx.z;
        };
        const bool own = take.s.camera && ownPicture(anim);
        const float back = eye.y + kBeforeFace;
        const bool tall = box.valid() && s.at.z + box.mx.z > np.at.z + eye.z - 0.05f;
        bool free = own && looksBack(anim) && tall && back > usual && place(back, true) && !inside(to);
        if (!free) free = place(usual, false);
        take.stand = free ? to.feet : np.at;
        if (free || s.hasStand) take.target = to.turn;
        const bool in = own && inside({take.stand, take.target});
        if (own && (in || !g.frontFree(anim, s, take.stand, take.target))) {
            take.scenario = anim + kMoves;
            g.log(f("take %s: %s, it goes beside the back", s.id.c_str(), in ? "the front camera would be inside the thing" : "no room for the camera in front"));
        }
        take.s.seconds = std::max(0.5f, g.moveSeconds(take.scenario) - 0.7f);
        take.limit += uint64_t(kMaxSeconds * 1000);
        g.log(f("take %s: move %s, stands at %.2f %.2f %.2f, %.2f m from here%s%s, looks to %.0f degrees", s.id.c_str(), kMoveNames[moveOf(anim)], take.stand.x, take.stand.y,
                take.stand.z, distance(take.stand, np.at), free ? "" : " (something is in the way: stays here)", aside.c_str(), take.target * 180 / kPi));
    }
    take.phase = Phase::Turn;
    take.wasVisible = g.visible();
    take.held = true;
    g.hold(true);
    take.fade = tryOut && !st.tryFade ? 0 : st.fadeMs;
    if (take.fade > 0) take.limit += 2 * (uint64_t(take.fade) + kFadeSpare), take.phase = Phase::Dim, take.dark = true, g.fade(true, take.fade);
    return true;
}

void Runner::next(Phase to, uint64_t now, const char* what) {
    g.log(f("take %s: %s, %llu ms after the press", take.s.id.c_str(), what, (unsigned long long)(now - take.began)));
    take.phase = to, take.phaseAt = now, take.notOn = 0;
}

void Runner::watch(uint64_t now) {
    if (now < take.watchAt) return;
    take.watchAt = now + kWatchMs;
    constexpr const char* names[] = {"none", "turning", "starting", "playing", "on the way out", "counting", "getting dark", "getting dark again", "dark, all given"};
    g.log(f("seen +%llu ms, %s: %s", (unsigned long long)(now - take.began), names[int(take.phase)], g.see().c_str()));
    sight();
}
void Runner::sight() {
    if (!take.wasVisible || g.visible()) return;
    Player np;
    if (g.stopped() || !g.player(&np) || np.who != take.who) return;
    if (take.held) take.held = false, g.hold(false), g.log(f("take %s: the body is hidden while control is held, control given back early", take.s.id.c_str()));
    g.show();
    if (!take.shown) g.log(f("take %s: the body had been made INVISIBLE, shown again", take.s.id.c_str()));
    take.shown = true;
}

void Runner::camera(const Pos& feet) {
    const float s = std::sin(take.target), c = std::cos(take.target);
    const bool low = take.s.mode == Mode::Prop;
    const Pos look{feet.x - s * 0.5f, feet.y + c * 0.5f, feet.z + (low ? 0.6f : 1.1f)}, body{feet.x, feet.y, feet.z + 1.2f};
    Pos eye;
    float best = 0;
    for (const float side : {take.s.camSide, -take.s.camSide}) {
        const float a = take.target + kPi + side * kPi / 180;
        const Pos e{look.x - std::sin(a) * take.s.camDistance, look.y + std::cos(a) * take.s.camDistance, feet.z + take.s.camHeight};
        const float way = distance(body, e), part = std::clamp(g.clear(body, e), 0.f, 1.f);
        const float far = part >= 1 ? way : std::max(0.f, way * part - 0.25f);
        if (far > best + 0.05f) best = far, eye = {body.x + (e.x - body.x) * far / way, body.y + (e.y - body.y) * far / way, body.z + (e.z - body.z) * far / way};
        g.log(f("take %s: camera at %.0f degrees beside the back has %.2f of %.2f m free", take.s.id.c_str(), side, far, way));
        if (part >= 1) break;
    }
    if (best < std::min(kLeastCam, take.s.camDistance)) return g.log(f("take %s: no room for a camera, goes on without", take.s.id.c_str()));
    take.cam = g.camOn(eye, look, take.dark ? 0 : int(take.s.camTime * 1000));
    g.log(f("take %s: camera %s at %.2f %.2f %.2f, looks at %.2f %.2f %.2f", take.s.id.c_str(), take.cam ? "on" : "NOT made", eye.x, eye.y, eye.z, look.x, look.y, look.z));
}

void Runner::giveBack() {
    sight();
    if (take.cam) g.camOff(0);
    if (take.held) g.hold(false);
    if (take.anim) {
        g.animStop(true);
        lastAnim = take.scenario, lastAnimUntil = g.ms() + 4000;
    }
    take.cam = take.held = take.anim = false;
    lightUp();
}
void Runner::lightUp() {
    if (!take.dark) return;
    take.dark = false, take.lightAt = g.ms();
    g.fade(false, take.fade);
}

void Runner::endTake(const std::string& why) {
    if (!taking()) return;
    giveBack();
    const bool given = take.phase == Phase::Verify || take.phase == Phase::Dark;
    if (take.equipAsked) g.wearStop();
    if (take.phase == Phase::Dark) g.added(take.s, false, take.words);
    g.log(f("take %s: BROKEN OFF after %llu ms, %s. Control, camera and animation given back; %s", take.s.id.c_str(),
            (unsigned long long)(g.ms() - take.began), why.c_str(), given ? "the pieces were given before" : "nothing given"));
    const bool quiet = take.tryOut || given;
    take = {};
    nextCheck = 0;
    if (!quiet) g.say(f("Not taken: %s", why.c_str()));
}

void Runner::takeFrame(uint64_t now) {
    Player np;
    const char* why = g.stopped();
    if (!why && !g.player(&np)) why = "no player";
    if (!why && np.who != take.who) why = "other character";
    if (!why && take.phase == Phase::Verify) return verify(now);
    if (!why && take.phase == Phase::Dark) return darkFrame(now);
    if (!why) why = !np.onFoot ? "in a vehicle" : g.disturbed(false);
    if (!why && now >= take.limit) why = "time limit";
    g.moveFrame();
    if (!why && distance(np.at, take.from) > kMoved && !(isMove(take.scenario) && distance(np.at, take.stand) <= kMoved)) why = "moved away";
    if (why) return endTake(why);
    watch(now);

    const uint64_t in = now - take.phaseAt;
    const float dt = float(std::min<uint64_t>(now - take.last, 100)) / 1000.f;
    take.last = now;
    const bool faded = g.dark() || in > uint64_t(take.fade) + kFadeSpare;
    switch (take.phase) {
    case Phase::Dim:
        if (faded) next(Phase::Turn, now, g.dark() ? "the screen is dark" : "the screen did NOT get dark, goes on");
        return;
    case Phase::DimOut:
        if (faded) leave(now, "dark again, animation and camera taken away");
        return;
    case Phase::Turn: {
        if (g.animAny()) {
            if (in > kTurnMs) return endTake("the animation before did not end");
            if (!take.gone) take.gone = true, g.animStop(take.dark), g.log(f("take %s: leaves the animation before", take.s.id.c_str()));
            take.turnAt = now;
            return;
        }
        if (!take.turnAt) take.turnAt = now;
        const float h = g.facing(), left = wrap(take.target - h), step = take.dark ? kPi : kTurnPerSecond * dt;
        const bool turned = std::fabs(left) < 0.03f || now - take.turnAt > kTurning;
        if (!turned) g.face(wrap(h + std::clamp(left, -step, step)));
        if (turned && std::fabs(left) >= 0.03f) g.log(f("take %s: NOT fully turned, %.0f degrees left", take.s.id.c_str(), left * 180 / kPi));
        if (turned && !take.scenario) return next(Phase::Out, now, "turned, no animation is set");
        if (!turned) return;
        if (isMove(take.scenario)) g.movePlace(take.stand, take.target, take.s.shift);
        g.animStart(take.scenario);
        take.anim = true;
        return next(Phase::Start, now, "turned, animation asked for");
    }
    case Phase::Start:
        if (g.animRunning(take.scenario)) {
            next(Phase::Play, now, "animation plays");
            if (take.s.camera && !take.cam && !ownPicture(take.scenario)) camera(np.at);
            lightUp();
            return;
        }
        if (take.dark && in > uint64_t(st.mostDark)) {
            g.log(f("take %s: not begun after %llu ms in the dark, the picture comes back without it", take.s.id.c_str(), (unsigned long long)in));
            if (take.s.camera && !isMove(take.scenario)) camera(np.at);
            lightUp();
        }
        if (take.held && in > kHeldStartMs) {
            take.held = false, g.hold(false), take.phaseAt = now;
            return g.log(f("take %s: not begun after %llu ms, control given back, waits again", take.s.id.c_str(), (unsigned long long)in));
        }
        if (in > kStartMs) take.early = true, leave(now, "the animation DID NOT START, the take ends here and still counts");
        return;
    case Phase::Play:
        if (g.animRunning(take.scenario)) take.notOn = 0;
        else if (!take.notOn) take.notOn = now;
        else if (now - take.notOn > kLostMs) return take.early = true, leave(now, "the animation ENDED BY ITSELF, the take ends with it and still counts");
        if (in < uint64_t(take.s.seconds * 1000)) return;
        return leave(now, "animation and camera on their way back");
    case Phase::Out:
        if (take.anim && !g.animAny()) {
            take.anim = false;
            g.log(f("take %s: animation over, %llu ms after the press", take.s.id.c_str(), (unsigned long long)(now - take.began)));
        }
        if (take.anim && in > kOutMs) {
            g.log(f("take %s: the animation does not end, stopped the quick way", take.s.id.c_str()));
            g.animStop(true);
            lastAnim = take.scenario, lastAnimUntil = now + 4000;
            take.anim = false;
        }
        if (!take.anim && take.held) take.held = false, g.hold(false);
        if (take.cam && now >= take.camBackAt) take.cam = false, g.camGone();
        if (take.anim || take.cam) return;
        break;
    default: return;
    }

    g.log(f("seen at the end: %s", g.see().c_str()));
    sight();
    if (take.tryOut) {
        lightUp();
        if (take.early) g.say(f("%s: the game did not start it, or it ended by itself", take.name.c_str()));
        g.log(f("take %s: try-out done after %llu ms", take.s.id.c_str(), (unsigned long long)(now - take.began)));
        take = {};
        nextCheck = 0;
        return;
    }
    g.give(take.s.pieces[take.who]);
    next(Phase::Verify, now, "pieces given");
    verify(now);
}

void Runner::leave(uint64_t now, const char* what) {
    if (take.fade > 0 && !take.dark) {
        take.dark = true, g.fade(true, take.fade);
        return next(Phase::DimOut, now, what);
    }
    g.animStop(take.dark);
    if (take.cam) {
        const int ease = take.dark ? 0 : int(take.s.camTime * 1000);
        g.camOff(ease);
        take.camBackAt = now + uint64_t(std::max(ease, 0)) + 50;
        if (ease <= 0) take.cam = false;
    }
    next(Phase::Out, now, what);
}

void Runner::verify(uint64_t now) {
    const auto& pieces = take.s.pieces[take.who];
    const int n = g.owned(pieces), all = int(pieces.size());
    if (n < all && now - take.phaseAt < kVerifyMs) return;
    Take t = std::move(take);
    take = {};
    nextCheck = 0;
    for (Item& i : items)
        if (i.s.id == t.s.id) i.own = n, i.ownAt = now;
    g.log(f("take %s: %s really owns %d of %d after the press, done after %llu ms", t.s.id.c_str(), name(t.who), n, all, (unsigned long long)(now - t.began)));
    if (n < all) {
        if (t.dark) g.fade(false, t.fade);
        return g.say(f("%s: only %d of %d pieces are owned (%d before)", t.s.outfit.c_str(), n, all, t.before));
    }
    taken.insert(t.s.id + "/" + std::to_string(t.who));
    if (!t.s.sounds.empty()) g.log(f("take %s: reward sound, choice %d", t.s.id.c_str(), t.s.reward));
    for (const Sound& x : t.s.sounds) g.play(x);
    t.words = t.before == n ? f("%s taken. You already owned all %d pieces", t.s.outfit.c_str(), n)
                            : f("%s taken. Pieces owned: %d of %d (%d before)", t.s.outfit.c_str(), n, all, t.before);
    if (!t.dark && !t.equip) return g.added(t.s, false, t.words);
    take = std::move(t);
    if (take.equip) take.equipAsked = g.wear(pieces, take.s.outfitKey[take.who]), g.log(f("take %s: putting it on, %s", take.s.id.c_str(), take.equipAsked ? "asked for" : "NOT possible"));
    next(Phase::Dark, now, take.dark ? "sound, still dark" : "sound");
}
void Runner::darkFrame(uint64_t now) {
    const bool busy = take.equipAsked && now - take.phaseAt < kWearMs && g.wearing();
    if (busy) return;
    if (take.dark && now - take.phaseAt >= uint64_t(st.darkMs)) return lightUp();
    if (take.dark || (take.lightAt && !g.light() && now - take.lightAt <= uint64_t(take.fade) + kFadeSpare)) return;
    const Take t = std::move(take);
    take = {};
    nextCheck = 0;
    g.log(f("take %s: the picture is back, %llu ms after the press", t.s.id.c_str(), (unsigned long long)(now - t.began)));
    const bool worn = t.equipAsked && g.worn();
    if (t.equip) g.log(f("take %s: %s", t.s.id.c_str(), worn ? "put on" : "NOT put on, it is in the wardrobe"));
    if (t.equipAsked) g.wearStop();
    g.added(t.s, worn, t.words);
}

void Runner::report(uint64_t now) {
    if (now < nextReport) return;
    if (nextReport && st.report && !items.empty() && checks.n && frames.n)
        g.log(f("cost: check %.0f us average, %llu worst (%llu checks); frame %.1f us average, %llu worst (%llu frames); spots %d, "
                "objects %d, made %d, removed %d, taken by the game %d",
                double(checks.sum) / double(checks.n), (unsigned long long)checks.worst, (unsigned long long)checks.n,
                double(frames.sum) / double(frames.n), (unsigned long long)frames.worst, (unsigned long long)frames.n, int(items.size()),
                alive(), made, removed, gone));
    if (takes.n)
        g.log(f("cost during a take: frame %.1f us average, %llu worst (%llu frames)", double(takes.sum) / double(takes.n),
                (unsigned long long)takes.worst, (unsigned long long)takes.n));
    checks = {}, frames = {}, takes = {};
    nextReport = now + kReportMs;
}

void Runner::frame() {
    if (idle()) { nextReport = 0; return; }
    const uint64_t t0 = g.us();
    const uint64_t now = g.ms();
    cutLine(now);
    giveWay(now);
    const bool in = taking();
    if (in) takeFrame(now);
    else if (prompt) buttons(now);
    if (now >= nextCheck) {
        const uint64_t c0 = g.us();
        nextCheck = now + kCheckMs;
        check();
        checks.add(g.us() - c0);
        if (lastAnimUntil && !taking()) {
            if (!stop && g.animOn(lastAnim)) g.log("the animation of before still plays, stopped again"), g.animStop(true);
            if (now >= lastAnimUntil) lastAnimUntil = 0;
        } else if (taking()) {
            lastAnimUntil = 0;
        }
    }
    (in ? takes : frames).add(g.us() - t0);
    report(now);
}

namespace {
std::string trim(const std::string& s) {
    const size_t a = s.find_first_not_of(" \t\r\n"), b = s.find_last_not_of(" \t\r\n");
    return a == std::string::npos ? "" : s.substr(a, b - a + 1);
}
bool hexes(const std::string& s, std::vector<uint32_t>* out) {
    std::istringstream in(s);
    std::string w;
    while (in >> w) {
        char* end = nullptr;
        const unsigned long v = std::strtoul(w.c_str(), &end, 16);
        if (*end || !v || w.size() > 8) return false;
        out->push_back(uint32_t(v));
    }
    return true;
}
}

namespace {
bool number(const std::string& v, float* out) {
    char more = 0;
    return sscanf(v.c_str(), "%f %c", out, &more) == 1 && std::isfinite(*out);
}
bool place(const std::string& v, Pos* at) {
    char more = 0;
    return sscanf(v.c_str(), "%f %f %f %c", &at->x, &at->y, &at->z, &more) == 3 && std::isfinite(at->x + at->y + at->z);
}
bool hash32(const std::string& v, uint32_t* out) {
    const std::string h = v.rfind("0x", 0) == 0 || v.rfind("0X", 0) == 0 ? v.substr(2) : v;
    if (h.empty() || h.size() > 8 || h.find_first_not_of("0123456789abcdefABCDEF") != std::string::npos) return false;
    *out = uint32_t(std::strtoul(h.c_str(), nullptr, 16));
    return true;
}
bool range(const std::string& v, float lo, float hi, float* out) {
    float x = 0;
    if (!number(v, &x) || x < lo || x > hi) return false;
    *out = x;
    return true;
}
bool yes(const std::string& v, bool* out) { return (v == "0" || v == "1") && (*out = v == "1", true); }
std::vector<std::string> words(const std::string& s) {
    std::istringstream in(s);
    std::vector<std::string> out;
    for (std::string w; in >> w;) out.push_back(w);
    return out;
}
bool whole(const std::string& v, int lo, int hi, int* out) {
    if (v.empty() || v.size() > 4 || v.find_first_not_of("0123456789") != std::string::npos) return false;
    const int x = std::atoi(v.c_str());
    return x >= lo && x <= hi && (*out = x, true);
}
int character(const std::string& key, const char* base) {
    return key == std::string(base) + "_jason" ? 0 : key == std::string(base) + "_lucia" ? 1 : -1;
}

bool line(const std::string& val, std::vector<Line>* out) {
    const auto w = words(val);
    Line l;
    if (w.empty() || w.size() > 3 || !hash32(w[0], &l.context) || !l.context) return false;
    if (w.size() >= 2 && !whole(w[1], 1, 99, &l.variation)) return false;
    if (w.size() == 3 && !whole(w[2], 100, 9999, &l.stopMs)) return false;
    return out->push_back(l), true;
}
using Sounds = std::map<int, std::vector<Sound>>;

bool sounds(const std::string& val, std::vector<Sound>* out) {
    const auto w = words(val);
    if (w.empty() || w.size() % 2 || w.size() > 8) return false;
    std::vector<Sound> l;
    for (size_t i = 0; i < w.size(); i += 2) {
        Sound s;
        if (!hash32(w[i], &s.set) || !hash32(w[i + 1], &s.sound) || !s.set || !s.sound) return false;
        l.push_back(s);
    }
    return *out = l, true;
}

bool look(const std::string& val, Look* out) {
    Look l;
    int n = 0;
    if (val.rfind("game ", 0) == 0) l.mark = true, l.name = trim(val.substr(5));
    else if (sscanf(val.c_str(), "%f %f %f %n", &l.r, &l.g, &l.b, &n) == 3 && n) l.name = trim(val.substr(size_t(n)));
    const auto ok = [](float x) { return std::isfinite(x) && x >= 0 && x <= 1; };
    if (l.name.empty() || !ok(l.r) || !ok(l.g) || !ok(l.b) || (!l.mark && l.r + l.g + l.b <= 0)) return false;
    return *out = l, true;
}
bool global(File& o, std::vector<Line>* lines, std::vector<Line>* closeLines, Sounds& choices, const std::string& key, const std::string& val) {
    if (const int w = character(key, "line"); w >= 0) return line(val, &lines[w]);
    if (const int w = character(key, "line_close"); w >= 0) return line(val, &closeLines[w]);
    if (int n = 0; key.rfind("sound_", 0) == 0) return whole(key.substr(6), 1, 99, &n) && !choices.count(n) && sounds(val, &choices[n]);
    if (key == "ignore_owned") return yes(val, &o.ignoreOwned);
    if (key == "hold_control") return yes(val, &o.holdControl);
    if (key == "game_scene") return yes(val, &o.gameScene);
    if (key == "open_locker") return yes(val, &o.openLocker);
    if (key == "block_melee") return yes(val, &o.blockMelee);
    if (key == "glow_cover") return yes(val, &o.glowCover);
    if (key == "tryout_camera") return yes(val, &o.tryCamera);
    if (key == "tryout_fade") return yes(val, &o.tryFade);
    if (key == "fade") return range(val, 0, 3, &o.fade);
    if (key == "popup_worn") return o.popupWorn = val, val.size() < 400;
    if (key == "hold") return range(val, 0, 3, &o.hold);
    if (key == "hold_definition") {
        std::vector<uint32_t> k;
        if (!hexes(val, &k) || k.size() != 1) return false;
        return o.holdDefinition = k[0], true;
    }
    if (key == "prompt_flags") return yes(val, &o.promptFlags);
    if (key == "hold_words") return o.holdWords = val, val.size() < 100;
    if (key == "popup") return o.popup = val, val.size() < 400;
    if (key == "popup_seconds") return range(val, 1, 30, &o.popupSeconds);
    if (key == "dark") return range(val, 0, 5, &o.dark);
    if (key == "glow") return whole(val, 0, 99, &o.glow);
    if (key == "glow_distance") return range(val, 2, 50, &o.glowDistance);
    if (int n = 0; key.rfind("look_", 0) == 0) {
        Look l;
        return whole(key.substr(5), 1, 99, &n) && look(val, &l) && o.looks.emplace(n, l).second;
    }
    if (key == "ignore_states") return o.ignoreStates = val, true;
    return false;
}
bool setting(Spot& s, const std::string& key, const std::string& val) {
    constexpr float rad = kPi / 180;
    const auto who = [&key](const char* base) { return character(key, base); };
    float deg = 0;
    if (key == "outfit") return s.outfit = val, true;
    if (key == "bag") return s.model = val, s.mode = val.empty() ? Mode::Spot : Mode::Prop, true;
    if (key == "at") return val.empty() || place(val, &s.at);
    if (key == "reach") return range(val, 0.5f, 10, &s.reach);
    if (key == "object") return s.object = val, true;
    if (key == "front") return val.empty() || (range(val, -360, 360, &deg) && (s.front = deg * rad, s.hasFront = true));
    if (key == "sides") {
        if (val.empty()) return true;
        if (val == "any") return s.anySide = true, s.sides.clear(), true;
        std::vector<float> l;
        for (const auto& w : words(val)) {
            if (!range(w, -360, 360, &deg)) return false;
            l.push_back(deg * rad);
        }
        if (l.size() > 4) return false;
        return s.sides = l, s.anySide = false, true;
    }
    if (key == "heading" || key == "object_heading") return range(val, -360, 360, &deg) && (s.heading = deg * rad, true);
    if (key == "stand_heading") return val.empty() || (range(val, -360, 360, &deg) && (s.stand = deg * rad, s.hasStand = true));
    if (key == "prompt") return val.empty() || hash32(val, &s.label);
    if (key == "seconds") return range(val, 0, kMaxSeconds, &s.seconds);
    if (key == "bag_goes") return yes(val, &s.bagGoes);
    if (key == "camera") return yes(val, &s.camera);
    if (key == "move") {
        for (uint32_t k = 0; k < kMoves; ++k)
            if (val == kMoveNames[k] || val == std::string(kMoveNames[k]) + " side")
                return s.anim[0] = s.anim[1] = k + 1 + (val == kMoveNames[k] ? 0 : kMoves), true;
        return false;
    }
    if (key == "outfit_key_jason" || key == "outfit_key_lucia") {
        std::vector<uint32_t> k;
        if (!hexes(val, &k) || k.size() > 1) return false;
        s.outfitKey[key == "outfit_key_lucia"] = k.empty() ? 0 : k[0];
        return true;
    }
    if (key == "stand_side") return val.empty() || range(val, -1, 1, &s.standSide);
    if (key == "stand_distance") return val.empty() || range(val, 0, 3, &s.standOff);
    if (key == "camera_shift") {
        float v[3];
        int n = 0;
        if (val.empty()) return true;
        if (sscanf(val.c_str(), "%f %f %f%n", &v[0], &v[1], &v[2], &n) != 3 || size_t(n) != val.size()) return false;
        for (int k = 0; k < 3; ++k) if (!(std::fabs(v[k]) <= 3)) return false; else s.shift[k] = v[k];
        return true;
    }
    if (key == "camera_distance") return range(val, 0.5f, 10, &s.camDistance);
    if (key == "camera_height") return range(val, 0, 5, &s.camHeight);
    if (key == "camera_side") return range(val, -180, 180, &s.camSide);
    if (key == "camera_time") return range(val, 0, 3, &s.camTime);
    if (const int w = who("animation"); w >= 0) return val.empty() ? (s.anim[w] = 0, true) : hash32(val, &s.anim[w]);
    if (const int w = who("pieces"); w >= 0) return s.pieces[w].clear(), hexes(val, &s.pieces[w]);
    if (const int w = who("line"); w >= 0) return line(val, &s.lines[w]);
    if (key == "reward") return val.empty() || whole(val, 0, 99, &s.reward);
    return false;
}

std::string content(std::string raw) {
    if (raw.rfind("\xEF\xBB\xBF", 0) == 0) raw.erase(0, 3);
    return trim(raw.substr(0, raw.find('#')));
}
bool section(const std::string& l, std::string* id) {
    if (l.size() < 3 || l.front() != '[' || l.back() != ']') return false;
    *id = trim(l.substr(1, l.size() - 2));
    return true;
}
}

File parse(const std::string& text) {
    File out;
    std::istringstream in(text);
    std::string raw, id;
    std::set<std::string> ids;
    std::vector<Line> lines[2], closeLines[2];
    Sounds choices;
    Spot s;
    bool open = false, spoiled = false, placed = false;
    const auto close = [&] {
        if (!open) return;
        open = false;
        if (spoiled) return;
        if (s.pieces[0].empty() && s.pieces[1].empty()) return out.bad.push_back("[" + s.id + "]: no pieces");
        if (const auto c = choices.find(s.reward); c != choices.end()) s.sounds = c->second;
        if (s.reward && s.sounds.empty()) out.bad.push_back("[" + s.id + "] reward = " + std::to_string(s.reward) + ": there is no such sound, so none");
        for (int w = 0; w < 2; ++w)
        {
            if (s.lines[w].empty()) s.lines[w] = lines[w];
            s.closeLines[w] = closeLines[w];
        }
        if (!placed) return out.unplaced.push_back(s.id);
        out.spots.push_back(s);
    };
    while (std::getline(in, raw)) {
        const std::string l = content(raw);
        if (l.empty()) continue;
        if (section(l, &id)) {
            close();
            s = {}, s.id = id, open = true, placed = false;
            spoiled = id.empty() || !ids.insert(id).second;
            if (spoiled) out.bad.push_back(l + ": used twice, or empty");
            continue;
        }
        const size_t eq = l.find('=');
        const std::string key = trim(l.substr(0, eq)), val = eq == std::string::npos ? "" : trim(l.substr(eq + 1));
        const bool ok = eq != std::string::npos && (open ? setting(s, key, val) : global(out, lines, closeLines, choices, key, val));
        if (!ok) out.bad.push_back(open ? "[" + s.id + "] " + l : l);
        if (ok && open && key == "at") placed = !val.empty();
        if (!ok && open && (key == "at" || key.rfind("pieces", 0) == 0)) spoiled = true;
    }
    close();
    return out;
}

std::string withValue(const std::string& text, const std::string& key, const std::string& value) {
    std::istringstream in(text);
    std::string out, raw, id;
    bool done = false, spot = false;
    while (std::getline(in, raw)) {
        const std::string l = content(raw);
        spot |= section(l, &id);
        if (!raw.empty() && raw.back() == '\r') raw.pop_back();
        const size_t eq = l.find('='), note = raw.find('#');
        if (!done && !spot && eq != std::string::npos && trim(l.substr(0, eq)) == key) {
            done = true;
            raw = key + " = " + value + (note == std::string::npos ? "" : "   " + raw.substr(note));
        }
        out += raw + "\n";
    }
    return done ? out : "";
}

std::string moved(const std::string& text, const std::string& id, const Pos& at, float heading) {
    std::istringstream in(text);
    std::string out, raw, here;
    bool done = false;
    while (std::getline(in, raw)) {
        const std::string l = content(raw);
        const std::string key = trim(l.substr(0, l.find('=')));
        if (!raw.empty() && raw.back() == '\r') raw.pop_back();
        const bool head = section(l, &here);
        if (here == id && !head && (key == "at" || key == "heading")) continue;
        out += raw + "\n";
        if (head && here == id && !done) {
            done = true;
            out += f("at = %.3f %.3f %.3f\nheading = %.1f\n", at.x, at.y, at.z, wrap(heading) * 180 / kPi);
        }
    }
    return done ? out : "";
}

}
