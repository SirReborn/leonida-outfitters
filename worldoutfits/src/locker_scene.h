// World outfits (Wardrobe Studio, Immersive version): the locker that opens. All rights reserved.
#pragma once
#include <cstdint>

#include "types.h"

namespace locker_scene {

struct Clip { uint32_t dict, clip; float seconds, blend = 0; };

struct Shot { float right, forward, up, dirRight, dirForward, dirUp, fov; };

struct Shift { float distance = 0, height = 0, side = 0; };

struct Move {
    const char* name;
    Clip clips[3];
    float show;
    bool camera;
    Shot shot;
    Shift shift;
    float standRight, standForward;
    uint32_t scene;
    Clip door;
    float wait = 0;
};

enum class Kind { LockerLeft, LockerRight, Rack, Shelf, FloorBag, Suitcase, Counter, TrashCan, Scuba, SwimBag, ReachShelf, ReachCabinet, CaseLow, CartDown, Count };
const Move& moveFor(Kind k);

enum class Route { Auto, Scene, Clips };
enum class Phase { Idle, Loading, Playing, Finished, Failed };
struct State {
    Phase phase = Phase::Idle;
    float seconds = 0;
    const char* reason = "";
    bool sceneCamera = false;
};

void setLog(void (*line)(const char*));

void preload(const Move& m);
bool ready();
void unload();

bool begin(Entity ped, Vector3 origin, float heading, Entity locker, const Move& m, Route route = Route::Auto,
           Shift extra = {}, bool holdControl = true);
State update();
Vector3 eyeOf(const Move& m, Vector3 feet, float heading, Shift extra);
int camera();
void abort();

Vector3 originFromStand(const Move& m, Vector3 feet, float heading);
Vector3 lockerPlace(Vector3 origin, float heading);
Vector3 originFromLocker(Vector3 lockerPos, float lockerHeading);
}
