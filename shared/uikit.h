// uikit.h: UiKit.dll, the drawing and input helper our plugins (Reborn, Animation menu, Wardrobe Studio, World
// Builder) ship beside them in the mods folder. Plugins import from the player's ViceHook.dll only the functions
// every ViceHook.dll has (upstream, Kerosene's build, VISE's copy: sdk\ViceHook-common.def) and take the overlay
// (shapes, fonts, text, images) and the input blocks / pad state from here, so they run on any of those loaders.
//
// UiKit never imports ViceHook.dll. It draws in its own click-through, layered, topmost window over the game window
// (Direct2D / DirectWrite, the same method and code as the ViceHook fork's overlay, MIT, see uikit\NOTICE.md) and
// keeps each script's draw list apart: a script's list is replaced when that script calls uiFrame() (the SDK's WAIT
// does it), and the lists are painted in the order the scripts first drew, so two plugins never mix.
//
// Coordinates, colours and sizes are the ViceHook SDK's: 0..1 of the window, origin top left; rgba = 0xRRGGBBAA;
// text size, radii, thickness and blur are fractions of the window HEIGHT.
#pragma once
#include <windows.h>
#include <cstdint>

#ifdef UIKIT_BUILDING
#define UIKIT_API extern "C" __declspec(dllexport)
#else
#define UIKIT_API extern "C" __declspec(dllimport)
#endif

// 0xMMmmpp, and the same as text ("1.1.0"). A plugin needs at least UIKIT_NEEDED. 1.1.0 added "one menu at a time"
// and "keys per layer" (below); every 1.0.0 export is unchanged, so plugins built for 1.0.0 run on 1.1.0. 1.1.2 added
// uiKeyDown, which plugins look up with uikitKeyDown() (below), so they still start on 1.1.0 and 1.1.1.
#define UIKIT_NEEDED 0x010100u
#define UIKIT_NEEDED_STRING "1.1.0"
UIKIT_API uint32_t uiVersion();
UIKIT_API const char* uiVersionString();

// ---- frame -----------------------------------------------------------------------------------------------------
// Ends the calling script's frame: what it drew since its last uiFrame becomes what is shown for it, and the input
// blocks it asked for become live (until its next uiFrame; all lapse 500 ms after the last one, so a script that
// stops never strands the player). Call it right before scriptWait (the SDK's WAIT does).
UIKIT_API void uiFrame();

// ---- drawing (one draw list per script; cleared at each uiFrame) ----------------------------------------------
UIKIT_API void uiDrawRect(float x, float y, float w, float h, uint32_t rgba);
// align: 0 left, 1 centre, 2 right.
UIKIT_API void uiDrawText(const char* utf8, float x, float y, float size, uint32_t rgba, int align);
UIKIT_API void uiDrawRoundRect(float x, float y, float w, float h, float radius, uint32_t rgba);
UIKIT_API void uiDrawRoundRectOutline(float x, float y, float w, float h, float radius, float thickness, uint32_t rgba);
UIKIT_API void uiDrawGradient(float x, float y, float w, float h, float radius, uint32_t from, uint32_t to,
                              float angleDegrees);
UIKIT_API void uiDrawCircle(float cx, float cy, float radius, float thickness, uint32_t rgba);
UIKIT_API void uiDrawLine(float x1, float y1, float x2, float y2, float thickness, uint32_t rgba);
UIKIT_API void uiDrawPolygon(const float* xy, int points, uint32_t rgba);
UIKIT_API void uiDrawShadow(float x, float y, float w, float h, float radius, float blur, uint32_t rgba);
UIKIT_API void uiDrawTextEx(const char* utf8, float x, float y, float size, uint32_t rgba, int align, const char* font,
                            int weight, int stretch, float maxWidth);
#define UI_OUTLINE_NO_HOLES 1
UIKIT_API void uiDrawTextOutline(const char* utf8, float x, float y, float size, float thickness, uint32_t stroke,
                                 uint32_t fill, int align, const char* font, int weight, int stretch, int flags);
UIKIT_API void uiPushTransform(float rotateDegrees, float skewXDegrees, float cx, float cy);
UIKIT_API void uiPopTransform();
UIKIT_API void uiPushClip(float x, float y, float w, float h, float radius);
UIKIT_API void uiPopClip();

// ---- images ----------------------------------------------------------------------------------------------------
// A PNG, JPEG, BMP, GIF or TIFF file; a relative path is relative to UiKit.dll's folder (the mods folder). Returns
// a texture id, or -1 when the file isn't there. Decoded on first draw. A texture belongs to the plugin that made
// it: freed with uiFreeTexture, or on its own when that plugin is unloaded (Insert reload). Ids are never reused.
UIKIT_API int uiCreateTexture(const char* utf8Path);
UIKIT_API void uiFreeTexture(int texture);
// h <= 0 keeps the image's aspect ratio. opacity 0..1. radius rounds the corners.
UIKIT_API void uiDrawImage(int texture, float x, float y, float w, float h, float opacity);
UIKIT_API void uiDrawImageEx(int texture, float x, float y, float w, float h, float opacity, float radius);

// ---- text ------------------------------------------------------------------------------------------------------
// The width uiDrawTextEx would draw, as a fraction of the window width.
UIKIT_API float uiMeasureText(const char* utf8, float size, const char* font, int weight, int stretch);
// Adds a .ttf / .otf file (relative: to UiKit.dll's folder). Use its family name. The same file twice is one font.
UIKIT_API BOOL uiLoadFont(const char* utf8Path);

// ---- window ----------------------------------------------------------------------------------------------------
// The game window's client size in pixels (what 0..1 maps to).
UIKIT_API void uiGetOverlaySize(int* width, int* height);
// UiKit's overlay window (null until it exists). For SetWindowDisplayAffinity and the like.
UIKIT_API HWND uiOverlayWindow();

// ---- input -----------------------------------------------------------------------------------------------------
// Blocks keep input from the game for the calling script's current frame (ask every frame you need it).
// UI_BLOCK_KEYBOARD: every key (GetAsyncKeyState). UI_BLOCK_PAD_NAV: the d-pad, A and B.
#define UI_BLOCK_KEYBOARD 1
#define UI_BLOCK_PAD_NAV 2
UIKIT_API void uiBlockGameInput(uint32_t what);
// One key (VK_*), so the rest still reach the game.
UIKIT_API void uiBlockGameKey(int vk);
// Is the key (VK_*) really down (1.1.2)? Read beneath every block above, so also for a key we keep from the game;
// 0 while another program is in front. Use this for your own keys, not the loader's key events: a loader may make
// those with the same GetAsyncKeyState the blocks answer (VISE 0.8.0 does, for every key on every frame). A blocked
// key is then reported as released one frame after it went down, and as a new press whenever a block lapses.
// Not in the import library: take it from uikitKeyDown(), which is null with an older UiKit.dll.
typedef int (*UiKeyDownFn)(int vk);
#ifdef UIKIT_BUILDING
UIKIT_API int uiKeyDown(int vk);
#endif
inline UiKeyDownFn uikitKeyDown() {  // not before uikitAvailable() (below) said yes: it loads UiKit.dll
    static const UiKeyDownFn fn = [] {
        const HMODULE m = GetModuleHandleW(L"UiKit.dll");
        return m ? reinterpret_cast<UiKeyDownFn>(reinterpret_cast<void*>(GetProcAddress(m, "uiKeyDown"))) : nullptr;
    }();
    return fn;
}
// Pad buttons: XINPUT_GAMEPAD_* bits, plus these two for the triggers.
#define UI_PAD_LT 0x10000
#define UI_PAD_RT 0x20000
UIKIT_API void uiBlockGamePad(uint32_t buttons);
// Every connected pad merged (XInput, the layer's GameInput, the layer's SDL 3 reads), never blocked by UiKit,
// whether or not the game is in front. XINPUT_GAMEPAD's layout. FALSE when no pad is connected.
typedef struct UiPadState {
    WORD buttons;  // XINPUT_GAMEPAD_*
    BYTE leftTrigger, rightTrigger;
    SHORT lx, ly, rx, ry;
} UiPadState;
UIKIT_API BOOL uiGetPadState(UiPadState* out);
// The pad in use: 0 none, 1 Xbox (or unknown), 2 PlayStation.
UIKIT_API int uiGetPadKind();

// ---- one menu at a time (1.1.0) --------------------------------------------------------------------------------
// Our mods' menus share the screen: only the newest open one has it. A mod registers its menu once, says when it opens
// and closes, and asks each frame whether it has the screen. A menu that is WAITING draws nothing, takes no input and
// keeps its state (page, selection, a held object parked); it gets the screen back when every newer menu closed, about
// 0.4 s later (so an Esc that closed the newer one reaches the game's pause menu first). A menu its mod closed while it
// was waiting does not come back. A mod's menus close by themselves when the mod is unloaded (Insert reload).
#define UI_MENU_NO_COVER 1  // while it has the screen no other menu opens over it (it holds a stand-in / scene)
#define UI_MENU_CAMERA 2    // it holds the game camera: it does not open while another such menu is open, nor that one
#define UI_MENU_CLOSED 0
#define UI_MENU_ACTIVE 1   // has the screen: draw, take input
#define UI_MENU_WAITING 2  // open, under a newer menu (or just coming back): draw nothing, take no input
// name: the mod's name as players see it ("Reborn"); the same name again (after a reload) gives the same id. 0 = bad name.
UIKIT_API int uiMenuRegister(const char* name, uint32_t flags);
// The menu opened, or its key was pressed while it waited: it takes the screen and the one that had it waits. 0 when
// refused: the menu on the screen can't be covered, or both hold the camera; the menu that has the screen then gets a
// notice to show ("Close Wardrobe Studio first to open World Builder") and the caller does not open.
UIKIT_API int uiMenuOpen(int id);
// The menu closed (also while it waited: then it stays closed).
UIKIT_API void uiMenuClose(int id);
// UI_MENU_CLOSED / UI_MENU_ACTIVE / UI_MENU_WAITING. Ask each frame.
UIKIT_API int uiMenuState(int id);
// The menu that has the screen (also while it is just coming back), 0 = none; its name into name (may be null).
// A mod whose menu is not on the screen does not act on its own keys while another of our menus is.
UIKIT_API int uiScreenOwner(char* name, int size);
// A refusal this menu should show to the player (once): 1 and the text, else 0.
UIKIT_API int uiMenuNotice(int id, char* buf, int size);

// ---- keys per layer (1.1.0) ------------------------------------------------------------------------------------
// One table for the four mods, so no default key is given twice and none is one the layer itself uses. Each mod's
// own settings file still wins over these defaults.
#define UI_LAYER_VICTORY 0  // VIctory and its forks, and anything not recognised
#define UI_LAYER_DARNER 1
#define UI_LAYER_LARP 2     // larp, LarpCity (CNF) and the forks that run as larp.exe
#define UI_LAYER_VODKA 3
UIKIT_API int uiLayer();               // by the game program's name, as Reborn has done
UIKIT_API const char* uiLayerName();   // "VIctory", "darner", "larp (CNF)", "Vodka"
#define UI_KEY_WORLDBUILDER 0
#define UI_KEY_ANIMMENU 1
#define UI_KEY_REBORN 2
#define UI_KEY_REBORN_CLEAN 3
#define UI_KEY_REBORN_GHOST 4
#define UI_KEY_REBORN_NOCLIP 5
#define UI_KEY_REBORN_FIRSTPERSON 6
#define UI_KEY_WARDROBE 7
#define UI_KEY_WARDROBE_REAPPLY 8
#define UI_KEY_COUNT 9
UIKIT_API int uiDefaultKey(int which);              // VK_* on this layer
UIKIT_API int uiDefaultKeyOn(int layer, int which); // on any layer (tests, the README table)
#define UI_KEY_FREE 0
#define UI_KEY_LAYER 1       // the layer's own key: pressing it does the layer's thing too; never ours
#define UI_KEY_LAYER_SOFT 2  // the layer's in some builds / documented without a seen clash: never a default, but a
                             // key the player picked is kept
UIKIT_API int uiLayerUsesKey(int vk, char* who, int size);              // who: "larp's settings menu" (may be null)
UIKIT_API int uiLayerUsesKeyOn(int layer, int vk, char* who, int size);
// Which UI_KEY_* default is vk on this layer, -1 none.
UIKIT_API int uiDefaultKeyOwner(int vk);

// For a plugin's DllMain: TRUE when UiKit.dll (UIKIT_NEEDED or newer) is loaded or could be loaded from the folder
// of ViceHook.dll. Plugins link UiKit.dll delay-loaded, so without it they start nothing (one log line) instead of
// failing to load. Uses no UiKit function itself.
inline BOOL uikitAvailable() {
    HMODULE m = GetModuleHandleW(L"UiKit.dll");
    wchar_t path[MAX_PATH];
    if (!m) {
        HMODULE vh = GetModuleHandleW(L"ViceHook.dll");
        DWORD n = vh ? GetModuleFileNameW(vh, path, MAX_PATH) : 0;
        if (n > 0 && n < MAX_PATH) {
            while (n > 0 && path[n - 1] != L'\\' && path[n - 1] != L'/') --n;
            if (n + 9 < MAX_PATH) {
                lstrcpyW(path + n, L"UiKit.dll");
                m = LoadLibraryW(path);
            }
        }
    }
    if (!m) {
        // VISE loads plain ASI plugins from its plugins folder very early, before VODKA loads the mods folder's
        // UiKit.dll, and VISE's own ViceHook.dll (its bridge) sits beside the game program, not next to UiKit.dll.
        // Look beside our own module and in the mods folders near it: VISE's plugins folder is one level below the
        // layer folder (flat) or under a `vise` folder beside the program: <here>\..\mods and <here>\..\..\mods.
        static const int anchor = 0;             // an address in this (the plugin's own) module
        HMODULE self = nullptr;
        if (GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                               reinterpret_cast<LPCWSTR>(&anchor), &self)) {
            DWORD n = GetModuleFileNameW(self, path, MAX_PATH);
            if (n > 0 && n < MAX_PATH) {
                while (n > 0 && path[n - 1] != L'\\' && path[n - 1] != L'/') --n;
                const wchar_t* tries[] = {L"UiKit.dll", L"..\\mods\\UiKit.dll", L"..\\..\\mods\\UiKit.dll"};
                for (const wchar_t* t : tries) {
                    if (n > 0 && n + DWORD(lstrlenW(t)) + 1 < MAX_PATH) {
                        lstrcpyW(path + n, t);
                        m = LoadLibraryW(path);
                        if (m) break;
                    }
                }
            }
        }
    }
    if (!m) return FALSE;
    typedef uint32_t (*VersionFn)();
    VersionFn v = reinterpret_cast<VersionFn>(GetProcAddress(m, "uiVersion"));
    return v && v() >= UIKIT_NEEDED;
}
