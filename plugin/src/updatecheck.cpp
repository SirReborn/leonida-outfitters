// Wardrobe Studio: is a newer release out? All rights reserved.

// Once per game start one question goes to GitHub: where does the page "latest release" of this mod lead to? The answer is an
// address that ends in the version (betas are never "latest"). Nothing is downloaded, nothing is written, nothing about the player
// or the game is sent: only this mod's name and version. No answer = nothing is said. [Updates] check = 0 switches it off.
// The idea of asking on a thread that holds our module, and leaving the answer to the game's side: Kerosene (MIT).
#include "updatecheck.h"

#include <winsock2.h>
#include <windows.h>
#include <winhttp.h>

#include <atomic>

#include "common.h"
#include "config.h"
#include "ui.h"
#include "updatelogic.h"

namespace updatecheck {
namespace {
constexpr const wchar_t* kHost = L"github.com";
constexpr const wchar_t* kPage = L"/SirReborn/leonida-outfitters/releases/latest";
constexpr uint64_t kLoadingScreen = 0x6F9A64F38E2B40A7ull;
constexpr uint64_t kFadedOut = 0x20D007B80AB8D37Full;
constexpr uint64_t kCutscene = 0x5729033625EDA6F2ull;
constexpr uint64_t kCalmMs = 5000, kShowMs = 12000, kLookMs = 500;

enum State { kIdle, kAsking, kAnswered, kDone };
std::atomic<int> g_state{kIdle};
char g_address[512] = {};

void ask() {
    HINTERNET web = WinHttpOpen(L"LeonidaOutfitters/" WS_VERSION L" (update check)", WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY, WINHTTP_NO_PROXY_NAME, WINHTTP_NO_PROXY_BYPASS, 0);
    if (!web) return;
    WinHttpSetTimeouts(web, 4000, 4000, 4000, 6000);
    HINTERNET host = WinHttpConnect(web, kHost, INTERNET_DEFAULT_HTTPS_PORT, 0);
    HINTERNET page = host ? WinHttpOpenRequest(host, L"HEAD", kPage, nullptr, WINHTTP_NO_REFERER, WINHTTP_DEFAULT_ACCEPT_TYPES, WINHTTP_FLAG_SECURE) : nullptr;
    if (page) {
        DWORD off = WINHTTP_DISABLE_REDIRECTS | WINHTTP_DISABLE_COOKIES;
        wchar_t to[512] = {};
        DWORD size = sizeof to;
        if (WinHttpSetOption(page, WINHTTP_OPTION_DISABLE_FEATURE, &off, sizeof off) &&
            WinHttpSendRequest(page, WINHTTP_NO_ADDITIONAL_HEADERS, 0, WINHTTP_NO_REQUEST_DATA, 0, 0, 0) && WinHttpReceiveResponse(page, nullptr) &&
            WinHttpQueryHeaders(page, WINHTTP_QUERY_LOCATION, WINHTTP_HEADER_NAME_BY_INDEX, to, &size, WINHTTP_NO_HEADER_INDEX))
            for (size_t i = 0; to[i] && i + 1 < sizeof g_address; ++i) g_address[i] = to[i] < 128 ? char(to[i]) : '?';
        WinHttpCloseHandle(page);
    }
    if (host) WinHttpCloseHandle(host);
    WinHttpCloseHandle(web);
}

DWORD WINAPI askThread(void* module) {
    ask();
    g_state = kAnswered;
    FreeLibraryAndExitThread(static_cast<HMODULE>(module), 0);
}
bool yes(uint64_t native) { return (vh::invoke<uint64_t>(native) & 0xFF) != 0; }
bool calm() { return !yes(kLoadingScreen) && !yes(kFadedOut) && !yes(kCutscene) && ws::exists(ws::me()); }
}

void start() {
    if (!cfg::updateCheck || g_state != kIdle) return;
    HMODULE held = nullptr;
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS, reinterpret_cast<LPCWSTR>(&askThread), &held)) return;
    g_state = kAsking;
    if (HANDLE thread = CreateThread(nullptr, 0, askThread, held, 0, nullptr)) CloseHandle(thread);
    else g_state = kDone, FreeLibrary(held);
}

void tick() {
    if (g_state != kAnswered) return;
    static std::string version;
    static uint64_t next = 0, calmSince = 0;
    const uint64_t t = ws::now();
    if (version.empty()) {
        version = updatelogic::newer(g_address, WS_VERSION);
        if (version.empty()) {
            ws::detail("update check: %s", g_address[0] ? "nothing newer" : "no answer");
            g_state = kDone;
            return;
        }
    }
    if (t < next) return;
    next = t + kLookMs;
    if (!calm()) { calmSince = 0; return; }
    if (!calmSince) calmSince = t;
    if (t - calmSince < kCalmMs) return;
    g_state = kDone;
    const std::string text = ws::fmt("**Leonida Outfitters** [[leonidaoutfitters]] version **%s** is out.\nYou have **%s**. Get the new one on **GitHub** [[github]]", version.c_str(), WS_VERSION);
    ws::log("update check: version %s is out, the message is shown", version.c_str());
    ui::toastFor(text, kShowMs);
}
}
