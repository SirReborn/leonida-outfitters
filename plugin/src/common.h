// Wardrobe Studio: shared declarations. All rights reserved.
#pragma once
#include <windows.h>

#include <cstdint>
#include <functional>
#include <string>

#include "natives.h"
#include "perf.h"

namespace ws {
constexpr uint32_t kGameBuild = 1794606036u;

constexpr uint32_t kJason = 0x072B3FF4u;
constexpr uint32_t kLucia = 0xD058819Fu;

extern HMODULE g_module;

std::string fmt(const char* pattern, ...);
void log(const char* pattern, ...);
void detail(const char* pattern, ...);
void notify(const char* pattern, ...);
uint32_t joaat(const char* text);

std::wstring moduleDir();
uint64_t now();

Ped me();
bool exists(const Entity& thing);
std::string who(const Ped& ped);

namespace jobs {
void post(std::function<void()> work);
void workerMain();
}
}
