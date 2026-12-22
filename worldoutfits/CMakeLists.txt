cmake_minimum_required(VERSION 3.24)
project(WorldOutfits LANGUAGES CXX)

# The outfits found in the world (Wardrobe Studio, Immersive version). Reads WorldOutfits_places.txt beside itself.
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded")
# sdk: the headers of ViceHook's plugin SDK (MIT, ../uikit/LICENSE-VICEHOOK.txt)
add_library(WorldOutfits SHARED src/probe.cpp src/game.cpp src/spots.cpp src/native_popup.cpp src/locker_scene.cpp src/outfit_wear.cpp
            src/spawn.cpp src/jobs.cpp src/hash.cpp)
set_target_properties(WorldOutfits PROPERTIES SUFFIX ".asi" PREFIX "")
target_include_directories(WorldOutfits PRIVATE sdk src)
target_link_libraries(WorldOutfits PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/../shared/sdk/lib/ViceHook.lib")
target_compile_definitions(WorldOutfits PRIVATE WIN32_LEAN_AND_MEAN NOMINMAX _CRT_SECURE_NO_WARNINGS)
target_compile_options(WorldOutfits PRIVATE /W4 /utf-8 /EHsc)
