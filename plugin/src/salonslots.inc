// Which salon pieces move into the slot of their own. The real list is in the zip's plugin only (see SOURCE.md); this empty one lets the source build.
struct Kind { const char* name; uint32_t cls, slot, before; };
constexpr Kind kKinds[] = {
    {"brows", 0xA2BDEF75u, 0x03CE6430u, 0x6D815602u},
    {"lashes", 0x40B059A6u, 0x90065949u, 0xD1845892u},
    {"body hair", 0x69BD9E32u, 0x824F4DA6u, 0xDA736954u},
    {"armpit hair", 0x6845C653u, 0x06DB6DDAu, 0xDA736954u},
    {"leg hair", 0xE09D6D06u, 0x05D79E94u, 0xDA736954u},
    {"lips", 0x40771BC9u, 0x4F0F7E3Au, 0xD1845892u},
    {"eyeliner", 0x892E9A23u, 0x3497FB54u, 0xD1845892u},
    {"eyeshadow", 0x9E56F958u, 0x96163C66u, 0xD1845892u},
    {"blush", 0x51B4FA14u, 0x4CAA6D25u, 0xD1845892u},
    {"brow color", 0x926938A3u, 0x59D5463Bu, 0},
    {"contacts", 0x43D96DC1u, 0x114F2FE7u, 0},
    {"freckles", 0x268D8A77u, 0x15DAE679u, 0},
};
struct Item { uint32_t id; uint8_t kind; };
constexpr Item kItems[] = {{0, 0}};
