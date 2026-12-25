// Which brows, lashes and body hair move into the slot of their own. The real list is in the zip's plugin only (see SOURCE.md); this empty one lets the source build.
struct Kind { const char* name; uint32_t cls, slot, before; };
constexpr Kind kKinds[] = {
    {"brows", 0xA2BDEF75u, 0x03CE6430u, 0x6D815602u},
    {"lashes", 0x40B059A6u, 0x90065949u, 0xD1845892u},
    {"body hair", 0x69BD9E32u, 0x824F4DA6u, 0xDA736954u},
    {"armpit hair", 0x6845C653u, 0x06DB6DDAu, 0xDA736954u},
    {"leg hair", 0xE09D6D06u, 0x05D79E94u, 0xDA736954u},
};
struct Item { uint32_t id; uint8_t kind; };
constexpr Item kItems[] = {{0, 0}};
