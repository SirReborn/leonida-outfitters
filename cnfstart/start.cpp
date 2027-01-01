// Leonida Outfitters on CNF 2 (0-WardrobeStudioCnf.asi, VISE's plugins folder; the setup puts it there for cnf.exe only).
// cnf.exe loads no mods itself. VISE starts beside it and loads the .asi files of its plugins folder, but no .dll of a mods
// folder, so nobody would load WardrobeStudioArchives.dll and the game would read its own archives: no clothes of ours.
// VISE (1.0.0 or newer) calls vise_plugin_start_early as soon as the game is in memory, before the game opens an archive.
// That is all this file does. VISE SDK header: MIT, LICENSE-VISE.txt.
#include <windows.h>

#include <cstdio>
#include <cstdlib>
#include <cwchar>

#include "vise.h"

namespace {
enum { kNotAsked, kThere, kLoaded, kNoPath, kFailed } g_state = kNotAsked;
DWORD g_error = 0;

void loadHelper() {
    if (g_state != kNotAsked) return;
    if (GetModuleHandleW(L"WardrobeStudioArchives.dll")) { g_state = kThere; return; }
    g_state = kNoPath;
    HMODULE self = nullptr;
    wchar_t path[MAX_PATH];
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                            reinterpret_cast<LPCWSTR>(&loadHelper), &self)) return;
    const DWORD n = GetModuleFileNameW(self, path, MAX_PATH);
    if (!n || n >= MAX_PATH) return;
    for (int up = 0; up < 2; ++up) {
        wchar_t* cut = wcsrchr(path, L'\\');
        if (!cut) return;
        *cut = 0;
    }
    constexpr wchar_t kHelper[] = L"\\mods\\WardrobeStudioArchives.dll";
    if (wcslen(path) + _countof(kHelper) > MAX_PATH) return;
    wcscat_s(path, kHelper);
    if (LoadLibraryW(path)) g_state = kLoaded;
    else { g_state = kFailed; g_error = GetLastError(); }
}
}

extern "C" __declspec(dllexport) void VISE_CALL vise_plugin_start_early(const vise_target_image_info_v1*) { loadHelper(); }

VISE_PLUGIN_ENTRY(const vise_host_api_v1* host, vise_plugin_info_v1* info) {
    if (!host || !info) return VISE_ERR_INVALID_ARG;
    if (host->abi_major != VISE_ABI_MAJOR) return VISE_ERR_ABI_MISMATCH;
    *info = {};
    info->size = sizeof *info;
    info->abi_major = VISE_ABI_MAJOR;
    info->abi_minor = 6;
#define VIEW(s) {s, sizeof(s) - 1}
    info->name = VIEW("Leonida Outfitters starter for CNF");
    info->version = VIEW("1.0");
    info->author = VIEW("the Leonida Outfitters authors");
    char t[160];
    int n = 0;
    if (g_state == kLoaded || g_state == kThere) n = snprintf(t, sizeof t, "Leonida Outfitters: the archive part is loaded");
    else if (g_state == kNotAsked) n = snprintf(t, sizeof t, "Leonida Outfitters: VISE gave no early start, so the added clothes are missing (VISE too old, or enable_plugin_watch is on in vise.ini)");
    else n = snprintf(t, sizeof t, "Leonida Outfitters: mods\\WardrobeStudioArchives.dll was not loaded (error %lu), so the added clothes are missing", g_error);
    const bool good = g_state == kLoaded || g_state == kThere;
    if (n > 0) host->log(host->ctx, good ? VISE_LOG_INFO : VISE_LOG_WARN, {t, size_t(n < int(sizeof t) ? n : int(sizeof t) - 1)});
    return VISE_OK;
}
