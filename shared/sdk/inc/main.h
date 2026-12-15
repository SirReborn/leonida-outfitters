// Plugin SDK for our four plugins: the ViceHook SDK (MIT, (c) 2026 Ethan Aldrich, from the Wardrobe Studio fork's
// sdk\inc\main.h) cut down to the functions EVERY ViceHook.dll players have exports (upstream 0.6.1+, Kerosene's
// larp-support build, VISE 0.5.x's copy: ..\lib\ViceHook-common.def, the import library is built from it), plus
// UiKit.dll (..\..\uikit.h) for the overlay and the input blocks.
//
// The names plugins have always called (drawRoundRect, measureText, blockGameKey, getPadKind ...) stay: they are
// inline here and call UiKit, so no plugin source changes. drawRect, drawText, createTexture, drawImage,
// blockGameInput and getPadState are in every ViceHook.dll too, but they go to UiKit as well: two overlay windows
// cannot interleave, so everything a plugin draws must be in one window (UiKit's), and UiKit's pad read is the one
// its own pad block never touches.
//
// Offline tools (animmenu\tests, worldbuilder\tests) still build against the fork's own SDK and overlay.cpp.
#pragma once
#include <windows.h>
#include <cstdint>
#include "types.h"
#include "../../uikit.h"

#ifdef VICEHOOK_BUILDING
#define VH_API extern "C" __declspec(dllexport)
#else
#define VH_API extern "C" __declspec(dllimport)
#endif

// ---- Scripts (ViceHook) -------------------------------------------------------
// A script's main function runs as a fiber on the game's script update thread. It must loop forever and WAIT every
// iteration.
VH_API void scriptRegister(HMODULE module, void (*main)());
VH_API void scriptUnregister(HMODULE module);
// Gives the frame back to the game; resumes after at least `ms` milliseconds (0 = next frame).
VH_API void scriptWait(DWORD ms);
// WAIT ends the script's UiKit frame first (what it drew is shown, its input blocks go live), as ViceHook ended its
// overlay frame at the end of each tick.
inline void uiWait(DWORD ms) {
    uiFrame();
    scriptWait(ms);
}
#define WAIT(ms) uiWait(ms)

// ---- Natives (ViceHook) -------------------------------------------------------
VH_API void nativeInit(uint64_t id);
VH_API void nativePush64(uint64_t cell);
VH_API uint64_t* nativeCall();
VH_API BOOL nativeExists(uint64_t id);

// ---- Keyboard (ViceHook) ------------------------------------------------------
typedef void (*KeyboardHandler)(DWORD key, WORD repeats, BYTE scanCode, BOOL isExtended,
                                BOOL isWithAlt, BOOL wasDownBefore, BOOL isUpNow);
VH_API void keyboardHandlerRegister(KeyboardHandler handler);
VH_API void keyboardHandlerUnregister(KeyboardHandler handler);

// ---- Input blocks and pads (UiKit) --------------------------------------------
#define VH_BLOCK_KEYBOARD UI_BLOCK_KEYBOARD
#define VH_BLOCK_PAD_NAV UI_BLOCK_PAD_NAV
#define VH_PAD_LT UI_PAD_LT
#define VH_PAD_RT UI_PAD_RT
typedef UiPadState VhPadState;
inline void blockGameInput(uint32_t what) { uiBlockGameInput(what); }
inline void blockGameKey(int vk) { uiBlockGameKey(vk); }
inline void blockGamePad(uint32_t buttons) { uiBlockGamePad(buttons); }
inline BOOL getPadState(VhPadState* out) { return uiGetPadState(out); }
inline int getPadKind() { return uiGetPadKind(); }

// ---- Overlay (UiKit) ----------------------------------------------------------
inline void drawRect(float x, float y, float w, float h, uint32_t rgba) { uiDrawRect(x, y, w, h, rgba); }
inline void drawText(const char* utf8, float x, float y, float size, uint32_t rgba, int align) {
    uiDrawText(utf8, x, y, size, rgba, align);
}
inline int createTexture(const char* utf8Path) { return uiCreateTexture(utf8Path); }
inline void drawImage(int texture, float x, float y, float w, float h, float opacity) {
    uiDrawImage(texture, x, y, w, h, opacity);
}
inline void drawRoundRect(float x, float y, float w, float h, float radius, uint32_t rgba) {
    uiDrawRoundRect(x, y, w, h, radius, rgba);
}
inline void drawRoundRectOutline(float x, float y, float w, float h, float radius, float thickness, uint32_t rgba) {
    uiDrawRoundRectOutline(x, y, w, h, radius, thickness, rgba);
}
inline void drawGradient(float x, float y, float w, float h, float radius, uint32_t from, uint32_t to,
                         float angleDegrees) {
    uiDrawGradient(x, y, w, h, radius, from, to, angleDegrees);
}
inline void drawCircle(float cx, float cy, float radius, float thickness, uint32_t rgba) {
    uiDrawCircle(cx, cy, radius, thickness, rgba);
}
inline void drawLine(float x1, float y1, float x2, float y2, float thickness, uint32_t rgba) {
    uiDrawLine(x1, y1, x2, y2, thickness, rgba);
}
inline void drawPolygon(const float* xy, int points, uint32_t rgba) { uiDrawPolygon(xy, points, rgba); }
inline void drawShadow(float x, float y, float w, float h, float radius, float blur, uint32_t rgba) {
    uiDrawShadow(x, y, w, h, radius, blur, rgba);
}
inline void drawImageEx(int texture, float x, float y, float w, float h, float opacity, float radius) {
    uiDrawImageEx(texture, x, y, w, h, opacity, radius);
}
inline void drawTextEx(const char* utf8, float x, float y, float size, uint32_t rgba, int align, const char* font,
                       int weight, int stretch, float maxWidth) {
    uiDrawTextEx(utf8, x, y, size, rgba, align, font, weight, stretch, maxWidth);
}
#define VH_OUTLINE_NO_HOLES UI_OUTLINE_NO_HOLES
inline void drawTextOutline(const char* utf8, float x, float y, float size, float thickness, uint32_t stroke,
                            uint32_t fill, int align, const char* font, int weight, int stretch, int flags) {
    uiDrawTextOutline(utf8, x, y, size, thickness, stroke, fill, align, font, weight, stretch, flags);
}
inline float measureText(const char* utf8, float size, const char* font, int weight, int stretch) {
    return uiMeasureText(utf8, size, font, weight, stretch);
}
inline BOOL loadFont(const char* utf8Path) { return uiLoadFont(utf8Path); }
inline void pushTransform(float rotateDegrees, float skewXDegrees, float cx, float cy) {
    uiPushTransform(rotateDegrees, skewXDegrees, cx, cy);
}
inline void popTransform() { uiPopTransform(); }
inline void pushClip(float x, float y, float w, float h, float radius) { uiPushClip(x, y, w, h, radius); }
inline void popClip() { uiPopClip(); }
inline void getOverlaySize(int* width, int* height) { uiGetOverlaySize(width, height); }

// ---- Notifications (ViceHook's own toast, in ViceHook's window) ---------------
VH_API void showNotification(const char* utf8);

// ---- Spawning (ViceHook) ------------------------------------------------------
VH_API BOOL spawnObject(uint64_t modelKey, Vector3 pos, Object* out);
VH_API BOOL spawnVehicle(uint64_t modelKey, Vector3 pos, float heading, Vehicle* out);
VH_API BOOL spawnPed(uint64_t modelKey, Vector3 pos, float heading, Ped* out);

// ---- Misc (ViceHook) ----------------------------------------------------------
// The game executable's PE timestamp (1794606036 = Xbox Series 1.0.2.1).
VH_API uint32_t getGameVersion();
// The loader's own version, 0xMMmmpp.
VH_API uint32_t getHookVersion();
// Writes a line to ViceHook.log.
VH_API void logLine(const char* utf8);
// Address of the mapped game image.
VH_API void* getGameBase();
