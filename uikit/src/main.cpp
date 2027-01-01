// UiKit.dll: the drawing and input helper of our plugins (see ..\..\shared\uikit.h). It pins itself at load (it is
// never unloaded, so the input detours it installs never point into freed code) and is told by Windows when a module
// unloads, so a plugin's draw lists and textures go with the plugin (Insert reload).
//
// Contains code adapted from ViceHook (MIT, (c) 2026 Ethan Aldrich): see ..\NOTICE.md.
#define UIKIT_BUILDING
#include <windows.h>
#include <winternl.h>
#include <psapi.h>

#include <cstdarg>
#include <cstdio>
#include <atomic>
#include <mutex>

#include "internal.h"
#include "../../shared/uikit.h"

namespace {

HMODULE g_self;
std::wstring g_dir;

using LogLineFn = void (*)(const char*);
std::atomic<LogLineFn> g_logLine{nullptr};

struct LdrNotifyData { ULONG flags; PCUNICODE_STRING fullName; PCUNICODE_STRING baseName; PVOID base; ULONG size; };
using LdrNotify = VOID(CALLBACK*)(ULONG reason, const LdrNotifyData* data, PVOID ctx);
using LdrRegister = NTSTATUS(NTAPI*)(ULONG flags, LdrNotify fn, PVOID ctx, PVOID* cookie);

// Under the loader lock: only UiKit's own short locks are taken here, and UiKit never calls into the loader while
// holding one of them.
VOID CALLBACK onDll(ULONG reason, const LdrNotifyData* d, PVOID) {
    if (!d || !d->base) return;
    if (reason == 1) overlayModuleLoaded(static_cast<HMODULE>(d->base));    // 1 = loaded
    if (reason == 2) {  // 2 = unloaded
        overlayModuleUnloaded(static_cast<HMODULE>(d->base));
        screenModuleUnloaded(static_cast<HMODULE>(d->base));
    }
}

}  // namespace

void ukLog(const char* fmt, ...) {
    char line[1024];
    int n = snprintf(line, sizeof line, "UiKit: ");
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(line + n, sizeof line - n, fmt, ap);
    va_end(ap);
    LogLineFn f = g_logLine.load();
    if (!f) {
        // Looked up each time until found: UiKit may be loaded before the loader.
        if (HMODULE vh = GetModuleHandleW(L"ViceHook.dll")) {
            f = reinterpret_cast<LogLineFn>(GetProcAddress(vh, "logLine"));
            g_logLine = f;
        }
    }
    if (f) f(line);
    OutputDebugStringA(line);
    OutputDebugStringA("\n");
}

const std::wstring& ukDir() { return g_dir; }

std::wstring ukWide(const char* utf8) {
    if (!utf8) return {};
    int n = MultiByteToWideChar(CP_UTF8, 0, utf8, -1, nullptr, 0);
    std::wstring s(n > 0 ? n - 1 : 0, L'\0');
    if (n > 1) MultiByteToWideChar(CP_UTF8, 0, utf8, -1, s.data(), n);
    return s;
}

std::string ukUtf8(const std::wstring& s) {
    int n = WideCharToMultiByte(CP_UTF8, 0, s.c_str(), -1, nullptr, 0, nullptr, nullptr);
    std::string out(n > 0 ? n - 1 : 0, '\0');
    if (n > 1) WideCharToMultiByte(CP_UTF8, 0, s.c_str(), -1, out.data(), n, nullptr, nullptr);
    return out;
}

std::string ukShowPath(const std::wstring& path) {
    const std::wstring& d = g_dir;
    if (path.size() > d.size() + 1 && _wcsnicmp(path.c_str(), d.c_str(), d.size()) == 0 &&
        (path[d.size()] == L'\\' || path[d.size()] == L'/'))
        return ukUtf8(path.substr(d.size() + 1));
    size_t cut = path.find_last_of(L"\\/");
    return ukUtf8(cut == std::wstring::npos ? path : path.substr(cut + 1));
}

HMODULE ukModuleOf(const void* address) {
    HMODULE m = nullptr;
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                            static_cast<LPCWSTR>(address), &m))
        return nullptr;
    return m;
}

// The build time in the header of the game's program (1.0.2.1). Size alone is not enough: cnf.exe takes 80 MB itself.
static bool isGame(const uint8_t* base) {
    MEMORY_BASIC_INFORMATION m;
    if (!VirtualQuery(base, &m, sizeof m) || m.State != MEM_COMMIT || (m.Protect & (PAGE_GUARD | PAGE_NOACCESS))) return false;
    __try {
        auto dos = reinterpret_cast<const IMAGE_DOS_HEADER*>(base);
        if (dos->e_magic != IMAGE_DOS_SIGNATURE || dos->e_lfanew <= 0 || dos->e_lfanew > 0x800) return false;
        auto nt = reinterpret_cast<const IMAGE_NT_HEADERS64*>(base + dos->e_lfanew);
        return nt->Signature == IMAGE_NT_SIGNATURE && nt->FileHeader.TimeDateStamp == 1794606036u;
    } __except (EXCEPTION_EXECUTE_HANDLER) {
        return false;
    }
}

uint8_t* ukGameImage() {
    static uint8_t* found = nullptr;
    if (found) return found;
    HMODULE mods[1024];
    DWORD need = 0;
    if (!EnumProcessModules(GetCurrentProcess(), mods, sizeof mods, &need)) return nullptr;
    // CNF 2 maps the game by hand at the address it is linked for: no module
    auto* linked = reinterpret_cast<uint8_t*>(0x140000000ull);
    if (isGame(linked)) return found = linked;
    const HMODULE program = GetModuleHandleW(nullptr);
    DWORD best = 0;
    for (DWORD i = 0; i < need / sizeof(HMODULE) && i < 1024; i++) {
        MODULEINFO mi{};
        if (!GetModuleInformation(GetCurrentProcess(), mods[i], &mi, sizeof mi)) continue;
        if (mods[i] == program && !isGame(static_cast<uint8_t*>(mi.lpBaseOfDll))) continue;
        if (mi.SizeOfImage >= (64u << 20) && mi.SizeOfImage > best) {
            best = mi.SizeOfImage;
            found = static_cast<uint8_t*>(mi.lpBaseOfDll);
        }
    }
    return found;
}

UIKIT_API uint32_t uiVersion() { return UIKIT_VERSION; }
UIKIT_API const char* uiVersionString() { return UIKIT_VERSION_STRING; }

BOOL APIENTRY DllMain(HMODULE module, DWORD reason, LPVOID) {
    if (reason != DLL_PROCESS_ATTACH) return TRUE;
    g_self = module;
    DisableThreadLibraryCalls(module);
    // Never unloaded: the input detours and the overlay thread live as long as the game.
    HMODULE pinned = nullptr;
    GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_PIN | GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,
                       reinterpret_cast<LPCWSTR>(&DllMain), &pinned);
    wchar_t path[MAX_PATH];
    DWORD n = GetModuleFileNameW(module, path, MAX_PATH);
    g_dir.assign(path, n);
    size_t cut = g_dir.find_last_of(L"\\/");
    g_dir.resize(cut == std::wstring::npos ? 0 : cut);
    if (auto reg = reinterpret_cast<LdrRegister>(GetProcAddress(GetModuleHandleW(L"ntdll.dll"), "LdrRegisterDllNotification"))) {
        static PVOID cookie;
        reg(0, onDll, nullptr, &cookie);
    }
    overlayStart();  // a thread: it runs once the loader lock is released
    return TRUE;
}
