// World outfits (Wardrobe Studio, Immersive version): the props, prompts, sounds and wardrobe calls of a spot. All rights reserved.
#include "game.h"
#include "locker_scene.h"
#include "native_popup.h"
#include "outfit_wear.h"

#include <share.h>

#include <algorithm>
#include <cmath>
#include <map>

namespace game {
std::wstring g_dir;
bool (*g_menuOpen)() = nullptr;
namespace {
using spots::Handle;
using spots::Make;
using spots::Pos;

Entity ent(Handle h) { Entity e; e.a = h.a, e.b = h.b; return e; }
Vector3 v3(float x, float y, float z) { Vector3 v{}; v.x = x, v.y = y, v.z = z; return v; }
uint64_t ptr(void* p) { return reinterpret_cast<uint64_t>(p); }
Ped me() { return PLAYER::PLAYER_PED_ID(); }

struct State { const char* name; uint64_t native; };
constexpr State kStates[] = {
    {"first loading screen", 0x24BA3073F323F757ull},
    {"loading screen", 0x6F9A64F38E2B40A7ull},
    {"faded out", 0x20D007B80AB8D37Full},
    {"fading out", 0x184772FFFD0C6410ull},
    {"fading in", 0x005D10DBF313339Cull},
    {"character switch", 0xAD6886E212DF34E0ull},
    {"cutscene", 0x5729033625EDA6F2ull},
};
std::string g_ignored;
bool g_gameScene = false, g_openLocker = true, g_glowCover = true, g_blockMelee = true;
bool ignored(const char* name) { return g_ignored.find(name) != std::string::npos; }

constexpr uint64_t kModelValid = 0xF848F103C6D37271ull, kRequestModel = 0x9DB903CF05D701C5ull, kModelLoaded = 0x622A2E49ED7C4747ull,
                   kModelRelease = 0xD742B065B5269106ull, kModelBox = 0x2FAB58182347222Aull, kFreeze = 0x294E68AB82610485ull;
constexpr int kLoadMs = 6000;
struct MBox { Vector3 mn, mx; };
std::map<uint64_t, MBox> g_boxes;

struct Job { Make state = Make::Running; Handle h; };
std::map<uint32_t, Job> g_jobs;
uint32_t g_ticket = 0;

Make makeObject(const spots::Spot& s, Handle* out) {
    const double t0 = util::now();
    if (!vh::invoke<bool>(kModelValid, s.key)) {
        util::log("%s (0x%016llX): the game does not know this model", s.model.c_str(), (unsigned long long)s.key);
        return Make::Refused;
    }
    bool loaded = false;
    for (int waited = 0; waited < kLoadMs && !loaded; waited += 50) {
        vh::invoke<void>(kRequestModel, s.key, FALSE);
        loaded = vh::invoke<bool>(kModelLoaded, s.key);
        if (!loaded) WAIT(50);
    }
    if (!loaded) {
        vh::invoke<void>(kModelRelease, s.key);
        util::log("%s: not loaded after %d ms", s.model.c_str(), kLoadMs);
        return Make::Refused;
    }
    alignas(16) Vector3 mn{}, mx{};
    vh::invoke<void>(kModelBox, s.key, ptr(&mn), ptr(&mx));
    g_boxes[s.key] = {mn, mx};
    if (const char* why = get().stopped()) {
        vh::invoke<void>(kModelRelease, s.key);
        util::log("%s: loaded but not made, %s", s.model.c_str(), why);
        return Make::Stopped;
    }
    const Vector3 pos = v3(s.at.x, s.at.y, s.at.z - mn.z);
    Object e;
    std::string why;
    const bool ok = vspawn::object(s.key, pos, &e, &why);
    vh::invoke<void>(kModelRelease, s.key);
    if (!ok) {
        util::log("%s: not made: %s", s.model.c_str(), why.c_str());
        return why.rfind("not done", 0) == 0 ? Make::Lost : Make::Refused;
    }
    ENTITY::SET_ENTITY_AS_MISSION_ENTITY(e, TRUE, TRUE);
    ENTITY::SET_ENTITY_COORDS_NO_OFFSET(e, pos, FALSE, FALSE, FALSE, -1.0f);
    ENTITY::SET_ENTITY_HEADING(e, s.heading);
    vh::invoke<void>(kFreeze, e, TRUE);
    const Vector3 c = ENTITY::GET_ENTITY_COORDS(e, FALSE);
    util::log("%s: made in %.0f ms at %.2f %.2f %.2f (asked %.2f %.2f %.2f), box %.2f x %.2f x %.2f, heading %.2f, belongs to this script %d",
              s.model.c_str(), (util::now() - t0) * 1000.0, c.x, c.y, c.z, pos.x, pos.y, pos.z, mx.x - mn.x, mx.y - mn.y, mx.z - mn.z,
              ENTITY::GET_ENTITY_HEADING(e), int(ENTITY::DOES_ENTITY_BELONG_TO_THIS_SCRIPT(e) != FALSE));
    out->a = e.a, out->b = e.b;
    return Make::Done;
}

std::vector<Handle> g_removing;
bool same(const Handle& x, const Handle& y) { return x.a == y.a && x.b == y.b; }
bool there(Handle h) { return h.valid() && ENTITY::DOES_ENTITY_EXIST(ent(h)); }

void removeObject(Handle h) {
    const Entity e = ent(h);
    for (int frame = 0; frame < 60 && there(h); ++frame) {
        ENTITY::SET_ENTITY_AS_MISSION_ENTITY(e, TRUE, TRUE);
        Entity ref = e;
        OBJECT::DELETE_OBJECT(reinterpret_cast<Any>(&ref));
        if (there(h)) {
            ref = e;
            ENTITY::DELETE_ENTITY(reinterpret_cast<Any>(&ref));
        }
        if (there(h)) WAIT(0);
    }
    if (there(h)) util::log("delete: still there after 60 frames, tried again at the next check");
}
void removed(Handle h) {
    g_removing.erase(std::remove_if(g_removing.begin(), g_removing.end(), [h](const Handle& r) { return same(r, h); }), g_removing.end());
}

constexpr uint64_t INV_ID_FROM_PED = 0x5C09919CEC2DCB5Dull, INV_COUNT_ITEMID = 0x0368842118780FA2ull, INV_ADD_BY_GUID = 0x89A26B655BE4EE2Cull,
                   INV_ROOT_GUID = 0x3A4F8A203A40DC55ull, INV_GUID_FROM_ITEMID = 0xE7A37576779202C1ull,
                   INV_FIND_GUID_AT_SLOT = 0x1CBF7518D855D957ull, ITEM_PATHSET = 0xCEE738C70BBAD317ull,
                   ITEM_FITS_COUNT = 0x403064B9D68F2E29ull, ITEM_FITS_INFO = 0x9312AD9E88DEF3EBull, ITEM_INFO = 0x4023EC4D016F5443ull;
constexpr uint64_t kRequestType = 0xD21B3990DF027728ull;
constexpr uint32_t kDefault = 0xE4DF46D5u, kPurchase = 0xB17844B4u, kWardrobe = 0x350BCC77u, kSlotWardrobe = 0x3DABBFA7u, kSlotShared = 0x1B69504Du;
constexpr uint32_t kWardrobeSlots[] = {0x7B3AF719, 0x025DD593, 0x022BD537, 0x85FC2386, 0xF3C4B861, 0x2D09B655, 0xA037E99F, 0x106D71BA, 0x74B680FB,
                                       0x3EDC3C10, 0x01ADD2EE, 0x75EB6957, 0x0C065C44, 0xA94CDCC3, 0x9FD13851, 0x671DF70D, 0x259C49AF};
struct alignas(16) Guid { uint64_t a = 0, b = 0; bool null() const { return !a && !b; } };

int32_t inventory() {
    const Ped p = me();
    const int32_t inv = p.valid() ? vh::invoke<int32_t>(INV_ID_FROM_PED, p) : 0;
    return inv == -1 ? 0 : inv;
}
int32_t count(int32_t inv, uint32_t item) {
    const int32_t a = vh::invoke<int32_t>(INV_COUNT_ITEMID, uint64_t(int64_t(inv)), uint64_t(item), uint64_t(0));
    return a > 0 ? a : vh::invoke<int32_t>(INV_COUNT_ITEMID, uint64_t(int64_t(inv)), uint64_t(item), uint64_t(1));
}
Guid wardrobe(int32_t inv) {
    Guid g, root, old;
    if (vh::invoke<bool>(INV_FIND_GUID_AT_SLOT, uint64_t(int64_t(inv)), uint64_t(4), ptr(&g)) && !g.null()) return g;
    vh::invoke<void>(INV_ROOT_GUID, uint64_t(int64_t(inv)), ptr(&root));
    vh::invoke<bool>(INV_GUID_FROM_ITEMID, uint64_t(int64_t(inv)), ptr(&root), uint64_t(kWardrobe), uint64_t(kSlotWardrobe), ptr(&old));
    return old;
}
uint32_t slotFor(uint32_t item) {
    alignas(16) uint8_t info[0x40] = {};
    if (!vh::invoke<bool>(ITEM_INFO, uint64_t(item), ptr(info), uint64_t(0))) return 0;
    uint32_t cls;
    memcpy(&cls, info + 4, 4);
    const int n = cls ? vh::invoke<int32_t>(ITEM_FITS_COUNT, uint64_t(cls), uint64_t(0)) : 0;
    uint32_t own = 0;
    for (int i = 0; i < n && i < 16; i++) {
        alignas(16) uint64_t out[16] = {};
        if (!vh::invoke<bool>(ITEM_FITS_INFO, uint64_t(cls), uint64_t(i), ptr(out), uint64_t(0))) continue;
        const uint32_t slot = uint32_t(out[0]);
        for (uint32_t k : kWardrobeSlots)
            if (k == slot) return slot;
        if (!own && slot != kSlotShared) own = slot;
    }
    return own;
}
uint64_t callAdd(int32_t inv, uint8_t* request, bool* faulted) {
    __try {
        return vh::invoke<uint64_t>(INV_ADD_BY_GUID, uint64_t(int64_t(inv)), ptr(request));
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        *faulted = true;
        return 0;
    }
}

constexpr uint64_t kPlayerId = 0x726FFB7950D1EB82ull, kTakeControl = 0xD9EE36D7A7D55161ull, kGiveControl = 0xCCFB5B184D9361EAull,
                   kNoControlRequests = 0xE77C20FCE7C8AA9Full;

constexpr int kControlSlots[] = {0, 2};
constexpr uint32_t kControlTag = 0x22AA3641u, kScriptedCamera = 0x019286A9u;
struct Held {
    int player = 0;
    int cam = -1;
    uint32_t anim = 0;
    Ped ped{};
    bool black = false;
} g_held;

constexpr uint64_t kFadeOut = 0xF9D89F596FC8A650ull, kFadeBack = 0x4CEEDCC24AA10604ull, kIsDark = 0x20D007B80AB8D37Full, kIsLight = 0x0430B50DC8065BD9ull;
constexpr uint32_t kFadeName = 0x5B7C10D3u;
bool g_fading = false;
uint64_t g_fadeBackAt = 0;
bool g_holdControl = true;
std::string g_popup, g_popupWorn, g_promptWords;
uint32_t g_holdDefinition = 0;
bool g_promptFlags = false;
constexpr uint64_t kPromptText = 0xDA932CAEE92F54FBull, kPromptInput = 0x53D9A003883D029Eull, kPromptRing = 0x45D685814FA02FECull;
bool promptWords(int id, const char* words) {
    const uint64_t text = nativeText(words);
    if (!text) return false;
    __try {
        vh::invoke<void>(kPromptText, id, text);
        return true;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return false;
    }
}
float g_popupSeconds = 7.5f;

bool speakCall(Ped ped, void* block, bool* said) {
    __try {
        *said = AUDIO::PLAY_PED_AMBIENT_SPEECH_NATIVE(ped, reinterpret_cast<Any>(block)) != FALSE;
        return true;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return false;
    }
}
constexpr uint64_t kSoundSet = 0x75974C32670BA685ull, kSoundMake = 0xEA8BDD2E7DA931BAull, kSoundPlay = 0x8EC3AB43B3C128B2ull;
struct SoundCall {
    int set = -1, sound = -1;
    const char* step = "set";
};
bool soundCall(const spots::Sound& s, void* make, void* play, SoundCall* c) {
    __try {
        c->set = vh::invoke<int>(kSoundSet, s.set, false);
        if (c->set < 0) return true;
        c->step = "sound";
        c->sound = vh::invoke<int>(kSoundMake, c->set, s.sound, ptr(make));
        if (c->sound < 0) return true;
        c->step = "play";
        vh::invoke<void>(kSoundPlay, c->sound, ptr(play));
        c->step = "played";
        return true;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return false;
    }
}

constexpr uint64_t kPin = 0x75B661AD90CF97DAull, kPinned = 0x6AB078F6E00BBE28ull, kPinnedEntity = 0x447C2625B8CA1D5Bull, kUnpin = 0xC812A8A62D46387Aull,
                   kEntityModel = 0x6DEF2C9A2589560Cull, kRayResult = 0xAEF704E212175383ull, kClosest = 0xB6C9BC961EBC05DDull,
                   kPickupLight = 0x2142081B5B71B7FEull, kHighlight = 0xD770CEF9B796C4AFull, kShouldGlow = 0x444E2D56C3138C38ull;
constexpr int kPinFlags = 11;
uint64_t modelOf(Entity e) { return vh::invoke<uint64_t>(kEntityModel, e); }
bool glowCall(Entity e, const Vector3& c, bool mark, BOOL on) {
    __try {
        if (mark) {
            vh::invoke<void>(kShouldGlow, e, on);
        } else {
            vh::invoke<void>(kPickupLight, e, on);
            vh::invoke<void>(kHighlight, e, on, c);
        }
        return true;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return false;
    }
}
struct Ray { bool hit = false; Vector3 at{}; Entity e{}; };
Ray ray(const Vector3& from, const Vector3& to) {
    Ray r;
    const int h = SHAPETEST::START_EXPENSIVE_SYNCHRONOUS_SHAPE_TEST_LOS_PROBE(from, to, -1, me(), 7);
    alignas(16) uint64_t hit[2] = {}, end[2] = {}, normal[2] = {}, who[2] = {};
    const uint32_t st = vh::invoke<uint32_t>(kRayResult, h, hit, end, normal, who, FALSE);
    if (st != 2 || !(hit[0] & 0xFF)) return r;
    float p[4];
    memcpy(p, end, sizeof p);
    r.hit = std::isfinite(p[0] + p[1] + p[2]), r.at = v3(p[0], p[1], p[2]), r.e.a = who[0], r.e.b = who[1];
    return r;
}
void camEnd() {
    if (g_held.cam >= 0 && CAM::DOES_CAM_EXIST(g_held.cam)) {
        CAM::SET_CAM_ACTIVE(g_held.cam, FALSE);
        CAM::DESTROY_CAM(g_held.cam, FALSE);
    }
    g_held.cam = -1;
}

constexpr uint64_t kRegister = 0x80354D9FD1E3C19Full, kUnregister = 0x00F6E2618E1D85F7ull, kGrant = 0x1E2183CFA8476A5Bull,
                   kCompleted = 0xBBCAC00C33D6CC3Cull, kPromptLabel = 0x6377BDA09140EF83ull,
                   kPromptValid = 0xBF3072E0CFFAE89Eull;
constexpr uint32_t kPressDefinition = 0x86466347u, kTakeOutfit = 0x9BC56C37u;

struct Natives final : spots::Game {
    bool wasPressed = false;

    uint64_t ms() override { return GetTickCount64(); }
    uint64_t us() override { return uint64_t(util::now() * 1e6); }

    const char* stopped() override {
        if (g_fading && !g_held.black && (vh::invoke<bool>(kIsLight) || GetTickCount64() > g_fadeBackAt)) g_fading = false;
        for (const State& s : kStates)
            if (!ignored(s.name) && !(g_fading && !strncmp(s.name, "fad", 3)) && vh::invoke<bool>(s.native)) return s.name;
        const Ped p = me();
        if (!p.valid()) return "no player yet";
        return !ignored("dead") && ENTITY::IS_ENTITY_DEAD(p) ? "dead" : nullptr;
    }
    bool player(spots::Player* out) override {
        const Ped p = me();
        if (!p.valid()) return false;
        const Vector3 c = ENTITY::GET_ENTITY_COORDS(p, FALSE);
        out->at = {c.x, c.y, c.z - 1.f};
        out->who = -1;
        constexpr uint32_t ids[2] = {0x072B3FF4u, 0xD058819Fu};
        for (int i = 0; i < 2; ++i) {
            const Entity character = PERSCHAR::VI_GET_PERSISTENT_CHARACTER(ids[i]);
            if (character.valid() && PERSCHAR::_GET_PERSCHAR_PED_INDEX(character) == p) out->who = i;
        }
        out->onFoot = !PED::IS_PED_IN_ANY_VEHICLE(p, FALSE, FALSE, TRUE);
        return true;
    }

    uint32_t startMake(const spots::Spot& s) override {
        const uint32_t ticket = ++g_ticket;
        g_jobs[ticket] = {};
        const bool ok = jobs::post(s.model.c_str(), [ticket, s] {
            Handle h;
            const Make r = makeObject(s, &h);
            g_jobs[ticket].h = h, g_jobs[ticket].state = r;
        });
        if (!ok) g_jobs.erase(ticket);
        return ok ? ticket : 0;
    }
    Make madeYet(uint32_t ticket, Handle* h) override {
        const auto it = g_jobs.find(ticket);
        if (it == g_jobs.end()) return Make::Refused;
        const Job j = it->second;
        if (j.state == Make::Running) return j.state;
        g_jobs.erase(it);
        *h = j.h;
        return j.state;
    }
    bool exists(Handle h) override { return there(h); }
    void remove(Handle h) override {
        for (const Handle& r : g_removing)
            if (same(r, h)) return;
        g_removing.push_back(h);
        if (!jobs::post("remove", [h] { removeObject(h), removed(h); })) removed(h);
    }

    struct { int group = 0, tap = 0, hold = 0; } two;
    int tapOf(int id) const { return two.group && id == two.group ? two.tap : id; }
    int addTwo(const spots::Spot& s, Handle object, const Vector3& at, const Vector3& off) {
        constexpr uint64_t group_ = 0x4C941FA2C85614FEull, option = 0xA484B343073ABC02ull, order = 0xD4F9C2B334B25C21ull,
                           grantGroup = 0x2BE0C75F0255927Cull, groupFlag = 0xCD4EDA6803090AFBull, optionFlag = 0x48226A6B6C29437Cull;
        two = {};
        const int group = vh::invoke<int>(group_, 0xAF7C55A7u, at, object.valid() ? ent(object) : Entity{}, off, TRUE, FALSE, 0, FALSE, FALSE);
        if (!group) return 0;
        const int tap = vh::invoke<int>(option, group, kPressDefinition), hold = tap ? vh::invoke<int>(option, group, g_holdDefinition) : 0;
        const bool words = hold && promptWords(hold, g_promptWords.c_str());
        util::log("prompt %d: two lines, tap %d, hold %d (%08X), words %d", group, tap, hold, g_holdDefinition, int(words));
        if (!words) return vh::invoke<void>(kUnregisterGroup, group), 0;
        vh::invoke<void>(kPromptLabel, tap, s.label ? s.label : kTakeOutfit);
        if (g_promptFlags) for (const uint32_t x : {0x82F0455Fu, 0xE84184D0u}) vh::invoke<void>(groupFlag, group, x);
        int k = 5;
        for (const int id : {tap, hold}) {
            vh::invoke<void>(order, id, k++);
            if (g_promptFlags) for (const uint32_t x : {0x06AA2329u, 0x832C49A4u, 0x9B0BE938u, 0x60AEF3C0u, 0x7DB295D0u, 0x7943B5FCu}) vh::invoke<void>(optionFlag, id, x);
            vh::invoke<void>(kGrant, id);
        }
        vh::invoke<void>(grantGroup, group);
        two.group = group, two.tap = tap, two.hold = hold;
        return group;
    }
    static constexpr uint64_t kUnregisterGroup = 0xD00BBC05BA38C563ull, kGroupValid = 0x930F936E10AE013Eull;
    int promptAdd(const spots::Spot& s, Handle object, const Pos& at) override {
        wasPressed = wasHeld = false, input = 0, inputAsked = false, two = {};
        int id = 0;
        if (!g_promptWords.empty()) {
            Vector3 off{};
            if (object.valid()) {
                const MBox b = g_boxes[s.key];
                off = v3((b.mn.x + b.mx.x) / 2, (b.mn.y + b.mx.y) / 2, b.mn.z + std::clamp((b.mx.z - b.mn.z) / 2, 0.2f, 1.1f));
            }
            id = addTwo(s, object, object.valid() ? Vector3{} : v3(at.x, at.y, at.z), off);
            if (id) return id;
            util::log("prompt: the two lines were NOT made, one line instead");
        }
        if (object.valid()) {
            const MBox b = g_boxes[s.key];
            const float tall = b.mx.z - b.mn.z;
            const Vector3 off = v3((b.mn.x + b.mx.x) / 2, (b.mn.y + b.mx.y) / 2, b.mn.z + std::clamp(tall / 2, 0.2f, 1.1f));
            id = vh::invoke<int>(kRegister, kPressDefinition, Vector3{}, ent(object), off, TRUE, FALSE, 0, FALSE);
        } else {
            id = vh::invoke<int>(kRegister, kPressDefinition, v3(at.x, at.y, at.z), Entity{}, Vector3{}, FALSE, FALSE, 0, FALSE);
        }
        if (!id) return 0;
        vh::invoke<void>(kPromptLabel, id, s.label ? s.label : kTakeOutfit);
        vh::invoke<void>(kGrant, id);
        return id;
    }
    bool promptValid(int id) override { return vh::invoke<bool>(kPromptValid, id) || vh::invoke<bool>(kGroupValid, id); }
    bool promptPressed(int id) override {
        const bool now = vh::invoke<bool>(kCompleted, tapOf(id)), hit = now && !wasPressed;
        wasPressed = now;
        return hit;
    }
    uint32_t input = 0;
    bool inputAsked = false, wasDown = false, wasHeld = false;
    bool promptHeld(int id) override {
        if (!input) input = vh::invoke<uint32_t>(kPromptInput, tapOf(id));
        if (input && !inputAsked) inputAsked = true, util::log("prompt %d: its input is %08X", id, input);
        const bool down = input ? PAD::IS_CONTROL_PRESSED(0, input) != FALSE : ourWindow() && (GetAsyncKeyState('E') & 0x8000);
        if (down != wasDown) util::log("prompt %d: button %s%s, done %d", id, down ? "down" : "up", input ? "" : " (E key, the game names no input)", int(vh::invoke<bool>(kCompleted, tapOf(id))));
        return wasDown = down;
    }
    static bool ourWindow() {
        DWORD pid = 0;
        GetWindowThreadProcessId(GetForegroundWindow(), &pid);
        return pid == GetCurrentProcessId();
    }

    void noPunch() {
        constexpr uint32_t kMelee[] = {0xB2F377E8, 0x215BD5F2, 0x72C288E6, 0x2277FAE9, 0xADEAF48C};
        if (!g_blockMelee || vh::invoke<bool>(0xE152AEA6B1DF64D3ull, me())) return;
        for (const uint32_t c : kMelee)
            for (const int pad : {0, 2}) PAD::DISABLE_CONTROL_ACTION(pad, c, FALSE);
    }
    bool promptHoldDone(int id) override {
        if (g_holdDefinition == spots::kStoreSecond) noPunch();
        if (!two.group || id != two.group) return false;
        const bool now = vh::invoke<bool>(kCompleted, two.hold), hit = now && !wasHeld;
        return wasHeld = now, hit;
    }
    void promptRing(int id, float part) override { if (id != two.group && vh::invoke<bool>(kPromptValid, id)) vh::invoke<void>(kPromptRing, id, part); }
    bool wearOn = false, wearOk = false;
    void wearLoad(const std::vector<uint32_t>& v, uint32_t outfit) override { wearPreload(me(), v, outfit); }
    bool wear(const std::vector<uint32_t>& v, uint32_t outfit) override {
        wearOk = false, wearOn = wearBegin(me(), v, outfit);
        util::log("wear: outfit %08X, %d pieces, %s: %s", outfit, int(v.size()), wearOn ? "begun" : "NOT begun", wearStep());
        return wearOn;
    }
    bool wearing() override {
        if (!wearOn) return false;
        const WearState s = wearUpdate();
        if (s == WearState::Loading || s == WearState::Dressing) return true;
        wearOn = false, wearOk = s == WearState::Done;
        util::log("wear: %s, stored %d: %s", wearOk ? "done" : "FAILED", int(wearStored()), wearStep());
        return false;
    }
    bool worn() override { return wearOk; }
    void wearStop() override {
        if (wearOn) util::log("wear: given up at \"%s\"", wearStep()), wearAbort();
        wearOn = false;
    }
    void promptRemove(int id) override {
        vh::invoke<void>(vh::invoke<bool>(kGroupValid, id) ? kUnregisterGroup : kUnregister, id);
        if (id == two.group) two = {};
    }

    int owned(const std::vector<uint32_t>& pieces) override {
        const int32_t inv = inventory();
        if (!inv) return -1;
        int n = 0;
        for (uint32_t item : pieces) n += count(inv, item) > 0;
        return n;
    }
    bool nails(uint32_t item) override {
        alignas(16) uint8_t info[0x40] = {};
        if (!vh::invoke<bool>(ITEM_INFO, uint64_t(item), ptr(info), uint64_t(0))) return false;
        uint32_t cls;
        memcpy(&cls, info + 4, 4);
        return cls == 0x2610E645u || cls == 0x33F2E126u || cls == 0xAE8A68C5u;
    }
    void give(const std::vector<uint32_t>& pieces) override {
        const int32_t inv = inventory();
        const Guid parent = inv ? wardrobe(inv) : Guid{};
        if (parent.null()) return util::log("add: no wardrobe in this inventory (%d)", inv);
        for (uint32_t item : pieces) {
            if (count(inv, item) > 0) { util::log("add %08X: owned already", item); continue; }
            const uint32_t slot = slotFor(item);
            if (!slot) { util::log("add %08X: NOT added, the game's item list has no slot for it", item); continue; }
            const int32_t pathset = vh::invoke<int32_t>(ITEM_PATHSET, uint64_t(item), uint64_t(kDefault), uint64_t(0));
            alignas(16) static uint8_t type[0x40], request[0x60];
            memset(type, 0, sizeof type), memset(request, 0, sizeof request);
            memcpy(type + 0x10, &kRequestType, 8);
            const uint64_t t = ptr(type);
            const int32_t qty = 1;
            memcpy(request + 0x00, &t, 8);
            memcpy(request + 0x08, &kPurchase, 4);
            memcpy(request + 0x10, &kWardrobe, 4);
            memcpy(request + 0x24, &item, 4);
            memcpy(request + 0x28, &qty, 4);
            memcpy(request + 0x2C, &parent, 16);
            memcpy(request + 0x3C, &slot, 4);
            memcpy(request + 0x40, &pathset, 4);
            bool faulted = false;
            const uint64_t r = callAdd(inv, request, &faulted);
            util::log("add %08X: slot %08X, answer %llX%s", item, slot, (unsigned long long)r, faulted ? ", FAULT" : "");
            if (faulted) return;
        }
    }

    int health = 0;
    const char* disturbed(bool first) override {
        const Ped p = me();
        if (!p.valid()) return "no player";
        const int now = ENTITY::GET_ENTITY_HEALTH(p), was = health;
        health = now;
        if (!first && now < was) return "you were hurt";
        if (PED::IS_PED_RAGDOLL(p)) return "you fell";
        if (PLAYER::GET_PLAYER_WANTED_LEVEL(p) > 0) return "you are wanted";
        if (PLAYER::IS_PLAYER_BEING_ARRESTED(p, TRUE)) return "you are being arrested";
        return g_menuOpen && g_menuOpen() ? "a menu is open" : nullptr;
    }
    void hold(bool on) override {
        if (!on) {
            if (!g_held.player) return;
            for (const int slot : kControlSlots) vh::invoke<void>(kGiveControl, g_held.player, slot, kControlTag);
            g_held.player = 0;
            return util::log("control: given back");
        }
        if (!g_holdControl) return util::log("control: not taken, hold_control = 0");
        if (vh::invoke<int>(kNoControlRequests)) return util::log("control: not taken, the game holds it itself");
        const int id = int(vh::invoke<uint32_t>(kPlayerId));
        if (!id) return util::log("control: not taken, no player id");
        g_held.player = id;
        for (const int slot : kControlSlots) vh::invoke<void>(kTakeControl, id, slot, kControlTag);
        util::log("control: taken, slots 0 and 2 (player id %d)", id);
    }
    float facing() override { return ENTITY::GET_ENTITY_HEADING(me()); }
    void face(float heading) override { ENTITY::SET_ENTITY_HEADING(me(), heading); }
    bool animAny() override {
        const bool in = PED::IS_PED_USING_ANY_SCENARIO(me(), FALSE) != FALSE;
        if (moving()) return true;
        if (!in) g_held.anim = 0;
        return in;
    }
    bool animOn(uint32_t h) override {
        if (spots::isMove(h)) return g_held.anim == h && moving();
        return PED::IS_PED_USING_SCENARIO_HASH(me(), h) && !TASK::IS_PED_EXITING_SCENARIO(me(), FALSE);
    }

    Pos moveFeet;
    float moveTurn = 0;
    locker_scene::Shift moveShift;
    static bool moving() { return moveState.phase == locker_scene::Phase::Loading || moveState.phase == locker_scene::Phase::Playing; }
    static inline locker_scene::State moveState;
    static locker_scene::Move& moveAt(uint32_t h) {
        static locker_scene::Move t[2 * spots::kMoves];
        locker_scene::Move& m = t[h - 1];
        if (!m.name) m = locker_scene::moveFor(locker_scene::Kind(spots::moveOf(h))), m.camera = spots::ownPicture(h);
        const bool scene = g_gameScene && m.camera;
        m.scene = scene ? locker_scene::moveFor(locker_scene::Kind(spots::moveOf(h))).scene : 0;
        return m;
    }

    static constexpr float kParked = 30.f;
    struct Stage { uint64_t key = 0; uint32_t ticket = 0; Handle h; bool out = false, bad = false; };
    static inline Stage stage;
    static uint64_t stageKey(uint32_t h) {
        if (!g_openLocker || g_gameScene || !h || !spots::ownPicture(h)) return 0;
        const auto k = locker_scene::Kind(spots::moveOf(h));
        return k == locker_scene::Kind::LockerLeft ? 0x59F6316D9E608EB4ull : k == locker_scene::Kind::LockerRight ? 0xE491278E01096478ull : 0;
    }
    static void stageHide(Entity e) { vh::invoke<void>(0x37B27ED0E86B4B03ull, e, FALSE); }
    void stageFrame(uint32_t h) {
        const uint64_t key = stageKey(h);
        if (stage.ticket) {
            Handle made;
            const Make r = madeYet(stage.ticket, &made);
            if (r == Make::Running) return;
            stage.ticket = 0;
            if (r == Make::Done) {
                stage.h = made;
                stageHide(ent(made));
                ENTITY::SET_ENTITY_COLLISION(ent(made), FALSE, FALSE, FALSE);
                util::log("open locker: ready, hidden below");
            } else stage.bad = r != Make::Stopped;
        }
        if (key != stage.key) {
            if (stage.h.valid()) remove(stage.h);
            stage = {}, stage.key = key;
        }
        if (!key || stage.bad || there(stage.h)) return;
        stage.h = {};
        spots::Spot s;
        s.id = "open locker", s.model = "prop_am_locker_changing", s.key = key;
        const Vector3 c = ENTITY::GET_ENTITY_COORDS(me(), FALSE);
        s.at = {c.x, c.y, c.z - kParked};
        stage.ticket = startMake(s);
        if (!stage.ticket) stage.bad = true;
    }

    static bool stageFor(uint32_t h) { return stageKey(h) && stageKey(h) == stage.key && !stage.ticket && there(stage.h); }
    static const locker_scene::Move& stageMove(uint32_t h) {
        static locker_scene::Move t[2];
        locker_scene::Move& m = t[spots::moveOf(h) & 1];
        m = moveAt(h), m.clips[0] = m.clips[1], m.clips[1] = {}, m.show = 2.65f;
        return m;
    }
    void stageOut(const Vector3& origin) {
        const Entity e = ent(stage.h);
        ENTITY::SET_ENTITY_COORDS_NO_OFFSET(e, locker_scene::lockerPlace(origin, moveTurn), FALSE, FALSE, FALSE, -1.0f);
        ENTITY::SET_ENTITY_HEADING(e, moveTurn);
        ENTITY::SET_ENTITY_COLLISION(e, FALSE, FALSE, FALSE);
        vh::invoke<void>(kFreeze, e, TRUE);
        vh::invoke<void>(0x37B27ED0E86B4B03ull, e, TRUE);
        stage.out = true;
        const Vector3 c = ENTITY::GET_ENTITY_COORDS(e, FALSE);
        util::log("open locker: put at %.2f %.2f %.2f, heading %.2f", c.x, c.y, c.z, moveTurn);
    }
    void stageBack() {
        if (!stage.out) return;
        stage.out = false;
        if (there(stage.h)) stageHide(ent(stage.h)), remove(stage.h);
        stage = {};
        util::log("open locker: taken away");
    }
    uint32_t loadedMove = 0;
    void moveLoad(uint32_t h) override {
        stageFrame(h);
        coverFrame();
        if (h) locker_scene::preload(moveAt(h));
        else if (loadedMove) locker_scene::unload();
        loadedMove = h;
    }
    void movePlace(const Pos& feet, float turn, const float shift[3]) override { moveFeet = feet, moveTurn = turn, moveShift = {shift[0], shift[1], shift[2]}; }
    float moveSeconds(uint32_t h) override { return stageFor(h) ? stageMove(h).show : moveAt(h).show; }
    Pos moveEye(uint32_t h) override {
        const Vector3 e = locker_scene::eyeOf(moveAt(h), v3(0, 0, 0), 0, {});
        return {e.x, e.y, e.z};
    }
    void moveFrame() override {
        noPunch();
        if (!moving()) return;
        moveState = locker_scene::update();
        if (moveState.phase == locker_scene::Phase::Failed) util::log("move: FAILED, %s", moveState.reason);
    }
    bool animRunning(uint32_t h) override {
        if (spots::isMove(h)) return g_held.anim == h && moveState.phase == locker_scene::Phase::Playing;
        return animOn(h) && PED::IS_PED_USING_ANY_SCENARIO(me(), FALSE);
    }
    bool frontFree(uint32_t h, const spots::Spot& s, const Pos& feet, float turn) override {
        const Vector3 eye = locker_scene::eyeOf(moveAt(h), v3(feet.x, feet.y, feet.z), turn, {s.shift[0], s.shift[1], s.shift[2]});
        Vector3 from = v3(feet.x, feet.y, feet.z + 1.2f);
        const float way = std::hypot(eye.x - from.x, eye.y - from.y, eye.z - from.z), dx = (eye.x - from.x) / way, dy = (eye.y - from.y) / way, dz = (eye.z - from.z) / way;
        const float past = 0.12f;
        const Vector3 to = v3(eye.x + dx * past, eye.y + dy * past, eye.z + dz * past);
        for (int k = 0; k < 6; ++k) {
            const Ray r = ray(from, to);
            if (!r.hit) return true;
            const uint64_t m = r.e.valid() && ENTITY::DOES_ENTITY_EXIST(r.e) ? modelOf(r.e) : 0;
            if (!m || m != s.objectKey) return util::log("camera in front: %.2f of %.2f m free, then model %016llX", std::hypot(r.at.x - feet.x, r.at.y - feet.y, r.at.z - feet.z - 1.2f), way, (unsigned long long)m), false;
            from = v3(r.at.x + dx * 0.03f, r.at.y + dy * 0.03f, r.at.z + dz * 0.03f);
            if ((to.x - from.x) * dx + (to.y - from.y) * dy + (to.z - from.z) * dz <= 0) return true;
        }
        return true;
    }
    float clear(const Pos& from, const Pos& to) override {
        const Ray r = ray(v3(from.x, from.y, from.z), v3(to.x, to.y, to.z));
        const float way = std::hypot(to.x - from.x, to.y - from.y, to.z - from.z);
        if (!r.hit || way < 0.01f) return 1;
        return std::clamp(std::hypot(r.at.x - from.x, r.at.y - from.y, r.at.z - from.z) / way, 0.f, 0.999f);
    }
    void fade(bool dark, int ms) override {
        if (dark) {
            vh::invoke<void>(kFadeOut, kFadeName, ms, 0, 0, 0, FALSE, 0, 21);
            g_held.black = g_fading = true, g_fadeBackAt = 0;
        } else if (g_held.black) {
            vh::invoke<void>(kFadeBack, kFadeName, ms, 21);
            g_held.black = false, g_fadeBackAt = GetTickCount64() + uint64_t(ms) + 1000;
        } else return;
        util::log("fade: %s, %d ms", dark ? "to black" : "back", ms);
    }
    bool dark() override { return vh::invoke<bool>(kIsDark); }
    bool light() override { return vh::invoke<bool>(kIsLight); }
    bool visible() override { return ENTITY::IS_ENTITY_VISIBLE(me()) != FALSE; }
    void show() override { vh::invoke<void>(0x37B27ED0E86B4B03ull, me(), TRUE); }
    std::string see() override {
        const Ped p = me();
        const Vector3 c = ENTITY::GET_ENTITY_COORDS(p, FALSE), r = CAM::GET_FINAL_RENDERED_CAM_COORD(), w = CAM::GET_GAMEPLAY_CAM_COORD();
        const auto far_ = [&c](const Vector3& v) { return std::hypot(v.x - c.x, v.y - c.y, v.z - c.z); };
        const uint32_t h = g_held.anim;
        return util::fmt("visible %d, alpha %d, on screen %d, at %.2f %.2f %.2f, heading %.0f; animation %08X this %d, begun %d, begun or waiting %d, active %d, base %d, leaving %d, "
                         "loaded %d; picture from %.2f %.2f %.2f, %.2f m away; normal camera %.2f m away, first person %d; our camera %d",
                         int(ENTITY::IS_ENTITY_VISIBLE(p) != FALSE), ENTITY::GET_ENTITY_ALPHA(p), int(ENTITY::IS_ENTITY_ON_SCREEN(p) != FALSE), c.x, c.y, c.z,
                         ENTITY::GET_ENTITY_HEADING(p) * 57.29578f, h, int(h && PED::IS_PED_USING_SCENARIO_HASH(p, h)), int(PED::IS_PED_USING_ANY_SCENARIO(p, FALSE) != FALSE),
                         int(PED::IS_PED_USING_ANY_SCENARIO(p, TRUE) != FALSE), int(TASK::IS_PED_ACTIVE_IN_SCENARIO(p, FALSE) != FALSE), int(TASK::_PED_IS_IN_SCENARIO_BASE(p) != FALSE),
                         int(TASK::IS_PED_EXITING_SCENARIO(p, FALSE) != FALSE), int(h && STREAMING::_HAS_SCENARIO_TYPE_LOADED(h, FALSE)), r.x, r.y, r.z, far_(r), far_(w),
                         int(vh::invoke<bool>(0x6BA55EF6A2A154F5ull)), g_held.cam);
    }

    bool box(const spots::Spot& s, spots::Box* out) override {
        alignas(16) Vector3 mn{}, mx{};
        vh::invoke<void>(kModelBox, s.objectKey, ptr(&mn), ptr(&mx));
        const spots::Box b{{mn.x, mn.y, mn.z}, {mx.x, mx.y, mx.z}};
        if (!b.valid() || !(std::fabs(mn.x) + std::fabs(mn.y) + std::fabs(mn.z) + std::fabs(mx.x) + std::fabs(mx.y) + std::fabs(mx.z) < 100)) return false;
        return *out = b, true;
    }
    int pin(const spots::Spot& s) override { return vh::invoke<int>(kPin, s.objectKey, v3(s.at.x, s.at.y, s.at.z), kPinFlags); }
    bool pinned(int id, const spots::Spot& s, Handle* out) override {
        if (!vh::invoke<bool>(kPinned, id)) return false;
        const Entity e = vh::invoke<Entity>(kPinnedEntity, id);
        return fits(e, s, "pin", out);
    }
    void unpin(int id) override { vh::invoke<void>(kUnpin, id); }
    bool fits(Entity e, const spots::Spot& s, const char* how, Handle* out) {
        if (!e.valid() || !ENTITY::DOES_ENTITY_EXIST(e)) return false;
        const uint64_t m = modelOf(e);
        const Vector3 c = ENTITY::GET_ENTITY_COORDS(e, FALSE);
        const float off = std::hypot(c.x - s.at.x, c.y - s.at.y, c.z - s.at.z);
        const bool ok = m == s.objectKey && off < 1.f;
        static std::string last;
        const std::string line = util::fmt("object of %s: %s gives model %016llX (wanted %016llX) at %.2f %.2f %.2f, heading %.0f, %.2f m off%s", s.id.c_str(), how, (unsigned long long)m,
                  (unsigned long long)s.objectKey, c.x, c.y, c.z, ENTITY::GET_ENTITY_HEADING(e) * 57.29578f, off, ok ? "" : ": not it");
        if (line != last) util::log("%s", (last = line).c_str());
        if (ok) out->a = e.a, out->b = e.b;
        return ok;
    }
    bool search(const spots::Spot& s, Handle* out) override {
        const Entity e = vh::invoke<Entity>(kClosest, v3(s.at.x, s.at.y, s.at.z), 0.6f, s.objectKey, FALSE, FALSE, FALSE);
        if (fits(e, s, "closest object", out)) return true;
        spots::Box b;
        if (!box(s, &b)) return false;
        const float co = std::cos(s.heading), si = std::sin(s.heading), x = (b.mn.x + b.mx.x) / 2, y = (b.mn.y + b.mx.y) / 2;
        const Vector3 mid = v3(s.at.x + x * co - y * si, s.at.y + x * si + y * co, s.at.z + (b.mn.z + b.mx.z) / 2);
        const Vector3 eyes = ENTITY::GET_ENTITY_COORDS(me(), FALSE);
        if (const Ray r = ray(eyes, mid); r.hit && fits(r.e, s, "look from the player", out)) return true;
        const Ray r = ray(v3(mid.x, mid.y, s.at.z + b.mx.z + 0.4f), mid);
        return r.hit && fits(r.e, s, "look from above", out);
    }

    static constexpr uint64_t kDarkLocker = 0xC62E701C74F0B698ull, kLitLocker = 0xBE5C4E13D5DF45FEull;
    struct Cover { Handle of; spots::Look look, shown; uint32_t ticket = 0; Handle h; bool on = false, lit = false; };
    static inline std::vector<Cover> covers;
    void cover(Handle h, const spots::Look& l, bool on) {
        for (Cover& c : covers) if (same(c.of, h)) { c.on = on, c.look = l; return; }
        if (!on || !g_glowCover || !there(h) || modelOf(ent(h)) != kDarkLocker) return;
        const Vector3 p = ENTITY::GET_ENTITY_COORDS(ent(h), FALSE);
        spots::Spot s;
        s.id = "glow cover", s.model = "prop_am_locker_02b", s.key = kLitLocker, s.heading = ENTITY::GET_ENTITY_HEADING(ent(h));
        const float front = -0.04f;
        s.at = {p.x - front * std::sin(s.heading), p.y + front * std::cos(s.heading), p.z + 0.004f};
        Cover c;
        c.of = h, c.look = l, c.on = true, c.ticket = startMake(s);
        if (c.ticket) covers.push_back(c);
    }
    void coverFrame() {
        for (size_t k = 0; k < covers.size();) {
            Cover& c = covers[k];
            if (c.ticket) {
                Handle made;
                const Make r = madeYet(c.ticket, &made);
                if (r == Make::Running) { ++k; continue; }
                c.ticket = 0;
                if (r == Make::Done) c.h = made, ENTITY::SET_ENTITY_COLLISION(ent(made), FALSE, FALSE, FALSE), util::log("glow cover: stands over the dark locker");
            }
            if (!c.on || !there(c.h)) {
                if (c.h.valid()) remove(c.h), util::log("glow cover: taken away");
                covers.erase(covers.begin() + k);
                continue;
            }
            if (!c.lit) c.lit = true, c.shown = c.look, glowCall(ent(c.h), v3(c.look.r, c.look.g, c.look.b), c.look.mark, TRUE);
            else if (!(c.shown == c.look)) glowCall(ent(c.h), v3(c.shown.r, c.shown.g, c.shown.b), c.shown.mark, FALSE), c.lit = false;
            ++k;
        }
    }
    bool glow(Handle h, const spots::Look& l, bool on) override {
        cover(h, l, on);
        if (!there(h)) return !on;
        const bool ok = glowCall(ent(h), v3(l.r, l.g, l.b), l.mark, on ? TRUE : FALSE);
        if (!ok) util::log("glow %s: FAULT", on ? "on" : "off");
        return ok;
    }
    bool menu() override { return g_menuOpen && g_menuOpen(); }

    void animStart(uint32_t h) override {
        g_held.ped = me(), g_held.anim = h;
        if (spots::isMove(h)) {
            const bool open = stageFor(h) && !moveShift.distance && !moveShift.height && !moveShift.side;
            const locker_scene::Move& m = open ? stageMove(h) : moveAt(h);
            const Vector3 at = locker_scene::originFromStand(m, v3(moveFeet.x, moveFeet.y, moveFeet.z), moveTurn);
            if (open) stageOut(at);
            const bool ok = locker_scene::begin(g_held.ped, at, moveTurn, open ? ent(stage.h) : Entity{}, m, locker_scene::Route::Auto, moveShift, false);
            moveState = locker_scene::update();
            return util::log("move \"%s\"%s: %s", m.name, m.camera ? "" : " seen from beside the back", ok ? "begun" : "NOT begun");
        }
        util::log("animation %08X: asked for, loaded already %d", h, int(STREAMING::_HAS_SCENARIO_TYPE_LOADED(h, FALSE) != FALSE));
        TASK::TASK_START_SCENARIO_IN_PLACE_HASH(g_held.ped, h, -1, TRUE, 0, -1.0f, FALSE);
    }
    void animStop(bool fast) override {
        if (spots::isMove(g_held.anim)) {
            locker_scene::abort();
            stageBack();
            moveState = {}, g_held.anim = 0;
            return util::log("move: stopped");
        }

        const bool ours = g_held.anim && g_held.ped.valid() && ENTITY::DOES_ENTITY_EXIST(g_held.ped);
        const Ped p = ours ? g_held.ped : me();
        const bool in = p.valid() && PED::IS_PED_USING_ANY_SCENARIO(p, FALSE);

        if (p.valid() && !ENTITY::IS_ENTITY_DEAD(p) && (in || (ours && !stopped()))) {
            TASK::CLEAR_PED_TASKS(p, TRUE, FALSE);
            if (fast && in) PED::SET_PED_SHOULD_PLAY_IMMEDIATE_SCENARIO_EXIT(p);
        }
        util::log("animation: stopped%s, was in one %d", fast ? " the quick way" : "", int(in));
        if (fast) g_held.anim = 0;
    }
    bool camOn(const Pos& eye, const Pos& look, int ms) override {
        camEnd();
        const int cam = CAM::CREATE_CAMERA(kScriptedCamera, FALSE);
        if (cam < 0 || !CAM::DOES_CAM_EXIST(cam)) return false;
        g_held.cam = cam;
        CAM::SET_CAM_COORD(cam, v3(eye.x, eye.y, eye.z), TRUE);
        CAM::POINT_CAM_AT_COORD(cam, v3(look.x, look.y, look.z));
        CAM::SET_CAM_FOV(cam, CAM::GET_GAMEPLAY_CAM_FOV());
        CAM::SET_CAM_ACTIVE(cam, TRUE);
        CAM::RENDER_SCRIPT_CAMS(TRUE, ms > 0, ms, TRUE, FALSE, 0);
        return true;
    }
    void camOff(int ms) override {
        if (g_held.cam < 0) return;
        CAM::RENDER_SCRIPT_CAMS(FALSE, ms > 0, ms, TRUE, FALSE, 0);
        if (ms <= 0) camEnd();
        util::log("camera: %s", ms > 0 ? "on its way back" : "back at once");
    }
    void camGone() override { camEnd(), util::log("camera: back, taken away"); }

    bool speechFault = false;
    const char* speechBusy() override {
        const Ped p = me();
        if (speechFault) return "speech does not work here (fault)";
        if (AUDIO::_IS_ANY_CONVERSATION_PLAYING(FALSE)) return "a conversation is going on";
        if (AUDIO::IS_ANY_SPEECH_PLAYING(p)) return "the character is speaking";
        if (PLAYER::GET_PLAYER_WANTED_LEVEL(p) > 0) return "you are wanted";
        return g_menuOpen && g_menuOpen() ? "a menu is open" : nullptr;
    }
    bool talking() override { return !speechFault && AUDIO::_IS_ANY_CONVERSATION_PLAYING(FALSE); }
    void hush() override { AUDIO::STOP_CURRENT_PLAYING_AMBIENT_SPEECH(me(), 0); }
    bool speaking() override { return !speechFault && AUDIO::IS_ANY_SPEECH_PLAYING(me()); }
    bool speak(const spots::Line& line) override {

        alignas(16) static uint8_t b[0x60];
        memset(b, 0, sizeof b);
        const auto put = [](int at, uint32_t v) { memcpy(b + at, &v, 4); };
        put(0x10, line.context), put(0x18, line.variation > 0 ? uint32_t(line.variation) : 0xFFFFFFFFu), put(0x1C, 0x3CA9FB81u), put(0x24, 4), put(0x28, 2), put(0x3C, 2), put(0x40, 2);
        b[0x44] = b[0x45] = b[0x46] = 1;
        bool said = false;
        if (!speakCall(me(), b, &said)) speechFault = true, util::log("line %08X: FAULT, speech is not used again", line.context);
        return said;
    }
    bool soundFault = false;
    void play(const spots::Sound& s) override {
        if (soundFault) return;

        alignas(16) static uint8_t mb[0x40], pb[0x70];
        memset(mb, 0, sizeof mb), memset(pb, 0, sizeof pb);
        uint8_t *make = mb + 8, *play = pb + 8;
        constexpr int newSlot = 2, kind = 2;
        memcpy(make + 0x18, &newSlot, 4), memcpy(play + 0x44, &kind, 4);
        SoundCall c;
        if (!soundCall(s, make, play, &c)) {
            soundFault = true;
            return util::log("sound %08X of set %08X: FAULT at \"%s\" (set %d, sound %d), sounds are not used again", s.sound, s.set, c.step, c.set, c.sound);
        }
        const bool ok = c.set >= 0 && c.sound >= 0;
        util::log("sound %08X of set %08X: %s (set %d, sound %d)", s.sound, s.set, ok ? "played" : "SKIPPED, the game gave no place for it", c.set, c.sound);
    }

    void log(const std::string& t) override { util::log("%s", t.c_str()); }
    void say(const std::string& t) override { util::notify("%s", t.c_str()); }
    void added(const spots::Spot& s, bool worn, const std::string& words) override {
        std::string t = worn && !g_popupWorn.empty() ? g_popupWorn : g_popup;
        for (size_t at = 0; (at = t.find("{outfit}", at)) != std::string::npos; at += s.outfit.size()) t.replace(at, 8, s.outfit);
        const bool ok = !t.empty() && nativePopupText(t.c_str(), g_popupSeconds);
        util::log("pop-up of the game: %s, id %u: %s", t.empty() ? "not wanted" : nativePopupStep(), nativePopupId(), t.c_str());
        ok ? util::log("%s", words.c_str()) : say(words);
    }
};
}

spots::Game& get() {
    static Natives n;
    return n;
}
void setIgnoredStates(const std::string& names) { g_ignored = names; }
void setHoldControl(bool on) { g_holdControl = on; }
void setGameScene(bool on) { g_gameScene = on; }
void setOpenLocker(bool on) { g_openLocker = on; }
void setGlowCover(bool on) { g_glowCover = on; }
void setBlockMelee(bool on) { g_blockMelee = on; }
void setPopup(const std::string& words, const std::string& worn, float seconds) { g_popup = words, g_popupWorn = worn, g_popupSeconds = seconds; }
void setPromptWords(const std::string& words, uint32_t holdDefinition, bool flags) { g_promptWords = words, g_holdDefinition = holdDefinition, g_promptFlags = flags; }

bool ground(Pos* at, float* heading) {
    const Ped p = me();
    if (!p.valid()) return false;
    const Vector3 c = ENTITY::GET_ENTITY_COORDS(p, FALSE);

    alignas(16) float z[4] = {}, normal[4] = {};
    const bool ok = MISC::GET_GROUND_Z_AND_NORMAL_FOR_3D_COORD(c, reinterpret_cast<Any>(z), reinterpret_cast<Any>(normal));
    const bool fits = ok && std::isfinite(z[0]) && c.z - z[0] > 0.3f && c.z - z[0] < 2.5f;
    *at = {c.x, c.y, fits ? z[0] : c.z - 1.f};
    *heading = ENTITY::GET_ENTITY_HEADING(p);
    util::log("player at %.2f %.2f %.2f, ground %.2f (%s), heading %.2f", c.x, c.y, c.z, at->z, fits ? "from the game" : "guessed", *heading);
    return true;
}

namespace {
std::wstring stateFile() { return g_dir + (GetModuleHandleW(L"WorldOutfits.asi") ? L"WorldOutfits.state" : L"WorldOutfitProbe3.state"); }
std::string g_kept;
}
void keepForReload(const spots::Runner& r) {
    auto up = r.handles();
    if (Natives::stage.h.valid()) up.push_back(Natives::stage.h);
    for (const auto& c : Natives::covers) if (c.h.valid()) up.push_back(c.h);
    std::string t;
    const auto lit = r.lit();
    const auto pins = r.pins();
    const int cam = g_held.cam >= 0 ? g_held.cam : locker_scene::camera();
    if (!up.empty() || !lit.empty() || !pins.empty() || r.promptId() || g_held.player || cam >= 0 || g_held.anim || g_held.black)
        t = util::fmt("%lu %d %d %d %X\n", GetCurrentProcessId(), r.promptId(), g_held.player, cam, g_held.anim);
    if (g_held.black) t += "F 1 0\n";
    for (const Handle& h : lit) t += util::fmt("L %llX %llX\n", (unsigned long long)h.a, (unsigned long long)h.b);
    for (const int id : pins) t += util::fmt("P %d 0\n", id);
    for (const Handle& h : up) t += util::fmt("O %llX %llX\n", (unsigned long long)h.a, (unsigned long long)h.b);
    if (t == g_kept) return;
    g_kept = t;
    if (t.empty()) { _wremove(stateFile().c_str()); return; }
    if (FILE* f = _wfsopen(stateFile().c_str(), L"w", _SH_DENYWR)) { fputs(t.c_str(), f); fclose(f); }
}
void cleanAfterReload() {
    FILE* f = _wfsopen(stateFile().c_str(), L"r", _SH_DENYNO);
    if (!f) return;
    unsigned long pid = 0;
    int prompt = 0, n = 0, player = 0, cam = -1;
    unsigned anim = 0;
    const bool sameRun = fscanf(f, "%lu %d %d %d %X", &pid, &prompt, &player, &cam, &anim) == 5 && pid == GetCurrentProcessId();
    unsigned long long a = 0, b = 0;
    int dark = 0, unpinned = 0;
    char kind = 0;
    while (sameRun && fscanf(f, " %c", &kind) == 1) {
        if (kind == 'P') {
            int id = 0, zero = 0;
            if (fscanf(f, "%d %d", &id, &zero) != 2) break;
            if (id) get().unpin(id), ++unpinned;
            continue;
        }
        if (fscanf(f, "%llX %llX", &a, &b) != 2) break;
        if (kind == 'F') g_held.black = true, get().fade(false, 250);
        if (kind == 'O') get().remove({a, b}), ++n;
        if (kind != 'L') continue;
        get().glow({a, b}, {"", 1, 1, 1, false}, false);
        get().glow({a, b}, {"", 0, 0, 0, true}, false);
        ++dark;
    }
    fclose(f);
    _wremove(stateFile().c_str());
    if (!sameRun) return;
    if (prompt && get().promptValid(prompt)) get().promptRemove(prompt);

    g_held.player = player, g_held.cam = cam, g_held.anim = 0;
    get().hold(false);
    get().camOff(0);
    if (spots::isMove(anim)) TASK::CLEAR_PED_TASKS(me(), TRUE, FALSE);
    else if (anim && get().animOn(anim)) get().animStop(true);
    util::log("after a reload: %d object(s) and prompt %d of before are taken away, %d glow(s) off, %d pin(s) let go, control held %d, camera %d, animation %08X", n, prompt, dark, unpinned, player, cam, anim);
}
}
