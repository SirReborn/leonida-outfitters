cmake_minimum_required(VERSION 3.24)
project(WardrobeStudioRow LANGUAGES C CXX)

# Wardrobe Studio's pause-menu row on VISE: a small VISE plugin (.asi) for VISE's own plugins folder.
# vise\vise.h: the VISE SDK header, v0.6.0 (MIT, vise\LICENSE-VISE.txt), unchanged.
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded")
# MinHook v1.3.3 (BSD 2-Clause, unchanged; the same copy as the plugin's)
add_library(row_minhook STATIC minhook/src/buffer.c minhook/src/hook.c minhook/src/trampoline.c minhook/src/hde/hde64.c)
target_compile_options(row_minhook PRIVATE /W0)
add_library(WardrobeStudioRow SHARED row.cpp)
target_link_libraries(WardrobeStudioRow PRIVATE row_minhook)
# The digit puts the file before the other plugins: VISE loads them by name and makes the rows in that order.
set_target_properties(WardrobeStudioRow PROPERTIES OUTPUT_NAME "0-WardrobeStudioRow" SUFFIX ".asi" PREFIX "")
target_compile_definitions(WardrobeStudioRow PRIVATE WIN32_LEAN_AND_MEAN NOMINMAX UNICODE _UNICODE)
target_compile_options(WardrobeStudioRow PRIVATE /W4 /WX /utf-8 /permissive- /Brepro)
target_link_options(WardrobeStudioRow PRIVATE /Brepro)
