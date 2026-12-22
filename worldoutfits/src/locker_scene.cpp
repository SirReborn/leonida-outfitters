// World outfits (Wardrobe Studio, Immersive version): the locker that opens. All rights reserved.
#include "locker_scene.h"

#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <cstring>

#include "natives.h"

namespace locker_scene {
namespace {
void (*g_log)(const char*) = nullptr;
void say(const char* f, ...) {
    if (!g_log) return;
    char b[400];
    va_list a;
    va_start(a, f);
    vsnprintf(b, sizeof b, f, a);
    va_end(a);
    g_log(b);
}

constexpr Shot kLockerShot{-0.112f, 0.954f, 1.3795f, 0.049f, -0.981f, 0.187f, 55.f};
constexpr Shot kLockerShotRight{0.108f, 0.954f, 1.3795f, -0.049f, -0.981f, 0.187f, 55.f};
constexpr Shot kBagShot{0.f, 1.29f, 1.19f, 0.f, -1.f, 0.f, 55.f};
constexpr uint32_t kLfEnter = 0x8E7742EE, kLfBase = 0x4297EC12, kRfEnter = 0x2C6C0FF5, kRfBase = 0x64878D8A;
constexpr Move kMoves[] = {
    {"locker, left door", {{0x783C2A28, kLfEnter, 0.97f}, {0x783C2A28, kLfBase, 6.57f}, {}}, 5.0f, true, kLockerShot, {},
     0.110f, -0.713f, 0xA7182B5A, {0x783C2A28, 0xAB854538, 6.57f}},
    {"locker, right door", {{0x10AF9CEC, kLfEnter, 1.37f}, {0x10AF9CEC, kLfBase, 6.47f}, {}}, 5.0f, true, kLockerShotRight, {},
     -0.110f, -0.714f, 0, {0x10AF9CEC, 0xAB854538, 6.47f}},
    {"rack, hooks", {{0x2CEAB3B2, 0xABB47979, 1.23f}, {0x2CEAB3B2, 0x4E86A72E, 3.43f}, {}}, 4.6f, true, kLockerShot, {},
     0.080f, -0.692f, 0, {}},
    {"shelf, cabinet", {{0x52008064, 0x8AF9184A, 0.5f}, {0x52008064, 0x09A18ECF, 4.93f}, {}}, 5.0f, true, kLockerShot, {},
     0.059f, -0.612f, 0, {}},
    {"bag or pile on the floor", {{0x92DED5C0, kRfEnter, 0.63f}, {0x92DED5C0, kRfBase, 3.33f}, {}}, 3.9f, true, kBagShot,
     {0.3f, -0.45f, 0.f}, -0.010f, -0.665f, 0, {}},
    {"suitcase, duffle", {{0xDD8FF75C, kRfEnter, 0.70f}, {0xDD8FF75C, kRfBase, 4.17f}, {}}, 4.8f, true, kBagShot,
     {0.3f, -0.45f, 0.f}, 0.f, -0.80f, 0, {}},
    {"counter, table, cart", {{0x6D0BB4AD, kLfEnter, 0.93f}, {0x6D0BB4AD, kLfBase, 4.73f}, {}}, 5.0f, true, kBagShot, {},
     0.f, -0.871f, 0, {}},
    {"trash can", {{0x42A0E49F, kLfEnter, 0.53f}, {0x42A0E49F, kLfBase, 4.03f}, {}}, 4.5f, true, kBagShot, {},
     0.078f, -0.667f, 0, {}},
    {"scuba gear", {{0x8136D937, kLfEnter, 0.67f}, {0x8136D937, kLfBase, 4.27f}, {}}, 4.9f, true, kBagShot, {},
     0.054f, -0.997f, 0, {}},
    {"swim bag", {{0xF479F1F5, kLfEnter, 0.77f}, {0xF479F1F5, kLfBase, 4.93f}, {}}, 5.0f, true, kBagShot, {},
     -0.004f, -0.643f, 0, {}},
    {"reach up, shelf", {{0x965E2CF3, 0x8AF9184A, 0.70f}, {0x965E2CF3, 0x09A18ECF, 6.23f}, {}}, 5.0f, true, kLockerShot, {},
     0.059f, -0.612f, 0, {}},
    {"reach up, cabinet", {{0x6EBC8D46, 0x8C3A16BD, 1.17f}, {0x6EBC8D46, 0x44E21C90, 4.03f}, {}}, 5.0f, true, kLockerShot, {},
     0.059f, -0.612f, 0, {}},
    {"standing suitcase", {{0xB987597F, kRfEnter, 0.63f}, {0xB987597F, kRfBase, 3.27f}, {}}, 3.8f, true, kBagShot,
     {0.3f, -0.45f, 0.f}, -0.010f, -0.665f, 0, {}},
    {"cart, down first", {{0xAC9C86AB, kRfEnter, 0.87f, 0.6f}, {0xAC9C86AB, kRfBase, 4.23f}, {}}, 5.7f, true, kBagShot,
     {0.3f, -0.3f, 0.f}, 0.f, -0.871f, 0, {}, 0.7f},
};
static_assert(sizeof kMoves / sizeof kMoves[0] == size_t(Kind::Count));
constexpr int kMaxClips = 3;
int countOf(const Move& m) {
    int n = 0;
    while (n < kMaxClips && m.clips[n].clip) ++n;
    return n;
}

bool guarded(const char* what, void (*fn)()) {
    __try {
        fn();
        return true;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        say("locker scene: FAULT %08lX in: %s", GetExceptionCode(), what);
        return false;
    }
}

struct Fn { uint32_t rva; uint8_t head[8]; const char* name; };
enum { kRefMake, kCreate, kRelease, kThreadId, kLock, kUnlock, kLoad, kIsLoaded, kStart, kAbort, kIsRunning, kGetTime, kSetOrigin, kFnCount };
constexpr Fn kFns[kFnCount] = {
    {0x3162910, {0x56, 0x48, 0x83, 0xEC, 0x20, 0x48, 0x89, 0xCE}, "ref"},
    {0x179D200, {0x56, 0x57, 0x53, 0x48, 0x83, 0xEC, 0x50, 0xC7}, "create"},
    {0x11E3030, {0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x56, 0x57}, "release"},
    {0x4F61F00, {0x65, 0x48, 0x8B, 0x04, 0x25, 0x58, 0x00, 0x00}, "thread id"},
    {0x0004B40, {0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x55, 0x53}, "lock"},
    {0x4D9DAB0, {0x48, 0x8B, 0x01, 0xFF, 0x49, 0x10, 0x75, 0x2A}, "unlock"},
    {0x19AB850, {0x48, 0x83, 0xEC, 0x28, 0x48, 0x8B, 0x01, 0x48}, "Load"},
    {0x4BFD760, {0x56, 0x48, 0x83, 0xEC, 0x30, 0x48, 0x8B, 0x01}, "IsLoaded"},
    {0x4BFE460, {0x48, 0x83, 0xEC, 0x28, 0x48, 0x8B, 0x01, 0x48}, "Start"},
    {0x4BFE530, {0x48, 0x83, 0xEC, 0x28, 0x48, 0x8B, 0x11, 0x4C}, "Abort"},
    {0x4BFE6D0, {0x56, 0x48, 0x83, 0xEC, 0x30, 0x48, 0x8B, 0x01}, "IsRunning"},
    {0x4BFF270, {0x56, 0x48, 0x83, 0xEC, 0x30, 0x48, 0x8B, 0x01}, "GetTime"},
    {0x4BFF370, {0x48, 0x83, 0xEC, 0x58, 0x48, 0x8B, 0x11, 0x4C}, "SetOrigin"},
};
constexpr uint32_t kBuild = 1794606036u, kScriptLock = 0xAAD44E0;
constexpr uint64_t kCanCreate = 0xEE566962A01B2640ull;

struct Ref { void* vt; uint64_t handle; uint64_t extra; };
struct Params {
    uint32_t scene, _4;
    uint64_t data;
    uint64_t options;
    uint32_t arg3;
    uint32_t parent;
    uint32_t _20, kind;
    uint32_t thread;
    uint8_t arg4, _2D[3];
};
static_assert(sizeof(Params) == 0x30 && offsetof(Params, thread) == 0x28 && offsetof(Params, arg3) == 0x18);

uint8_t* g_base = nullptr;
int g_engine = 0;
template <class F> F at(int i) { return reinterpret_cast<F>(g_base + kFns[i].rva); }

void lookAtEngine() {
    g_engine = -1;
    g_base = static_cast<uint8_t*>(getGameBase());
    if (!g_base || getGameVersion() != kBuild) return say("locker scene: another build of the game, only our own camera");
    for (const Fn& f : kFns)
        if (memcmp(g_base + f.rva, f.head, sizeof f.head) != 0) return say("locker scene: %s (0x%X) looks different, only our own camera", f.name, f.rva);
    g_engine = 1;
}
bool engineOk() {
    if (!g_engine && !guarded("engine check", lookAtEngine)) g_engine = -1;
    return g_engine == 1;
}

struct Scene { uint64_t handle = 0; uint32_t hash = 0; bool loaded = false, started = false; } g_scene;
struct Method { uint64_t* args; uint64_t* ret; uint64_t count, _pad; };

uint64_t method(int fn, const uint64_t* more = nullptr, int cells = 0) {
    alignas(16) uint64_t object[4] = {0, 0, g_scene.handle, 0};
    alignas(16) uint64_t args[8] = {reinterpret_cast<uint64_t>(object)};
    alignas(16) uint64_t ret[4] = {};
    if (cells) memcpy(args + 1, more, sizeof(uint64_t) * size_t(cells));
    Method m{args, ret, uint64_t(cells) + 1, 0};
    at<void (*)(Method*)>(fn)(&m);
    return ret[0];
}

uint32_t g_wantScene = 0;
void createBody() {
    alignas(16) Ref ref{};
    alignas(16) Params p{};
    at<void (*)(Ref*)>(kRefMake)(&ref);
    p.scene = g_wantScene;
    at<void (*)(uint32_t*)>(kThreadId)(&p.thread);
    at<void (*)(Ref*, Params*, uint32_t)>(kCreate)(&ref, &p, 0);
    g_scene.handle = ref.handle;
    say("locker scene: scene %08X created, handle %llX, thread %X", p.scene, static_cast<unsigned long long>(ref.handle), p.thread);
}
void releaseBody() {
    alignas(16) Ref ref{};
    at<void (*)(Ref*)>(kRefMake)(&ref);
    ref.handle = g_scene.handle;
    at<void (*)(Ref*)>(kRelease)(&ref);
}
void locked(const char* what, void (*fn)()) {
    void* lock = g_base + kScriptLock;
    at<void (*)(void*)>(kLock)(lock);
    guarded(what, fn);
    at<void (*)(void*)>(kUnlock)(lock);
}

void sceneEnd() {
    if (!g_scene.handle) return;
    guarded("scene abort", [] {
        if (!g_scene.started) return;
        const uint64_t a[] = {1, 0, 0};
        method(kAbort, a, 3);
    });
    guarded("scene release", [] { locked("release", releaseBody); });
    say("locker scene: scene ended and released");
    g_scene = {};
}
void sceneMake(uint32_t hash) {
    if (g_scene.handle && g_scene.hash == hash) return;
    sceneEnd();
    if (!hash || !engineOk()) return;
    g_wantScene = hash;
    guarded("scene create", [] {
        if (!vh::invoke<bool>(kCanCreate, g_wantScene)) return say("locker scene: the game cannot make scene %08X", g_wantScene);
        locked("create", createBody);
    });
    if (!uint32_t(g_scene.handle)) {
        g_scene = {};
        return say("locker scene: no scene, our own camera takes over");
    }
    g_scene.hash = hash;
    if (!guarded("scene load", [] { method(kLoad); })) sceneEnd();
}
bool sceneLoaded() {
    if (!g_scene.handle) return false;
    if (!g_scene.loaded && !guarded("scene loaded?", [] {
            const uint64_t a = 0;
            g_scene.loaded = (method(kIsLoaded, &a, 1) & 0xFF) != 0;
        })) sceneEnd();
    return g_scene.loaded;
}
bool g_runs = false;
bool sceneRuns() {
    g_runs = false;
    if (g_scene.handle) guarded("scene running?", [] {
        const uint64_t a = 0;
        g_runs = (method(kIsRunning, &a, 1) & 0xFF) != 0;
    });
    return g_runs;
}
float g_time = 0;
float sceneTime() {
    g_time = 0;
    if (g_scene.handle) guarded("scene time", [] { const uint64_t v = method(kGetTime); memcpy(&g_time, &v, 4); });
    return g_time;
}

constexpr uint64_t kPlayerId = 0x726FFB7950D1EB82ull, kTakeControl = 0xD9EE36D7A7D55161ull, kGiveControl = 0xCCFB5B184D9361EAull,
                   kNoControlRequests = 0xE77C20FCE7C8AA9Full;
constexpr uint32_t kControlTag = 0x51C4A0D7u, kScriptedCamera = 0x019286A9u;
constexpr int kControlSlots[] = {0, 2};
constexpr float kBlend = 0.125f, kLoadLimit = 4.f, kBeginLimit = 1.f, kPictureLimit = 0.35f, kFeetToRoot = 1.f;

const Move* g_near = nullptr;
struct Take {
    State st;
    const Move* m = nullptr;
    Entity ped, locker;
    Vector3 origin, feet, eye, look;
    float heading = 0;
    Route route = Route::Auto;
    bool hold = false, clipSeen = false, sceneSeen = false, doorOn = false, doorSure = false, looked = false;
    int clip = -1, cam = -1, player = 0;
    uint64_t since = 0, clipAt = 0, doorAt = 0;
    Vector3 handle;
} g;

float secondsSince(uint64_t t) { return float(GetTickCount64() - t) / 1000.f; }
Vector3 vec(float x, float y, float z) { Vector3 v; v.x = x, v.y = y, v.z = z; return v; }
Vector3 offset(const Vector3& p, float heading, float right, float forward, float up) {
    const float s = std::sin(heading), c = std::cos(heading);
    return vec(p.x + right * c - forward * s, p.y + right * s + forward * c, p.z + up);
}
void askDicts(const Move& m) {
    for (int i = 0; i < countOf(m); ++i)
        if (!STREAMING::HAS_ANIM_DICT_LOADED(int(m.clips[i].dict))) STREAMING::REQUEST_ANIM_DICT(int(m.clips[i].dict));
}
bool haveDicts(const Move& m) {
    for (int i = 0; i < countOf(m); ++i)
        if (!STREAMING::HAS_ANIM_DICT_LOADED(int(m.clips[i].dict))) return false;
    return true;
}
void dropDicts(const Move& m) {
    for (int i = 0; i < countOf(m); ++i)
        if (!i || m.clips[i].dict != m.clips[i - 1].dict) STREAMING::REMOVE_ANIM_DICT(int(m.clips[i].dict));
}
void playClip(const Entity& e, const Clip& c) {
    alignas(16) uint8_t b[0x100] = {};
    const auto put = [&b](int at, auto v) { memcpy(b + at, &v, sizeof v); };
    put(0x08, c.dict), put(0x0C, c.clip);
    put(0x10, 0.f), put(0x14, 1.f), put(0x18, 1.f);
    put(0x1C, 0u);
    put(0x20, c.blend > 0 ? c.blend : kBlend), put(0x24, kBlend), put(0x28, -1), put(0x40, int64_t(0)), put(0x50, -1.f);
    TASK::PLAY_ENTITY_SCRIPTED_ANIM(e, reinterpret_cast<uint64_t>(b));
}
Vector3 handleOf(const Entity& e) {
    const int bone = ENTITY::GET_ENTITY_BONE_INDEX_BY_NAME(e, 0xDCB6389A);
    return bone < 0 ? Vector3{} : ENTITY::GET_WORLD_POSITION_OF_ENTITY_BONE(e, bone);
}
void watchDoor() {
    if (!g.doorOn || g.doorSure || secondsSince(g.doorAt) < 0.5f) return;
    g.doorSure = true;
    if (!ENTITY::DOES_ENTITY_EXIST(g.locker)) return;
    const Vector3 h = handleOf(g.locker);
    const float way = std::hypot(h.x - g.handle.x, h.y - g.handle.y, h.z - g.handle.z);
    const bool open = way > 0.1f && way < 1.5f;
    say("locker scene: the locker's door handle moved %.2f m in half a second, clip on %d: %s", way,
        int(ENTITY::IS_ENTITY_PLAYING_ANIM(g.locker, int(g.m->door.dict), int(g.m->door.clip), 1) != FALSE), open ? "it opens" : "NOT open, the locker is hidden");
    if (!open) vh::invoke<void>(0x37B27ED0E86B4B03ull, g.locker, FALSE);
}
void nextClip() {
    ++g.clip, g.clipAt = GetTickCount64(), g.clipSeen = false;
    const Clip& c = g.m->clips[g.clip];
    playClip(g.ped, c);
    say("locker scene: clip %d of \"%s\" given: %08X / %08X, %.2f s", g.clip + 1, g.m->name, c.dict, c.clip, c.seconds);
    if (g.clip + 1 == countOf(*g.m) && g.m->door.clip && g.locker.valid() && ENTITY::DOES_ENTITY_EXIST(g.locker)) {
        playClip(g.locker, g.m->door);
        g.doorOn = true, g.doorAt = GetTickCount64(), g.handle = handleOf(g.locker);
        say("locker scene: the locker's door clip given");
    }
}
void camStart() {
    if (g.cam >= 0 || !g.m->camera) return;
    const int cam = CAM::CREATE_CAMERA(kScriptedCamera, FALSE);
    if (cam < 0 || !CAM::DOES_CAM_EXIST(cam)) return say("locker scene: the game gave no camera, the normal picture stays");
    g.cam = cam;
    CAM::SET_CAM_COORD(cam, g.eye, TRUE);
    CAM::POINT_CAM_AT_COORD(cam, g.look);
    CAM::SET_CAM_FOV(cam, g.m->shot.fov);
    CAM::SET_CAM_ACTIVE(cam, TRUE);
    CAM::RENDER_SCRIPT_CAMS(TRUE, FALSE, 0, TRUE, FALSE, 0);
    say("locker scene: our camera %d at %.2f %.2f %.2f", cam, g.eye.x, g.eye.y, g.eye.z);
}
float pictureOff() {
    const Vector3 r = CAM::GET_FINAL_RENDERED_CAM_COORD();
    return std::hypot(r.x - g.eye.x, r.y - g.eye.y, r.z - g.eye.z);
}

void giveBack(const char* why) {
    if (g.cam >= 0) {
        guarded("camera back", [] { CAM::RENDER_SCRIPT_CAMS(FALSE, FALSE, 0, TRUE, FALSE, 0); });
        guarded("camera away", [] {
            if (!CAM::DOES_CAM_EXIST(g.cam)) return;
            CAM::SET_CAM_ACTIVE(g.cam, FALSE);
            CAM::DESTROY_CAM(g.cam, FALSE);
        });
        g.cam = -1;
    }
    sceneEnd();
    if (g.clip >= 0) guarded("clip stop", [] {
        const Clip& c = g.m->clips[g.clip];
        if (ENTITY::DOES_ENTITY_EXIST(g.ped)) TASK::STOP_ANIM_TASK(g.ped, int(c.dict), int(c.clip), 0.25f);
    });
    if (g.player) guarded("control back", [] {
        for (const int s : kControlSlots) vh::invoke<void>(kGiveControl, g.player, s, kControlTag);
    });
    if (g.m && g.m != g_near) guarded("clips away", [] { dropDicts(*g.m); });
    say("locker scene: %s; camera, scene, clip and control given back", why);
    g.clip = -1, g.player = 0, g.m = nullptr;
}
void fail(const char* why) {
    g.st.phase = Phase::Failed, g.st.reason = why, g.st.sceneCamera = false;
    say("locker scene: FAILED: %s", why);
    giveBack("after a failure");
}

void start() {
    if (g.hold && !vh::invoke<int>(kNoControlRequests)) {
        g.player = int(vh::invoke<uint32_t>(kPlayerId));
        if (g.player) for (const int s : kControlSlots) vh::invoke<void>(kTakeControl, g.player, s, kControlTag);
    }
    TASK::CLEAR_PED_TASKS(g.ped, TRUE, FALSE);
    ENTITY::SET_ENTITY_COORDS_NO_OFFSET(g.ped, vec(g.feet.x, g.feet.y, g.feet.z + kFeetToRoot), FALSE, FALSE, FALSE, 0.f);
    ENTITY::SET_ENTITY_HEADING(g.ped, g.heading);
    g.since = GetTickCount64();
    g.st.phase = Phase::Playing;
    if (g.m->wait <= 0) nextClip();
    if (!g.m->camera) return;
    if (g.route == Route::Clips || !sceneLoaded()) return camStart();
    const bool began = guarded("scene start", [] {
        alignas(16) uint64_t a[5] = {};
        const Vector3 rot = vec(0, 0, g.heading);
        memcpy(a, &g.origin, 16), memcpy(a + 2, &rot, 16);
        a[4] = 2;
        method(kSetOrigin, a, 5);
        method(kStart);
        g_scene.started = true;
    });
    say("locker scene: scene start %s", began ? "given" : "failed");
    if (!began) sceneEnd(), camStart();
}

void watchCamera() {
    if (!g_scene.started) return;
    const bool runs = sceneRuns();
    const float off = pictureOff();
    if (runs && off < 0.3f && !g.sceneSeen) {
        g.sceneSeen = g.st.sceneCamera = true;
        say("locker scene: the scene's own camera shows, %.2f m from the expected place, after %.2f s", off, g.st.seconds);
    }
    const bool never = !g.sceneSeen && g.st.seconds > kPictureLimit, over = g.sceneSeen && (!runs || off > 1.f);
    if (!never && !over) return;
    say("locker scene: scene running %d, time %.2f, picture %.2f m off: %s", int(runs), sceneTime(), off, never ? "its camera never showed" : "its camera is over");
    g.st.sceneCamera = false;
    if (g.route == Route::Scene) return sceneEnd();
    camStart();
    sceneEnd();
}

void step() {
    if (!ENTITY::DOES_ENTITY_EXIST(g.ped)) return fail("the player is gone");
    if (PED::IS_PED_RAGDOLL(g.ped)) return fail("the player fell");
    if (g.st.phase == Phase::Loading) {
        askDicts(*g.m);
        const bool clips = haveDicts(*g.m), scene = !g_scene.handle || sceneLoaded(), late = secondsSince(g.since) > kLoadLimit;
        if (late && !clips) return fail("the animation did not load");
        if (!clips || (!scene && !late)) return;
        say("locker scene: loaded after %.2f s (scene: %s)", secondsSince(g.since), !g_scene.handle ? "none" : scene ? "ready" : "late, left out");
        if (!scene) sceneEnd();
        return start();
    }
    g.st.seconds = secondsSince(g.since);
    if (g.clip < 0) {
        watchCamera();
        if (g.st.seconds < g.m->wait) return;
        nextClip();
    }
    const Clip& c = g.m->clips[g.clip];
    const float in = secondsSince(g.clipAt);
    if (!g.clipSeen && ENTITY::IS_ENTITY_PLAYING_ANIM(g.ped, int(c.dict), int(c.clip), 1)) {
        g.clipSeen = true;
        say("locker scene: clip %d plays, %.2f s after it was given", g.clip + 1, in);
    }
    if (!g.clipSeen && in > kBeginLimit) return fail("the animation never began");
    watchCamera();
    watchDoor();
    if (!g.looked && g.st.seconds > 1.f && g.m->camera) {
        g.looked = true;
        say("locker scene: after 1 s the picture is %.2f m from the planned camera, field of view %.1f", pictureOff(), CAM::GET_FINAL_RENDERED_CAM_FOV());
    }
    if (g.clip + 1 < countOf(*g.m) && in > c.seconds - kBlend) nextClip();
    if (g.st.seconds < g.m->show) return;
    g.st.phase = Phase::Finished, g.st.sceneCamera = false;
    giveBack("finished");
}
}

const Move& moveFor(Kind k) { return kMoves[size_t(k) < size_t(Kind::Count) ? size_t(k) : 0]; }
void setLog(void (*line)(const char*)) { g_log = line; }

void preload(const Move& m) {
    if (g_near != &m) {
        unload();
        g_near = &m;
        say("locker scene: loading \"%s\" ahead", m.name);
    }
    guarded("ask for clips", [] { askDicts(*g_near); });
    if (m.camera) sceneMake(m.scene);
}
bool ready() {
    static bool have;
    have = false;
    if (!g_near) return false;
    guarded("clips there?", [] { have = haveDicts(*g_near); });
    return have && (!g_scene.handle || sceneLoaded());
}
void unload() {
    abort();
    sceneEnd();
    if (!g_near) return;
    guarded("clips away", [] { dropDicts(*g_near); });
    g_near = nullptr;
}

bool begin(Entity ped, Vector3 origin, float heading, Entity locker, const Move& m, Route route, Shift extra, bool holdControl) {
    abort();
    g = Take{};
    if (!ped.valid() || !countOf(m)) return false;
    g.m = &m, g.ped = ped, g.locker = locker, g.origin = origin, g.heading = heading, g.route = route, g.hold = holdControl;
    g.feet = offset(origin, heading, m.standRight, m.standForward, 0);
    const Shot& s = m.shot;
    const float back = m.shift.distance + extra.distance, up = m.shift.height + extra.height, side = m.shift.side + extra.side;
    g.eye = eyeOf(m, g.feet, heading, extra);
    g.look = offset(g.eye, heading, s.dirRight, s.dirForward, s.dirUp);

    const bool moved = back != 0 || up != 0 || side != 0;
    if (route == Route::Auto && (moved || !m.scene)) g.route = Route::Clips;
    g.st.phase = Phase::Loading, g.since = GetTickCount64();
    say("locker scene: begin \"%s\", origin %.2f %.2f %.2f, heading %.2f, player to %.2f %.2f, way %s, locker %d", m.name, origin.x, origin.y,
        origin.z, heading, g.feet.x, g.feet.y, g.route == Route::Clips ? "our camera" : "the game's scene", int(locker.valid()));
    if (g.route == Route::Clips) sceneEnd();
    else if (m.camera) sceneMake(m.scene);
    return update().phase != Phase::Failed;
}
State update() {
    if ((g.st.phase == Phase::Loading || g.st.phase == Phase::Playing) && !guarded("update", step)) fail("a fault in the take");
    return g.st;
}
int camera() { return g.cam; }
Vector3 eyeOf(const Move& m, Vector3 feet, float heading, Shift extra) {
    return offset(feet, heading, m.shot.right + m.shift.side + extra.side, m.shot.forward + m.shift.distance + extra.distance, m.shot.up + m.shift.height + extra.height);
}
void abort() {
    if (g.st.phase != Phase::Loading && g.st.phase != Phase::Playing) return;
    g.st.phase = Phase::Idle, g.st.sceneCamera = false;
    giveBack("aborted");
}

Vector3 originFromStand(const Move& m, Vector3 feet, float heading) { return offset(feet, heading, -m.standRight, -m.standForward, 0); }
Vector3 lockerPlace(Vector3 o, float h) { return offset(o, h, 0.1744f, 0.5061f, 0); }
Vector3 originFromLocker(Vector3 p, float h) { return offset(p, h, -0.1744f, -0.5061f, 0); }
}
