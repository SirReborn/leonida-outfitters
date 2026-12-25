// Leonida Outfitters: where the studio rooms that the game loads itself stand. All rights reserved.
#pragma once
#include <cstdint>

namespace realplace {
struct Chair { float x, y, z, yaw; };
struct Room {
    const char* say;
    uint64_t name;
    float x, y, z;
    Chair barber, tattoo;
};
constexpr uint32_t kBarberSet = 0x749E2617u, kTattooSet = 0xE882B940u;
constexpr uint32_t kRoomKey = 0xA07B3641u;
constexpr Room kRooms[] = {

    {"the studio (ws_studio_gfa)", 0x78E996A4527B4CE0ull, -4600.f, 5100.f, 20.f, {3.32f, -3.46f, 0.018f, 66.f}, {-2.925f, -2.8169f, 0.023f, 150.f}},

    {"the furnished test room (ws_studio_1_gfa)", 0x509438E1A6E968DEull, -220.f, -368.f, -57.f, {3.52f, -3.55f, 0.018f, 66.f}, {-2.925f, -2.8169f, 0.023f, 150.f}},
};
}
