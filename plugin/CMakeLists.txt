cmake_minimum_required(VERSION 3.24)
project(WardrobeStudio VERSION 2.4.2 LANGUAGES C CXX)

# Wardrobe Studio: a ViceHook plugin (.asi) for GTA VI 1.0.2.1. All rights reserved (see LICENSE).

if(NOT CMAKE_SIZEOF_VOID_P EQUAL 8)
  message(FATAL_ERROR "Wardrobe Studio builds for x64 only")
endif()

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")  # /MT: no CRT DLL needed in the game

# The plugin SDK in ../shared/sdk: only the functions every ViceHook.dll exports (lib/ViceHook-common.def) and
# UiKit.dll for the overlay and input (../shared/uikit.h). UiKit is delay-loaded: without it the plugin logs one line
# and starts nothing, instead of failing to load.
set(VICEHOOK_SDK "${CMAKE_CURRENT_SOURCE_DIR}/../shared/sdk" CACHE PATH "Plugin SDK folder (inc + lib)")

include(FetchContent)
FetchContent_Declare(json
  URL https://github.com/nlohmann/json/releases/download/v3.11.3/json.tar.xz
  DOWNLOAD_EXTRACT_TIMESTAMP TRUE)
FetchContent_MakeAvailable(json)

# MinHook v1.3.3 (BSD 2-Clause, src/third_party/minhook, unchanged): the two carrier hooks of nativeshop.cpp. Its own
# warnings are not ours to fix, so it builds as a library of its own with warnings off.
add_library(ws_minhook STATIC
  src/third_party/minhook/src/buffer.c
  src/third_party/minhook/src/hook.c
  src/third_party/minhook/src/trampoline.c
  src/third_party/minhook/src/hde/hde64.c)
target_compile_options(ws_minhook PRIVATE /W0)

add_library(WardrobeStudio SHARED
  src/main.cpp
  src/autoadd.cpp
  src/pagemarks.cpp
  src/util.cpp
  src/config.cpp
  src/studio.cpp
  src/room.cpp
  src/third_party/kerosene/spawn.cpp
  src/store.cpp
  src/ui.cpp
  src/pauseentry.cpp
  src/choicebox.cpp
  src/salon.cpp
  src/tattoopage.cpp
  src/handview.cpp
  src/feet.cpp
  src/mousezoom.cpp
  src/shotfix.cpp
  src/tattoofree.cpp
  src/tattooreplace.cpp
  src/tattoohide.cpp
  src/tattooclear.cpp
  src/realsalon.cpp
  src/tattoostudio.cpp
  src/nativeshop.cpp
  src/phonehold.cpp
  src/storestaff.cpp
  src/staffdress.cpp
  src/storecars.cpp
  src/vaultbuy.cpp
  src/homewardrobe.cpp
  src/vest.cpp
  src/scriptcode.cpp
  src/takeoff.cpp
  src/takeoffall.cpp
  src/savedoutfits.cpp
  src/wornkits.cpp
  src/clotheswheel.cpp
  src/wheelkeep.cpp
  src/wardrobeopen.cpp
  src/viewfix.cpp
  src/slotmove.cpp
  src/salonpress.cpp
  src/eyelooks.cpp
  src/ringview.cpp
  src/payoutfix.cpp
  src/unlockrepair.cpp
  src/bodyhide.cpp
  src/lashsource.cpp
  src/holster.cpp
  src/salonwords.cpp
  src/ownedindex.cpp
  src/nofill.cpp
  src/wearany.cpp
  src/boneguard.cpp
  src/perf.cpp
  src/updatecheck.cpp
)
set_target_properties(WardrobeStudio PROPERTIES OUTPUT_NAME "WardrobeStudio" SUFFIX ".asi" PREFIX "")
target_include_directories(WardrobeStudio PRIVATE "${VICEHOOK_SDK}/inc" src)
target_link_libraries(WardrobeStudio PRIVATE "${VICEHOOK_SDK}/lib/ViceHook.lib" "${VICEHOOK_SDK}/lib/UiKit.lib" delayimp gdi32 winhttp nlohmann_json::nlohmann_json ws_minhook)
target_link_options(WardrobeStudio PRIVATE /DELAYLOAD:UiKit.dll)
target_compile_definitions(WardrobeStudio PRIVATE WIN32_LEAN_AND_MEAN NOMINMAX _CRT_SECURE_NO_WARNINGS UNICODE _UNICODE)
# The version the update check compares with. -DWS_CHECK_VERSION=2.0.0 makes a build that shows the message, for a look in the game only.
set(WS_CHECK_VERSION "${PROJECT_VERSION}" CACHE STRING "Version the update check compares with")
set_source_files_properties(src/updatecheck.cpp PROPERTIES COMPILE_DEFINITIONS "WS_VERSION=\"${WS_CHECK_VERSION}\"")
# /Brepro: no time stamp in the file. No /Zi and no /DEBUG in Release, so no PDB path is written.
target_compile_options(WardrobeStudio PRIVATE /W4 /utf-8 /EHsc /permissive- /wd4100 /wd4505 /Brepro)
target_link_options(WardrobeStudio PRIVATE /Brepro)

# The one-UI rule (UI.md): only ui.cpp draws, all styling in theme.h, no ViceHook toasts. Fails the build otherwise.
add_custom_target(check_ui
  COMMAND "${CMAKE_COMMAND}" -DSRC=${CMAKE_CURRENT_SOURCE_DIR}/src -P "${CMAKE_CURRENT_SOURCE_DIR}/cmake/check_ui.cmake"
  COMMENT "Checking the one-UI rule")
add_dependencies(WardrobeStudio check_ui)
