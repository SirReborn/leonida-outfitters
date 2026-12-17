// Wardrobe Studio: one running copy per game. All rights reserved.
// Some launchers load every .asi in the mods folder themselves, beside ViceHook (LARP More Better does), so the game holds
// two copies of this plugin. Both would change the same game scripts. The first copy takes a mark named after the game's
// process and runs; any other copy waits, and takes over only when the first one is unloaded.
#pragma once
#include <windows.h>

#include <atomic>
#include <cwchar>

namespace instance {
inline std::atomic<HANDLE> g_mark{nullptr};

inline bool running() { return g_mark.load() != nullptr; }

inline bool claim() {
    if (running()) return true;
    wchar_t name[64];
    swprintf_s(name, L"Local\\WardrobeStudio-running-%lu", GetCurrentProcessId());
    const HANDLE h = CreateMutexW(nullptr, FALSE, name);
    const DWORD error = GetLastError();
    if (!h) return false;
    if (error == ERROR_ALREADY_EXISTS) { CloseHandle(h); return false; }
    g_mark = h;
    return true;
}

inline void release() {
    if (const HANDLE h = g_mark.exchange(nullptr)) CloseHandle(h);
}
}
