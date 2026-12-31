// Wardrobe Studio: the clothes you wear on the gear wheel, the part that touches the game. All rights reserved.

#include "clotheswheel_tick.h"

#include <atomic>
#include <string>
#include <vector>

#include "clotheswheel.h"

#include "autoadd.h"
#include "common.h"
#include "config.h"
#include "nativeshop.h"
#include "nofill.h"
#include "takeoff.h"
#include "tattooclear.h"
#include "wornkits.h"

namespace clotheswheel {
namespace {
constexpr uint64_t INV_ID_FROM_PED = 0x5C09919CEC2DCB5Dull;

constexpr uint64_t GET_BLACKBOARD_INT = 0x67070F9848E46E4Cull;
constexpr uint64_t SET_BLACKBOARD_INT = 0xB3C09450A0ACFEF3ull;
constexpr uint64_t PICTURE_EXISTS = 0xD1ACB47F05307118ull;
constexpr uint64_t kLookEvery = 100, kPatchEvery = 1000, kOwnedLasts = 5000, kNotOwnedLasts = 1000, kHookWait = 15000;
constexpr int kWholeBody = 20;

SRWLOCK g_lock = SRWLOCK_INIT;
Offer g_offer;
Ped g_offerPed{};
bool g_offered = false;
int g_offerWho = 0;
struct Pressed { uint32_t kit; bool on; };
Pressed g_presses[8];
int g_pressCount = 0;

std::atomic<bool> g_live{false};
std::atomic<bool> g_section{false};
std::atomic<bool> g_heads{false};
std::atomic<unsigned> g_asked{0};
std::atomic<uint64_t> g_given{0};

Watch g_watch[2];
bool g_read = false;
Ped g_ped{};
int g_who = -1;
struct Own { uint32_t kit; bool owned; uint64_t at; };
std::vector<Own> g_own;
std::string g_told;
bool g_stylesOn = false;

struct Lock {
    Lock() { AcquireSRWLockExclusive(&g_lock); }
    ~Lock() { ReleaseSRWLockExclusive(&g_lock); }
};

bool offerFor(const Ped& ped, Offer& out) {
    Lock lock;
    if (!g_offered || memcmp(&ped, &g_offerPed, sizeof ped) != 0) return false;
    out = g_offer;
    return true;
}
void answer(const Ped& ped, unsigned long long array) {
    if (!array || !g_live.load(std::memory_order_acquire)) return;
    const uint32_t n = *reinterpret_cast<const uint32_t*>(array + 8);
    if (n > 512 || *reinterpret_cast<const uint32_t*>(array + 0x10) != sizeof(Row)) return;
    Offer offer;
    const bool known = offerFor(ped, offer);
    const Given given = fill(reinterpret_cast<Row*>(array + 0x28), int(n), known ? &offer : nullptr, g_section.load(), g_heads.load());
    g_given = uint64_t(given.worn) | uint64_t(given.off) << 8 | uint64_t(given.noRoom) << 16 | 1ull << 24;
    ++g_asked;
}
bool pressing(uint32_t item, bool& on) {
    __try { return pressOf(nativeshop::scriptThread(), item, on); } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
void onRecord(unsigned item) {
    if (!g_live.load(std::memory_order_acquire)) return;
    {
        Lock lock;
        if (!g_offered || !g_offer.find(item)) return;
    }
    bool on = false;
    if (!pressing(item, on)) return;
    int who;
    uint32_t covers;
    {
        Lock lock;
        const Piece* p = g_offer.find(item);
        if (!p) return;
        covers = coversOf(p->category), who = g_offerWho;
        g_offer.pressed(item, on);
        if (g_pressCount < int(std::size(g_presses))) g_presses[g_pressCount++] = {item, on};
    }
    if (on) nofill::onAtWheel(who, item);
    else nofill::offAtWheel(who, item, covers);
}
bool styleAsked() {
    __try { return standsAt(nativeshop::scriptThread(), kStyleAsks); } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
uint32_t styleOf(uint32_t kit) {
    if (!g_live.load(std::memory_order_acquire)) return 0;
    uint32_t style = 0;
    {
        Lock lock;
        if (const Piece* p = g_offered ? g_offer.find(kit) : nullptr) style = p->style;
    }
    return style && styleAsked() ? style : 0;
}

std::wstring file() { return ws::moduleDir() + L"WardrobeStudio_clotheswheel.txt"; }
void readFile() {
    if (g_read) return;
    g_read = true;
    FILE* f = _wfsopen(file().c_str(), L"r", _SH_DENYNO);
    if (!f) return;
    Memory m[2];
    read(f, m);
    fclose(f);
    g_watch[0].memory = m[0], g_watch[1].memory = m[1];
}
void writeFile() {
    FILE* f = _wfsopen(file().c_str(), L"w", _SH_DENYNO);
    if (!f) return;
    const Memory m[2] = {g_watch[0].memory, g_watch[1].memory};
    write(f, m);
    fclose(f);
}

bool owned(const Ped& p, uint32_t kit, uint64_t now) {
    for (Own& o : g_own)
        if (o.kit == kit && now - o.at < (o.owned ? kOwnedLasts : kNotOwnedLasts)) return o.owned;
    unsigned slot = 0;
    takeoff::trueMarks(true);
    const bool is = autoadd::markedWorn(vh::invoke<int32_t>(INV_ID_FROM_PED, p), kit, &slot) >= 0;
    takeoff::trueMarks(false);
    for (Own& o : g_own) if (o.kit == kit) { o.owned = is, o.at = now; return is; }
    if (g_own.size() >= 128) g_own.clear();
    g_own.push_back({kit, is, now});
    return is;
}

bool sumIs(uint64_t program, uint32_t end, uint64_t want, uint64_t (*sum)(const uint8_t*, const void*), const void* of) {
    __try {
        const uint64_t code = *reinterpret_cast<const uint64_t*>(program + 0xE8);
        return code && *reinterpret_cast<const uint32_t*>(program + 0xF8) >= end && sum(reinterpret_cast<const uint8_t*>(code), of) == want;
    } __except (EXCEPTION_EXECUTE_HANDLER) { return false; }
}
uint64_t programOf(uint32_t name) { return name == scriptcode::kShared ? scriptcode::shared() : scriptcode::gamemodes(); }
bool aroundIsGame(bool section) {
    if (!section) return sumIs(scriptcode::gamemodes(), kAroundEnd, kAroundSum, [](const uint8_t* code, const void*) { return aroundSum(code); }, nullptr);
    return std::all_of(std::begin(kAroundAll), std::end(kAroundAll), [](const Around& a) {
        return sumIs(programOf(a.program), a.to, a.sum, [](const uint8_t* code, const void* of) { return sumOf(*static_cast<const Around*>(of), code); }, &a);
    });
}

bool g_tab = false, g_shown = false;
enum class Is { none, in, foreign, failed, noHook };
Is g_is = Is::none;
void say(Is is) {
    if (is == g_is) return;
    g_is = is;
    if (is == Is::in) ws::log("clothes wheel: in%s%s", !g_section ? "" : g_tab ? ", on a page of their own, with a tab" : ", on a page of their own, without a tab", g_stylesOn ? "" : ", but a piece goes back on in its first wear style: no hook on the style list");
    else if (is == Is::foreign) ws::log("clothes wheel: NOT in: the wheel's script is not as expected (another mod?), left alone");
    else if (is == Is::failed) ws::log("clothes wheel: NOT in: the script could not be written");
    else if (is == Is::noHook) ws::log("clothes wheel: NOT in: a hook it needs is missing (worn pieces %s, piece records %s)", wornkits::on() ? "on" : "NOT on", takeoff::hookMarks() ? "on" : "NOT on");
}

struct Place { scriptcode::Patch* patch; const uint8_t* ours; };
const uint8_t* without(int i) { return i == kTabAt ? kNoTab : i == kHelpAt ? kNoHelp : kAll[i]; }
bool g_ownEmblems = false;
int placesOf(bool section, Place* out) {
    if (!section) return out[0] = {&g_kind, kKindSix}, 1;
    for (int i = 0; i < kPlaces; ++i) out[i] = {&g_all[i], i == kEmblemsAt && g_ownEmblems ? kOwnEmblems : g_tab ? kAll[i] : without(i)};
    return kPlaces;
}
bool stands(const Place& p) {
    scriptcode::Patch q = *p.patch;
    memcpy(q.game, p.ours, q.size);
    return scriptcode::isGame(programOf(q.name), q);
}
void adopt(const Place& p) {
    if (!p.patch->on) memcpy(p.patch->ours, p.ours, p.patch->size), p.patch->on = true;
}

bool tabAs(bool on) {
    bool all = true;
    for (const int i : {kHelpAt, kTabAt}) {
        const uint64_t program = programOf(g_all[i].name);
        const Place tab{&g_all[i], kAll[i]}, none{&g_all[i], without(i)}, &other = on ? none : tab;
        if (program && (on || stands(tab))) g_shown = true;
        if (!program || !stands(other)) continue;
        adopt(other);
        all = scriptcode::put(program, *other.patch, on ? kAll[i] : without(i)) && all;
    }
    return all;
}

bool ownPictures() {
    return std::all_of(std::begin(kOwnPictures), std::end(kOwnPictures), [](uint64_t name) { return vh::invoke<bool>(PICTURE_EXISTS, name); });
}
void emblemsAs(bool own) {
    const Place other{&g_all[kEmblemsAt], own ? kAll[kEmblemsAt] : kOwnEmblems};
    const uint64_t program = programOf(other.patch->name);
    if (program && stands(other)) {
        adopt(other);
        if (!scriptcode::put(program, *other.patch, own ? kOwnEmblems : kAll[kEmblemsAt])) return;
    }
    g_ownEmblems = own;
}
int g_toldEmblems = -1;
void tellEmblems() {
    static int lines = 0;
    if (g_toldEmblems == int(g_ownEmblems)) return;
    g_toldEmblems = g_ownEmblems;
    if (++lines <= 20) ws::log("clothes wheel: emblems: %s", g_ownEmblems ? "our own" : "the game's, our pictures are not in the game");
}

bool back(bool section, bool& others) {
    Place places[kPlaces];
    bool all = true;
    const bool stay = section && g_shown;
    if (stay) tabAs(false);
    for (int i = placesOf(section, places); i--;) {
        const Place& p = places[i];
        const uint64_t program = programOf(p.patch->name);
        if (stay && kStays[i] && program && stands({p.patch, without(i)})) continue;
        if (!program || !p.patch->on || scriptcode::restoreOurs(program, *p.patch)) continue;
        if (stands(p)) all = false;
        else others = true, p.patch->on = false;
    }
    return all;
}

bool g_filling = false;
int g_fillFrames = 0;
unsigned g_askedBefore = 0;
void fillBack() {
    const Place p{&g_fill, kFillNow};
    if (stands(p)) adopt(p);
    const uint64_t program = scriptcode::gamemodes();
    if (program && g_fill.on && !scriptcode::restoreOurs(program, g_fill) && stands(p)) return;
    g_fill.on = g_filling = false;
}

void tellPage(int number) {
    static int last = 0, lines = 0;
    if (number == last || (last == kClothesPage && number == kItemsPage)) return;
    last = number;
    if (++lines <= 60)
        ws::log("clothes wheel: page: %s (words asked for so far: middle tab %u, right tab %u)", number == kClothesPage ? "clothes" : number == kItemsPage ? "items" : number == 0 ? "weapons, or the wheel closed" : "one we do not know",
                tattooclear::wheelWordAsked(false), tattooclear::wheelWordAsked(true));
}

int g_tabs = 0;
void tellTabs(int tabs) {
    static int lines = 0;
    if ((tabs != 2 && tabs != 1) || tabs == g_tabs) return;
    g_tabs = tabs;
    tattooclear::wheelThree(tabs == 2);
    if (++lines <= 20) ws::log("clothes wheel: tabs: %s", tabs == 2 ? "weapons, items, clothes" : "weapons, items (a trunk)");
}

void page() {
    if (!g_live.load() || !g_section.load()) return;
    const Ped p = ws::me();
    const int number = ws::exists(p) ? vh::invoke<int32_t>(GET_BLACKBOARD_INT, p, kPageNumber) : 0;
    tellTabs(ws::exists(p) ? vh::invoke<int32_t>(GET_BLACKBOARD_INT, p, kTabsNumber) : 0);
    tellPage(number);
    if (g_filling) {
        const bool asked = g_asked.load() != g_askedBefore;
        if (!asked && ++g_fillFrames < kFillWaits) return;
        static int told = 0;
        if (!asked && g_fillFrames == kFillWaits && told++ < 5) ws::log("clothes wheel: the clothes page: the wheel did NOT ask for its list again");
        return fillBack();
    }
    if (number != kClothesPage) return;
    vh::invoke<int32_t>(SET_BLACKBOARD_INT, p, kPageNumber, kItemsPage, -1);
    g_askedBefore = g_asked.load(), g_fillFrames = 0;
    g_filling = scriptcode::put(scriptcode::gamemodes(), g_fill, kFillNow);
    if (!g_filling) fillBack();
}

bool word(uint64_t now) {
    static uint64_t next = 0;
    static int tries = 0;
    static bool on = false;
    if (on && tattooclear::wheelWord(true)) return true;
    if (now < next || tries >= 5) return on = false;
    next = now + 5000, ++tries;
    on = tattooclear::wheelWord(true);
    if (on) tries = 0;
    if (!on && tries == 5) ws::log("clothes wheel: no tab of its own: the game's text function could not be hooked");
    return on;
}

void out(const char* why) {
    if (!g_live.load()) return;
    const bool section = g_section.load();
    if (section) fillBack();
    bool others = false;
    if (!back(section, others)) {
        static bool told = false;
        if (!told) ws::log("clothes wheel: %s: the script change could NOT be taken out, the wheel gets no clothes from us", why);
        told = true;
        return;
    }
    ws::log("clothes wheel: out: %s%s", why, others ? "; another mod's bytes stand there now, left alone" : "");
    g_live = false;
    g_tabs = 0;
    tattooclear::wheelThree(false);
    wornkits::onWheel(nullptr);
    takeoff::onItemRecord(nullptr);
    nativeshop::wheelStyles(nullptr);
    g_is = Is::none;
}
void in(uint64_t now) {
    static uint64_t next = 0, since = 0;
    if (now < next) return;
    next = now + kPatchEvery;
    if (!since) since = now;
    const bool section = cfg::clothesWheel == 2;
    if (!scriptcode::gamemodes() || (section && !scriptcode::shared())) return;
    if (!wornkits::on() || !takeoff::hookMarks()) {
        if (g_live.load()) out("a hook it needs is gone");
        if (now - since >= kHookWait) say(Is::noHook);
        return;
    }
    const bool tab = section && word(now);
    if (tab != g_tab && g_live.load()) ws::log("clothes wheel: its tab is %s", tab ? "in" : "out: the text hook is gone");
    tabAs(tab);
    g_tab = tab;
    emblemsAs(section && ownPictures());
    if (!g_live.load()) {
        Place other[kPlaces];
        bool any = false, ignored = false;
        for (int i = placesOf(!section, other); i--;) if ((section || !kStays[i]) && stands(other[i])) adopt(other[i]), any = true;
        if (any) back(!section, ignored);
        if (section) fillBack();
    }
    Place places[kPlaces];
    const int n = placesOf(section, places);
    int here = 0;
    bool foreign = false;
    for (int i = 0; i < n; ++i) {
        if (stands(places[i])) adopt(places[i]), ++here;
        else if (!scriptcode::isGame(programOf(places[i].patch->name), *places[i].patch)) foreign = true;
    }
    if (foreign || !aroundIsGame(section)) {
        if (g_live.load()) out("the script was changed");
        else if (here) back(section, foreign);
        say(Is::foreign);
        return;
    }
    g_section = section;
    g_stylesOn = nativeshop::wheelStyles(&styleOf);
    wornkits::onWheel(&answer);
    takeoff::onItemRecord(&onRecord);
    g_live = true;
    for (int i = 0; i < n && here < n; ++i) {
        if (stands(places[i])) continue;
        if (!scriptcode::put(programOf(places[i].patch->name), *places[i].patch, places[i].ours)) {
            out("not written");
            say(Is::failed);
            return;
        }
    }
    if (section) tellEmblems();
    say(Is::in);
}

std::string list(const Piece* p, int n, const char* none) {
    std::string s;
    for (int kind = 1; kind < kKinds; ++kind) {
        bool named = false;
        for (int i = 0; i < n; ++i) {
            if (kindOf(p[i].category) != kind) continue;
            char one[12];
            snprintf(one, sizeof one, " %08X", p[i].kit);
            if (!named) s += std::string(s.empty() ? " " : ", ") + nameOf(kind);
            named = true, s += one;
        }
    }
    return s.empty() ? none : s;
}

bool onPage(uint32_t category) { return kindOf(category) && (cfg::clothesWheel == 2 || kindOf(category) < kNeck); }
void look(const Ped& p, int who, uint64_t now) {
    static takeoff::WornPiece all[512];
    const int n = takeoff::wornPieces(p, all, 512);
    if (n < kWholeBody) return;
    Piece worn[kMostWorn];
    int count = 0;
    for (int i = 0; i < n && count < kMostWorn; ++i)
        if (onPage(all[i].category)) worn[count++] = {all[i].kit, all[i].style, all[i].category};
    Watch& watch = g_watch[who];
    Event events[kMostWorn * 2 + 8];
    bool changed = false;
    const int happened = watch.look(worn, count, now, events, int(std::size(events)), changed);
    for (int i = 0; i < happened; ++i) {
        const Event& e = events[i];
        const char* kind = nameOf(kindOf(e.piece.category));
        if (e.what == Did::off) ws::log("clothes wheel: off: %s %08X (style %08X): it stays on the wheel", kind, e.piece.kit, e.piece.style);
        else if (e.what == Did::on) ws::log("clothes wheel: on: %s %08X (style %08X)", kind, e.piece.kit, e.piece.style);
        else if (e.what == Did::pushed) ws::log("clothes wheel: %s %08X was pushed off by it: it stays on the wheel", kind, e.piece.kit);
        else if (e.what == Did::failed) ws::log("clothes wheel: %08X was pressed and is still %s after %d s", e.piece.kit, e.wasOn ? "NOT on the body" : "on the body", int(kPressHolds / 1000));
        else ws::log("clothes wheel: another %s came on (%08X): the ones taken off are forgotten", kind, e.piece.kit);
    }
    if (changed) writeFile();

    Offer offer;
    Piece notOwned[kMostWorn];
    int others = 0;
    for (int i = 0; i < count; ++i) (owned(p, worn[i].kit, now) ? offer.worn[offer.worns++] : notOwned[others++]) = worn[i];
    for (int i = 0; i < watch.memory.n; ++i) if (onPage(watch.memory.off[i].category) && owned(p, watch.memory.off[i].kit, now)) offer.addOff(watch.memory.off[i]);
    const int offs = offer.offs;
    for (const Press& press : watch.press) if (press.kit) offer.pressed(press.kit, press.on);
    if (watch.lastOn && now - watch.lastOn < kPushes) offer.pressed(0, true);
    {
        Lock lock;
        for (int i = 0; i < g_pressCount; ++i) offer.pressed(g_presses[i].kit, g_presses[i].on);
        g_offer = offer, g_offerPed = p, g_offerWho = who, g_offered = true;
    }
    const std::string told = std::string(who ? "Lucia: worn:" : "Jason: worn:") + list(offer.worn, offer.worns, " none") + "; off:" + list(offer.off, offs, " none") +
                             (others ? "; not owned, left out:" + list(notOwned, others, "") : "");
    if (told != g_told) ws::log("clothes wheel: %s", told.c_str());
    g_told = told;
}

void takePresses(uint64_t now) {
    Pressed got[std::size(g_presses)];
    int n;
    {
        Lock lock;
        n = g_pressCount;
        std::copy(g_presses, g_presses + n, got);
        g_pressCount = 0;
    }
    if (g_who < 0) return;
    for (int i = 0; i < n; ++i) {
        ws::log("clothes wheel: press on %08X: %s", got[i].kit, got[i].on ? "put on" : "take off");
        g_watch[g_who].pressed(got[i].kit, got[i].on, now);
    }
}
void nobody() {
    Lock lock;
    g_offered = false;
    g_pressCount = 0;
}
void tellGiven() {
    static uint64_t told = 0;
    static int lines = 0;
    const uint64_t g = g_given.load();
    if (g == told || lines >= 40) return;
    told = g, ++lines;
    ws::log("clothes wheel: the wheel made its list: %d worn, %d off%s", int(g & 0xFF), int(g >> 8 & 0xFF), g >> 16 & 0xFF ? ", no room for the rest" : "");
}
}

void tick() {
    if (!cfg::clothesWheel) {
        if (g_live.load()) out("switched off"), nobody();
        if (!g_live.load()) tattooclear::wheelWord(false);
        return;
    }
    if (g_live.load() && g_section.load() != (cfg::clothesWheel == 2)) out("set to the other way");
    page();
    const uint64_t now = ws::now();
    if (cfg::clothesWheel == 2) word(now);
    else tattooclear::wheelWord(false);
    takePresses(now);
    static uint64_t next = 0;
    if (now < next) return;
    next = now + kLookEvery;
    const Ped p = ws::me();
    const std::string name = ws::exists(p) ? ws::who(p) : "Other";
    if (name != "Jason" && name != "Lucia") {
        out("not Jason or Lucia");
        nobody();
        g_who = -1;
        return;
    }
    const int who = name == "Lucia";
    readFile();
    if (g_who != who || memcmp(&p, &g_ped, sizeof p) != 0) {
        g_who = who, g_ped = p;
        g_own.clear();
        g_watch[who].n = -1;
        for (Press& press : g_watch[who].press) press = {};
        g_watch[who].lastOn = g_watch[who].lastPress = 0;
        nobody();
    }
    g_heads = takeoff::headsIn();
    look(p, who, now);
    in(now);
    tellGiven();
}

void onUnload(bool processExit) {
    if (processExit) return;
    out("unload");
}
}
