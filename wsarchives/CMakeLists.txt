cmake_minimum_required(VERSION 3.24)
project(WardrobeStudioArchives LANGUAGES C CXX)

# WardrobeStudioArchives.dll: Wardrobe Studio's archive part (serves mods\rpf, switches the archive signature check
# off, runs wardrobe000's pack groups), loaded by the layer from the mods folder; needs no particular ViceHook.dll.
# Code adapted from the ViceHook fork (MIT, LICENSE-VICEHOOK.txt), method from vicerpf's mod loader (MIT,
# LICENSE-VICERPF.txt); MinHook BSD 2-Clause (third_party/minhook/LICENSE.txt). See NOTICE.md.

if(NOT CMAKE_SIZEOF_VOID_P EQUAL 8)
  message(FATAL_ERROR "WardrobeStudioArchives builds for x64 only")
endif()

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")  # /MT

add_library(wsa_minhook STATIC
  third_party/minhook/src/buffer.c
  third_party/minhook/src/hook.c
  third_party/minhook/src/trampoline.c
  third_party/minhook/src/hde/hde64.c)
target_compile_options(wsa_minhook PRIVATE /W0 /Brepro)

add_library(WardrobeStudioArchives SHARED src/archives.cpp)
set_target_properties(WardrobeStudioArchives PROPERTIES OUTPUT_NAME "WardrobeStudioArchives" PREFIX "")
target_include_directories(WardrobeStudioArchives PRIVATE third_party/minhook/include)
target_link_libraries(WardrobeStudioArchives PRIVATE wsa_minhook psapi)
target_compile_definitions(WardrobeStudioArchives PRIVATE _CRT_SECURE_NO_WARNINGS NOMINMAX)
# /Brepro: no time stamp. No /Zi and no /DEBUG in Release: no PDB path in the file.
target_compile_options(WardrobeStudioArchives PRIVATE /O2 /EHsc /utf-8 /W3 /Brepro)
target_link_options(WardrobeStudioArchives PRIVATE /Brepro)
