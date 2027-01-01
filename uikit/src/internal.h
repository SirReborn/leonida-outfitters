// UiKit internals shared by its source files.
#pragma once
#include <windows.h>

#include <cstdint>
#include <string>

#define UIKIT_VERSION 0x010105u
#define UIKIT_VERSION_STRING "1.1.5"  // 1.1.5: Kerosene's pad filter stays whole after a pad block (issue 52). 1.1.4: PlayStation pads under VODKA, sticks can be blocked (1.1.3 was never released). 1.1.2: uiKeyDown. 1.1.1: Direct2D made at the first paint, not at DllMain

// A line in the loader's log (ViceHook.dll's logLine, looked up at run time: every ViceHook.dll has it, and UiKit
// imports nothing from it), prefixed "UiKit: ". Without a loader: OutputDebugString only. Any thread.
void ukLog(const char* fmt, ...);
// UiKit.dll's own folder, no trailing backslash.
const std::wstring& ukDir();
// A path for the log: relative to UiKit's folder (the mods folder) when it is below it, else only the file name.
std::string ukShowPath(const std::wstring& path);
std::wstring ukWide(const char* utf8);
std::string ukUtf8(const std::wstring& s);
// The module a code address belongs to, or null. Takes the loader lock: never call it while holding a UiKit lock.
HMODULE ukModuleOf(const void* address);
// The mapped game image (the largest module of 64 MB or more), or null.
uint8_t* ukGameImage();

// overlay.cpp
void overlayStart();
void overlayModuleLoaded(HMODULE m);
void overlayModuleUnloaded(HMODULE m);
// input.cpp: installs the keyboard / pad detours the first time a block is asked (outside any UiKit lock), so they
// sit on top of a loader's own (installed when the loader started) and the loader's own reads stay unblocked.
void inputWant(bool keys, bool pads);
// The blocks of every script, merged (overlay.cpp keeps the planes; input.cpp's detours read these).
void inputSetBlocks(uint32_t block, uint32_t pad, const uint64_t keys[4]);

// screen.cpp: this program is CNF 2 (cnf.exe).
bool ukCnf();
// screen.cpp: an unloaded mod's menus close (one menu at a time). Under the loader lock.
void screenModuleUnloaded(HMODULE m);
