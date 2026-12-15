cmake_minimum_required(VERSION 3.24)
project(UiKit LANGUAGES C CXX)

# UiKit.dll: the drawing and input helper of Reborn, Animation menu, Wardrobe Studio and World Builder, shipped beside
# them in the mods folder (API: ../shared/uikit.h). Contains code adapted from ViceHook (MIT, LICENSE-VICEHOOK.txt) and
# links MinHook (BSD 2-Clause, third_party/minhook/LICENSE.txt); see NOTICE.md. Imports nothing from ViceHook.dll.

if(NOT CMAKE_SIZEOF_VOID_P EQUAL 8)
  message(FATAL_ERROR "UiKit builds for x64 only")
endif()

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")  # /MT

# MinHook v1.3.3 (unchanged, the copy our plugins use). Its own warnings are not ours to fix.
add_library(uikit_minhook STATIC
  third_party/minhook/src/buffer.c
  third_party/minhook/src/hook.c
  third_party/minhook/src/trampoline.c
  third_party/minhook/src/hde/hde64.c)
target_compile_options(uikit_minhook PRIVATE /W0 /Brepro)

add_library(UiKit SHARED src/main.cpp src/overlay.cpp src/input.cpp src/screen.cpp)
set_target_properties(UiKit PROPERTIES OUTPUT_NAME "UiKit" PREFIX "")
target_include_directories(UiKit PRIVATE src third_party/minhook/include)
target_link_libraries(UiKit PRIVATE uikit_minhook user32 gdi32 ole32 psapi)
target_compile_definitions(UiKit PRIVATE _CRT_SECURE_NO_WARNINGS NOMINMAX)
# /Brepro: no time stamp, the same source gives the same DLL. No /Zi and no /DEBUG in Release: no PDB path in the file.
target_compile_options(UiKit PRIVATE /O2 /EHsc /utf-8 /W3 /Brepro)
target_link_options(UiKit PRIVATE /Brepro)
