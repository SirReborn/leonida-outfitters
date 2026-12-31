// Wardrobe Studio: how the two vehicles of our store get their look. All rights reserved.
#pragma once
#include <cstdint>

namespace storecars {
struct Step { char what; uint32_t value; };
constexpr Step kParagon[] = {
    {'W', 1500}, {'P', 0x22EC830Fu}, {'W', 1500}, {'R', 0xEFBE7DE3u}, {'R', 0x8E71B15Eu}, {'R', 0x80A415C3u},
    {'R', 0xA9C46803u}, {'W', 700}, {'A', 0xFDFE6ED8u}, {'W', 1500}, {'A', 0x48361EF9u}, {'A', 0xE8D4990Bu},
    {'A', 0x61920338u}, {'A', 0x41794ED6u}, {'A', 0xD26C1C73u}, {'A', 0x94CC35B5u}, {'A', 0xF3538189u}, {'A', 0x3783677Cu},
    {'A', 0x8B4F0DA6u}, {'A', 0xA29FE0DAu}, {'A', 0x848B0635u}, {'A', 0xD7C871ABu}, {'A', 0x4976F530u}, {'A', 0xDAD920C0u},
    {'A', 0x6C59D549u}, {'A', 0x4C177B88u}, {'A', 0x174FF8A9u}, {'W', 1500}, {'R', 0xDD83B47Eu}, {'R', 0x0E687890u},
    {'R', 0xBC07CED0u}, {'R', 0x6D68796Du}, {'R', 0x22AA0FF0u}, {'W', 700}, {'A', 0xA69D45A8u}, {'W', 2500},
    {'A', 0xE99799F6u}, {'W', 2500}, {'A', 0x9AEAD1E9u}, {'A', 0x7164E020u}, {'A', 0xF805CC9Du}, {'A', 0x0F6F331Du},
    {'A', 0x4684928Fu}, {'A', 0x4E57111Fu}, {'A', 0x7434759Fu}, {'A', 0xF123FB44u}, {'A', 0x45E33B22u}, {'A', 0x215E9AD2u},
    {'A', 0x78A686BBu}, {'A', 0x24057D0Au}, {'A', 0x674D1AA8u}, {'A', 0x08D3879Eu}, {'A', 0x4DD24310u}, {'A', 0xCD48F439u},
    {'A', 0x6FDB437Fu}, {'A', 0x0DEA751Du}, {'A', 0x9DBF0777u}, {'A', 0x041746ACu}, {'A', 0x390A5705u}, {'A', 0x20D4DD0Au},
    {'A', 0x30BEC6CAu}, {'A', 0xD5D5FE90u}, {'A', 0x403F7765u}, {'A', 0xFAE7257Cu}, {'A', 0xBF11F907u}, {'A', 0x30499859u},
    {'W', 2000},
};
constexpr Step kSanchez[] = {
    {'W', 1500}, {'P', 0x9417F217u}, {'W', 1500}, {'R', 0x6A615238u}, {'R', 0xB1CFBB16u}, {'W', 700},
    {'A', 0xC0BD5709u}, {'W', 1500}, {'A', 0xCD483452u}, {'A', 0x983273FAu}, {'A', 0xFB76CEB1u}, {'A', 0x48361EF9u},
    {'A', 0xE8D4990Bu}, {'A', 0x61920338u}, {'A', 0x955F0281u}, {'A', 0x9DBE557Eu}, {'A', 0x4976F530u}, {'A', 0xDAD920C0u},
    {'A', 0x6C59D549u}, {'A', 0x9AEAD1E9u}, {'A', 0x7164E020u}, {'A', 0xF805CC9Du}, {'A', 0x9B1D7BB2u}, {'A', 0xF1F9E26Cu},
    {'A', 0xB6CE69FFu}, {'A', 0xA91AA618u}, {'A', 0xF8F20CDAu}, {'A', 0xC7518B4Fu}, {'A', 0xBE0A8CB0u}, {'A', 0x490C37AFu},
    {'A', 0x8748201Fu}, {'A', 0x2D8CA725u}, {'A', 0x974D1ACDu}, {'A', 0x3E984730u}, {'A', 0x28CAB9F8u}, {'A', 0xBEAAFA98u},
    {'A', 0x42585F5Fu}, {'A', 0x14E284E0u}, {'A', 0xAE623A41u}, {'A', 0xF29D49CDu}, {'A', 0x7B98DBA7u}, {'A', 0x0D00CFD6u},
    {'A', 0xFA3A3768u}, {'A', 0xB859302Du}, {'A', 0x8771DD34u}, {'A', 0xF16DC7FFu}, {'A', 0xF2E29FD4u}, {'A', 0x0F59CDADu},
    {'A', 0xC81D5F58u}, {'A', 0xE3C782E6u}, {'A', 0x7BF78C28u}, {'A', 0x80A306CFu}, {'A', 0x34D218D4u}, {'A', 0xAB192E1Du},
    {'A', 0x78A686BBu}, {'A', 0x3E97E0FDu}, {'A', 0xCD33489Fu}, {'A', 0x68BC3B8Fu}, {'A', 0x8C8BC67Fu}, {'A', 0x9EB20542u},
    {'A', 0x781D3993u}, {'A', 0xEADEB2BEu}, {'A', 0x084D19AEu}, {'A', 0x54056A5Fu}, {'A', 0x853BD58Fu}, {'A', 0x8B2C4317u},
    {'A', 0x91C34993u}, {'A', 0x9DDFF700u}, {'A', 0xC90E5057u}, {'A', 0x2BF52D88u}, {'A', 0x8E103A33u}, {'A', 0xA62E82B1u},
    {'A', 0xADD060F5u}, {'A', 0x91F603A7u}, {'A', 0x21F9822Eu}, {'A', 0xDAD7E5B3u}, {'A', 0xF37331EDu}, {'A', 0xD9452171u},
    {'A', 0x416805ABu}, {'A', 0xAF1F7F10u}, {'A', 0xBEEAAE72u}, {'A', 0x2E64F7B5u}, {'W', 1500},
};
}
