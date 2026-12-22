// ViceHook SDK: the functions ViceHook.dll exports to plugins (.asi).
//
// The shape follows Script Hook V's SDK on purpose: register a script, loop
// with WAIT, call natives by their 64-bit id. Link against ViceHook.lib.
#pragma once
#include <windows.h>
#include <cstdint>
#include "types.h"

#ifdef VICEHOOK_BUILDING
#define VH_API extern "C" __declspec(dllexport)
#else
#define VH_API extern "C" __declspec(dllimport)
#endif

// ---- Scripts --------------------------------------------------------------
// A script's main function runs as a fiber on the game's script update
// thread. It must loop forever and call scriptWait() every iteration.
VH_API void scriptRegister(HMODULE module, void (*main)());
VH_API void scriptUnregister(HMODULE module);
// Gives the frame back to the game; resumes after at least `ms` milliseconds
// (0 = next frame). Only valid inside a script's main fiber.
VH_API void scriptWait(DWORD ms);
#define WAIT(ms) scriptWait(ms)

// ---- Natives --------------------------------------------------------------
// Natives are called by their 64-bit id (see natives.h). Only from a script
// fiber. nativeCall returns the result cells (up to 16).
VH_API void nativeInit(uint64_t id);
VH_API void nativePush64(uint64_t cell);
VH_API uint64_t* nativeCall();
// TRUE when the id was found in the running game.
VH_API BOOL nativeExists(uint64_t id);

// ---- Keyboard and pad -----------------------------------------------------
// Called on the script thread for each key transition while the game window
// has focus. Same signature as Script Hook V's KeyboardHandler. Xbox pad
// buttons (XInput, any slot) arrive here too, as VK_GAMEPAD_A ... VK_GAMEPAD_VIEW
// (winuser.h): A B X Y, the shoulders, the triggers, the d-pad, Menu and View.
// No keys reach plugins while ViceHook's console is open.
typedef void (*KeyboardHandler)(DWORD key, WORD repeats, BYTE scanCode, BOOL isExtended,
                                BOOL isWithAlt, BOOL wasDownBefore, BOOL isUpNow);
VH_API void keyboardHandlerRegister(KeyboardHandler handler);
VH_API void keyboardHandlerUnregister(KeyboardHandler handler);
// Keeps input from the game for this frame: call it every frame you need it
// (it lapses on its own). The game reads the keyboard through VIctory / larp
// (GetAsyncKeyState) and pads through XInput or, under larp, GameInput (any
// pad larp supports, PlayStation ones included); all of them can be blocked.
// VH_BLOCK_KEYBOARD: every key. VH_BLOCK_PAD_NAV: the d-pad, A and B.
#define VH_BLOCK_KEYBOARD 1
#define VH_BLOCK_PAD_NAV 2
VH_API void blockGameInput(uint32_t what);
// One key only (a VK_* code), so the rest (WASD, the mouse) still reach the game.
VH_API void blockGameKey(int vk);
// Pad buttons: XINPUT_GAMEPAD_* bits, plus these two for the triggers.
#define VH_PAD_LT 0x10000
#define VH_PAD_RT 0x20000
VH_API void blockGamePad(uint32_t buttons);
// Every connected pad merged (XInput's and larp's GameInput pads), never
// blocked, whether or not the game is in front. Same layout as XINPUT_GAMEPAD.
// FALSE when no pad is connected.
typedef struct VhPadState {
    WORD buttons;  // XINPUT_GAMEPAD_*
    BYTE leftTrigger, rightTrigger;
    SHORT lx, ly, rx, ry;
} VhPadState;
VH_API BOOL getPadState(VhPadState* out);
// The pad in use: 0 none, 1 Xbox (or unknown), 2 PlayStation. For button prompts.
VH_API int getPadKind();

// ---- Overlay drawing ------------------------------------------------------
// GTA VI has no script drawing natives, so ViceHook draws a 2D overlay on top
// of the game window. Coordinates are 0..1 of the window, origin top left.
// Draw every frame you want it shown; the list is cleared each frame.
// rgba = 0xRRGGBBAA (alpha 0 = skip, anything else is drawn).
VH_API void drawRect(float x, float y, float w, float h, uint32_t rgba);
// size: text height as a fraction of window height. align: 0 left, 1 centre, 2 right.
VH_API void drawText(const char* utf8, float x, float y, float size, uint32_t rgba, int align);
// A PNG, JPEG, BMP, GIF or TIFF file; a relative path is relative to ViceHook's
// folder. Returns a texture id for drawImage, or -1 when the file isn't there.
// Load once, draw every frame.
VH_API int createTexture(const char* utf8Path);
// h <= 0 keeps the image's aspect ratio. opacity 0..1.
VH_API void drawImage(int texture, float x, float y, float w, float h, float opacity);
// A message in the top right corner for a few seconds; up to five stack.
// Any thread.
VH_API void showNotification(const char* utf8);

// ---- Overlay drawing, 0.6 (Wardrobe Studio fork) --------------------------
// Same coordinates as above. Radii, stroke thickness and blur are fractions of
// the window HEIGHT (like text size), so circles and corners stay round.
// Everything is anti-aliased and drawn in call order.
VH_API void drawRoundRect(float x, float y, float w, float h, float radius, uint32_t rgba);
// The stroke stays inside the box.
VH_API void drawRoundRectOutline(float x, float y, float w, float h, float radius, float thickness, uint32_t rgba);
// A linear gradient from `from` to `to`; angle 0 = left to right, 90 = top to bottom. radius 0 = square corners.
VH_API void drawGradient(float x, float y, float w, float h, float radius, uint32_t from, uint32_t to,
                         float angleDegrees);
// Centre cx, cy; thickness 0 = filled, else a ring of that thickness (inside the radius).
VH_API void drawCircle(float cx, float cy, float radius, float thickness, uint32_t rgba);
// Round caps.
VH_API void drawLine(float x1, float y1, float x2, float y2, float thickness, uint32_t rgba);
// A filled polygon: xy holds `points` x, y pairs (window fractions).
VH_API void drawPolygon(const float* xy, int points, uint32_t rgba);
// A soft shadow around a rounded box, `blur` wide, drawn only outside the box (a see-through box on top stays
// clean). Draw it before the box.
VH_API void drawShadow(float x, float y, float w, float h, float radius, float blur, uint32_t rgba);
// drawImage with rounded corners.
VH_API void drawImageEx(int texture, float x, float y, float w, float h, float opacity, float radius);
// drawText with a font: font = family name (installed, or added with loadFont; null = Segoe UI), weight 100-900
// (0 = 600, drawText's semibold), stretch 1-9 (0 = 5 normal; 3 = condensed). maxWidth > 0 cuts the text with "..."
// at that width (window widths); with align 1 the text is centred on x within it.
VH_API void drawTextEx(const char* utf8, float x, float y, float size, uint32_t rgba, int align, const char* font,
                       int weight, int stretch, float maxWidth);
// Outlined text (a logo): the letters' outline stroked `thickness` thick (window heights, centred on the edge),
// filled with `fill` first when its alpha is not 0. x, y, size, align, font, weight and stretch as drawTextEx (one
// line, no maxWidth). flags: VH_OUTLINE_NO_HOLES drops the inner contours (the holes of O, R, B...), so each letter is
// one silhouette. The shapes are built once and cached on the overlay thread.
#define VH_OUTLINE_NO_HOLES 1
VH_API void drawTextOutline(const char* utf8, float x, float y, float size, float thickness, uint32_t stroke,
                            uint32_t fill, int align, const char* font, int weight, int stretch, int flags);
// The width drawTextEx would draw, as a fraction of the window width. Script thread.
VH_API float measureText(const char* utf8, float size, const char* font, int weight, int stretch);
// Adds a .ttf / .otf file for drawTextEx (a relative path is relative to ViceHook's folder). Use its family name.
VH_API BOOL loadFont(const char* utf8Path);
// Everything drawn until popTransform is skewed (x, degrees) and then rotated (degrees) around cx, cy. Nests.
VH_API void pushTransform(float rotateDegrees, float skewXDegrees, float cx, float cy);
VH_API void popTransform();
// Everything drawn until popClip shows only inside this rounded box (under the current transform). Nests.
VH_API void pushClip(float x, float y, float w, float h, float radius);
VH_API void popClip();
// The game window's client size in pixels (what 0..1 maps to).
VH_API void getOverlaySize(int* width, int* height);

// ---- Spawning -------------------------------------------------------------
// Creates an object, vehicle or ped and waits for it (a few frames): only from a script fiber, as it calls
// scriptWait. Model keys are the game's 64-bit keys (GET_ENTITY_MODEL in the console shows one), not 32-bit
// hashes. FALSE when the game refused it or this game build is unknown; ViceHook.log says why.
VH_API BOOL spawnObject(uint64_t modelKey, Vector3 pos, Object* out);
VH_API BOOL spawnVehicle(uint64_t modelKey, Vector3 pos, float heading, Vehicle* out);
VH_API BOOL spawnPed(uint64_t modelKey, Vector3 pos, float heading, Ped* out);

// ---- Story ----------------------------------------------------------------
// Runs the story cheat "playercash" (+$250,000; the carried cash stops at its cap). From a script fiber. FALSE when
// it did not run (unknown game build, no cheat object yet); ViceHook.log says why. Newer than ViceHook 0.4.0: a
// plugin that should also run under older builds looks it up with GetProcAddress.
VH_API BOOL addStoryCash();

// ---- Misc -----------------------------------------------------------------
// The game executable's PE timestamp (1794606036 = Xbox Series 1.0.2.1).
VH_API uint32_t getGameVersion();
// ViceHook's own version, 0xMMmmpp.
VH_API uint32_t getHookVersion();
// Writes a line to ViceHook.log.
VH_API void logLine(const char* utf8);
// Address of the mapped game image (for advanced plugins).
VH_API void* getGameBase();
