// Outfits in the world, the part a real mod can take over: a list of spots, one prompt at the nearest one, and the take
// (turn, animation, camera, give). It makes no game call itself: everything goes through Game, so the same file runs
// against the game (game.cpp) and against a pretend game (tests\sim.cpp).

#pragma once
#include <cstdint>
#include <map>
#include <set>
#include <string>
#include <vector>

namespace spots {

struct Pos { float x = 0, y = 0, z = 0; };
struct Handle {
    uint64_t a = 0, b = 0;
    bool valid() const { return a || b; }
};
struct Line {
    uint32_t context = 0;
    int variation = 0;
    int stopMs = 0;
    bool operator==(const Line& o) const { return context == o.context && variation == o.variation; }
};
struct Sound { uint32_t set = 0, sound = 0; };
struct Box {
    Pos mn, mx;
    bool valid() const { return mx.x > mn.x && mx.y > mn.y && mx.z > mn.z; }
};
struct Look {
    std::string name;
    float r = 0, g = 0, b = 0;
    bool mark = false;
    bool operator==(const Look& o) const { return r == o.r && g == o.g && b == o.b && mark == o.mark; }
};

constexpr const char* kMoveNames[] = {"locker", "locker_right", "rack", "shelf", "floor", "suitcase", "counter", "trash", "scuba", "swimbag", "reach", "reach_cabinet", "suitcase_low", "cart"};
constexpr uint32_t kMoves = 14;
constexpr bool isMove(uint32_t anim) { return anim >= 1 && anim <= 2 * kMoves; }
constexpr uint32_t moveOf(uint32_t anim) { return (anim - 1) % kMoves; }
constexpr bool ownPicture(uint32_t anim) { return isMove(anim) && anim <= kMoves; }

constexpr bool looksBack(uint32_t anim) { const uint32_t m = moveOf(anim); return ownPicture(anim) && (m <= 3 || m == 10 || m == 11); }
enum class Mode { Spot, Prop };

struct Spot {
    std::string id, outfit, model;
    uint64_t key = 0;
    Mode mode = Mode::Spot;
    Pos at;
    float reach = 3;
    float heading = 0;
    std::string object;
    uint64_t objectKey = 0;
    bool hasFront = false;
    float front = 0;

    bool anySide = false;
    std::vector<float> sides;
    bool hasStand = false;
    float stand = 0;
    uint32_t label = 0;
    uint32_t anim[2] = {};
    float seconds = 4;
    bool camera = true, bagGoes = true;
    float standSide = NAN;
    float standOff = -1;
    float shift[3] = {};
    float camDistance = 2.2f, camHeight = 1.5f, camSide = 35, camTime = 0.9f;
    std::vector<Line> lines[2];
    std::vector<Line> closeLines[2];
    int reward = 0;
    std::vector<Sound> sounds;
    std::vector<uint32_t> pieces[2];
    uint32_t outfitKey[2] = {};
};

struct Anchor {
    Pos at;
    int face = -1;
    float turn = 0;
};

Anchor frontOf(const Box&, const Pos& at, float heading, const Pos& feet, unsigned faces, int keep);
Anchor frontOf(const Box&, const Pos& at, float heading, const Pos& feet, bool hasFront, float front, int keep);
unsigned faceTo(float way, float heading);
unsigned facesOf(const Spot&);

float offSide(const Spot&, const Box&, const Pos& feet, float back);

struct Stand { Pos feet; float turn = 0; };
Stand standAt(const Box&, const Pos& at, float heading, const Pos& feet, unsigned faces, float off);
Stand standAt(const Box&, const Pos& at, float heading, const Pos& feet, bool hasFront, float front, float off);
std::string sample(const Anchor&, const Pos& feet);

enum class Make { Running, Done, Stopped, Refused, Lost };

struct Player { Pos at; int who = -1; bool onFoot = true; };

struct Game {
    virtual ~Game() = default;
    virtual uint64_t ms() = 0;
    virtual uint64_t us() = 0;
    virtual const char* stopped() = 0;
    virtual bool player(Player*) = 0;
    virtual uint32_t startMake(const Spot&) = 0;
    virtual Make madeYet(uint32_t ticket, Handle*) = 0;
    virtual bool exists(Handle) = 0;
    virtual void remove(Handle) = 0;
    virtual int promptAdd(const Spot&, Handle object, const Pos& at) = 0;
    virtual bool promptValid(int) = 0;
    virtual bool promptPressed(int) = 0;
    virtual bool promptHeld(int) = 0;
    virtual bool promptHoldDone(int) = 0;
    virtual void promptRing(int, float) = 0;
    virtual void promptRemove(int) = 0;
    virtual int owned(const std::vector<uint32_t>&) = 0;

    virtual bool nails(uint32_t) { return false; }
    virtual void give(const std::vector<uint32_t>&) = 0;
    virtual void log(const std::string&) = 0;
    virtual void say(const std::string&) = 0;
    virtual void added(const Spot&, bool worn, const std::string& words) = 0;

    virtual const char* disturbed(bool first) = 0;
    virtual void hold(bool on) = 0;
    virtual float facing() = 0;
    virtual void face(float heading) = 0;
    virtual bool animAny() = 0;
    virtual bool animOn(uint32_t) = 0;
    virtual void animStart(uint32_t) = 0;
    virtual void animStop(bool fast) = 0;
    virtual bool camOn(const Pos& eye, const Pos& target, int easeMs) = 0;
    virtual void camOff(int easeMs) = 0;
    virtual void camGone() = 0;

    virtual void moveLoad(uint32_t) = 0;
    virtual void movePlace(const Pos& feet, float turn, const float shift[3]) = 0;
    virtual void moveFrame() = 0;
    virtual float moveSeconds(uint32_t) = 0;
    virtual bool animRunning(uint32_t) = 0;
    virtual Pos moveEye(uint32_t move) = 0;
    virtual bool frontFree(uint32_t move, const Spot& s, const Pos& feet, float turn) = 0;
    virtual float clear(const Pos& from, const Pos& to) = 0;
    virtual void fade(bool dark, int ms) = 0;
    virtual bool dark() = 0;
    virtual bool light() = 0;
    virtual bool visible() = 0;
    virtual void show() = 0;
    virtual std::string see() = 0;

    virtual void wearLoad(const std::vector<uint32_t>&, uint32_t outfit) = 0;
    virtual bool wear(const std::vector<uint32_t>&, uint32_t outfit) = 0;
    virtual bool wearing() = 0;
    virtual bool worn() = 0;
    virtual void wearStop() = 0;

    virtual bool box(const Spot&, Box*) = 0;
    virtual int pin(const Spot&) = 0;
    virtual bool pinned(int, const Spot&, Handle*) = 0;
    virtual void unpin(int) = 0;
    virtual bool search(const Spot&, Handle*) = 0;
    virtual bool glow(Handle, const Look&, bool on) = 0;
    virtual bool menu() = 0;

    virtual const char* speechBusy() = 0;
    virtual bool speak(const Line&) = 0;
    virtual bool talking() { return false; }
    virtual void hush() {}
    virtual bool speaking() { return false; }
    virtual void play(const Sound&) = 0;
};

constexpr uint32_t kStoreSecond = 0x0CEBE815;
struct Settings {
    float makeWithin = 120, removeBeyond = 150;
    float notOnPlayer = 2;
    float loadWithin = 10;
    float speakWithin = 8, speakAgainBeyond = 40;
    uint64_t speakAgainMs = 5 * 60 * 1000;
    uint64_t quietAfterMs = 4000;
    uint64_t lineLastsMs = 8000;
    uint64_t closeAgainMs = 10 * 60 * 1000;
    uint64_t closeAfterMs = 6000;
    int most = 4;
    int tries = 3;
    bool ignoreOwned = false;
    bool report = true;
    float glowWithin = 12;
    bool glows = false;
    Look look;
    bool tryCamera = true;
    int fadeMs = 0, darkMs = 900;
    bool wearButton = false;
    int holdMs = 0;
    int mostDark = 1200;
    bool tryFade = false;
};

class Runner {
public:
    explicit Runner(Game& game) : g(game) {}
    ~Runner() = default;
    Runner(const Runner&) = delete;
    Runner& operator=(const Runner&) = delete;
    void set(std::vector<Spot> list, const Settings& s);
    void clear() { set({}, st); }
    void forgetTaken() { taken.clear(); }
    void setLook(bool on, const Look& l) { st.glows = on, st.look = l, nextCheck = 0; }

    bool tryOut(uint32_t anim, const std::string& name);
    void frame();
    bool idle() const { return items.empty() && leaving.empty() && !prompt && take.phase == Phase::None && !lastAnimUntil; }
    bool taking() const { return take.phase != Phase::None; }
    size_t size() const { return items.size(); }
    const char* stoppedBy() const { return stop; }
    int who() const { return p.who; }
    int alive() const;
    std::vector<Handle> handles() const;
    int promptId() const { return prompt; }
    std::vector<Handle> lit() const;
    std::vector<int> pins() const;

private:
    enum class Obj { None, Making, Up, Leaving };
    struct Item {
        Spot s;
        Obj obj = Obj::None;
        uint32_t ticket = 0;
        Handle h;
        int fails = 0, own = -1;
        uint64_t ownAt = 0;
        float d = 0;
        Handle map;
        int pin = 0, looked = 0, face = -1;
        uint64_t lookAt = 0;
        uint64_t pinAt = 0;
        bool lit = false, boxAsked = false, wrongSide = false;
        Handle litOn;
        Look litAs;
        Box box;
        struct Said { bool done = false; uint64_t at = 0; int refused = 0; std::string waits; } said[2];
    };

    enum class Phase { None, Turn, Start, Play, Out, Verify, Dim, DimOut, Dark };
    struct Take {
        Phase phase = Phase::None;
        Spot s;
        bool tryOut = false, held = false, cam = false, anim = false, gone = false, early = false, wasVisible = false, shown = false;
        int who = -1, before = 0;
        uint32_t scenario = 0;
        float target = 0;
        Pos stand;
        Pos from;
        uint64_t began = 0, phaseAt = 0, limit = 0, last = 0, notOn = 0, camBackAt = 0, turnAt = 0, watchAt = 0;
        std::string name, words;
        Box box;
        int fade = 0;
        bool dark = false;
        bool equip = false, equipAsked = false;
        uint64_t lightAt = 0;
    };
    Game& g;
    Settings st;
    std::vector<Item> items, leaving;
    std::set<std::string> taken;
    Player p;
    const char* stop = nullptr;
    int lastWho = -1;
    uint64_t nextCheck = 0;
    int prompt = 0;
    uint64_t downAt = 0;
    bool wasUp = false, pressSeen = false;
    size_t promptItem = 0;
    float promptUp = 0;
    Take take;
    Line tried[2], heard[2];
    uint64_t lineAt = 0, talkAt = 0, hushedAt = 0, nextListen = 0;
    uint64_t cutAsked = 0, cutFrom = 0, spokeAt = 0, closeAt[2] = {};
    int cutMs = 0;
    Line closeSaid[2];
    bool ownIsTalk = false;
    uint32_t lastAnim = 0;
    uint64_t lastAnimUntil = 0;
    struct Cost { uint64_t n = 0, sum = 0, worst = 0; void add(uint64_t v); } checks, frames, takes;
    uint64_t nextReport = 0;
    int made = 0, removed = 0, gone = 0;

    void check();
    void objects(Item&);
    void letGo(Item&, const char* why);
    void askOwned(uint64_t now);
    int ownedOf(const Item&, std::string* missing);
    void choosePrompt();
    void loadAhead(bool allowed);
    void dropPrompt(const char* why);
    void buttons(uint64_t now);
    void pressed(bool equip);
    bool begin(const Spot& s, const Box& box, uint32_t anim, bool tryOut, const std::string& name, bool equip = false);
    void camera(const Pos& feet);
    void leave(uint64_t now, const char* what);
    void watch(uint64_t now);
    void sight();
    void glow(Item&, uint64_t now, bool menu);
    void dark(Item&, const char* why);
    void release(Item&, const char* why);
    const Box& boxOf(Item&);
    Anchor anchorOf(Item&);
    bool onSide(Item&, const Pos& feet, bool keep, float* off = nullptr);
    void takeFrame(uint64_t now);
    void next(Phase, uint64_t now, const char* what);
    void giveBack();
    void endTake(const std::string& why);
    void verify(uint64_t now);
    void darkFrame(uint64_t now);
    void lightUp();
    void speech(uint64_t now);
    void giveWay(uint64_t now);
    void cutLine(uint64_t now);
    void speechClose(uint64_t now);
    void spoke(const Line&, uint64_t now);
    const Line& nextLine(const std::vector<Line>&) const;
    void report(uint64_t now);
    int total(const Item& i) const { return int(i.s.pieces[p.who].size()); }
    bool takenNow(const Item&) const;
    bool ownedNow(const Item& i) const { return !st.ignoreOwned && i.own >= total(i); }
    bool forPlayer(const Item& i) const { return p.who >= 0 && total(i) > 0; }
    bool offered(const Item&) const;
    bool wantObject(const Item&) const;
    bool wantPrompt(const Item&) const;
};

struct File {
    std::vector<Spot> spots;
    bool ignoreOwned = true, holdControl = true;
    std::string ignoreStates;
    std::map<int, Look> looks;
    int glow = 1;
    float glowDistance = 12;
    bool tryCamera = true, tryFade = false;
    bool blockMelee = true;
    bool glowCover = true;
    bool openLocker = true;
    bool gameScene = false;
    float fade = 0.4f, dark = 0.9f;
    std::string popup;
    std::string popupWorn;
    float popupSeconds = 7.5f;
    float hold = 0.6f;
    std::string holdWords = "Take and Wear";
    uint32_t holdDefinition = kStoreSecond;
    bool promptFlags = false;
    std::vector<std::string> bad, unplaced;
};
File parse(const std::string& text);

std::string moved(const std::string& text, const std::string& id, const Pos& at, float heading);

std::string withValue(const std::string& text, const std::string& key, const std::string& value);

}
