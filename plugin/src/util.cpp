// Wardrobe Studio: small helpers. All rights reserved.
#include "common.h"
#include "config.h"
#include "instance.h"

#include <cstdarg>
#include <cstdio>
#include <queue>

#include "nativeshop.h"
#include "ui.h"

namespace ws {
HMODULE g_module = nullptr;

namespace {
std::string expand(const char* pattern, va_list args) {
    va_list again;
    va_copy(again, args);
    const int length = vsnprintf(nullptr, 0, pattern, args);
    std::string text(length > 0 ? size_t(length) : 0, '\0');
    if (length > 0) vsnprintf(text.data(), text.size() + 1, pattern, again);
    va_end(again);
    return text;
}
std::queue<std::function<void()>> g_work;
}

std::string fmt(const char* pattern, ...) {
    va_list args;
    va_start(args, pattern);
    std::string text = expand(pattern, args);
    va_end(args);
    return text;
}

void log(const char* pattern, ...) {
    va_list args;
    va_start(args, pattern);
    const std::string line = "WardrobeStudio: " + expand(pattern, args);
    va_end(args);
    perf::Scope perfScope(perf::kLogLine);
    logLine(line.c_str());
}

void detail(const char* pattern, ...) {
    if (!cfg::details) return;
    va_list args;
    va_start(args, pattern);
    const std::string line = expand(pattern, args);
    va_end(args);
    log("%s", line.c_str());
}

void notify(const char* pattern, ...) {
    va_list args;
    va_start(args, pattern);
    const std::string message = expand(pattern, args);
    va_end(args);
    log("toast: %s", message.c_str());
    ui::toast(message);
}

uint32_t joaat(const char* text) {
    uint32_t hash = 0;
    while (const unsigned char raw = static_cast<unsigned char>(*text++)) {
        hash += raw - 'A' < 26u ? raw | 0x20u : raw;
        hash *= 1025u;
        hash ^= hash >> 6;
    }
    hash *= 9u;
    hash ^= hash >> 11;
    return hash * 32769u;
}

std::wstring moduleDir() {
    static const std::wstring folder = [] {
        std::wstring file(1024, L'\0');
        file.resize(GetModuleFileNameW(g_module, file.data(), DWORD(file.size())));
        return file.substr(0, file.rfind(L'\\') + 1);
    }();
    return folder;
}

uint64_t now() { return GetTickCount64(); }

Ped me() { return PLAYER::PLAYER_PED_ID(); }
bool exists(const Entity& thing) { return thing.valid() && ENTITY::DOES_ENTITY_EXIST(thing); }

std::string who(const Ped& ped) {
    static constexpr struct { uint32_t character; const char* name; } kPlayable[] = {{kJason, "Jason"}, {kLucia, "Lucia"}};
    if (ped.valid())
        for (const auto& c : kPlayable) {
            const auto persistent = PERSCHAR::VI_GET_PERSISTENT_CHARACTER(c.character);
            if (PERSCHAR::_GET_PERSCHAR_PED_INDEX(persistent) == ped) return c.name;
        }
    return "Other";
}

void jobs::post(std::function<void()> work) { g_work.push(std::move(work)); }
void jobs::workerMain() {
    while (!instance::running()) WAIT(500);
    nativeshop::noteFiber();
    for (;; WAIT(0)) {
        if (g_work.empty()) continue;
        const std::function<void()> next = std::move(g_work.front());
        g_work.pop();
        perf::Scope perfScope(perf::kWorker);
        next();
    }
}
}
