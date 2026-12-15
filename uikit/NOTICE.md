# UiKit: third-party material

UiKit.dll is the drawing and input helper of Reborn, Animation menu, Wardrobe Studio and World Builder.

## ViceHook (MIT)

UiKit contains code adapted from ViceHook by Ethan Aldrich (github.com/0x000NULL/vicehook), MIT licence,
Copyright (c) 2026 Ethan Aldrich (full text: `LICENSE-VICEHOOK.txt`):
- `src/overlay.cpp`: the overlay window, the Direct2D / DirectWrite painting, fonts, text measuring, outlined text,
  images (from the Wardrobe Studio fork of ViceHook, `src/overlay.cpp`), changed to keep one draw list per script, to
  free a plugin's lists and textures when it unloads, and to add `uiFreeTexture`.
- `src/input.cpp`: the key and pad blocks, GameInput pads and pad kind (the fork's `src/input.cpp`) and the SDL 3 pad
  reads (upstream ViceHook's `src/input.cpp`).
- `../shared/sdk/inc/main.h` (the plugins' SDK header) is cut down from ViceHook's `sdk/inc/main.h`.

UiKit is not ViceHook and is not made or supported by its author. It imports nothing from `ViceHook.dll`.

## GTA VI NativeDB (CC BY 4.0)

`../shared/sdk/inc/natives.h` (used by the plugins, not by UiKit) is ViceHook's file generated from the GTA VI
NativeDB of ScriptHook VI (github.com/modpapi/scripthook-vi), CC BY 4.0
(creativecommons.org/licenses/by/4.0/); changes were made (turned into C++ wrappers by ViceHook). Included unchanged.

## MinHook (BSD 2-Clause)

UiKit links MinHook v1.3.3, Copyright (C) 2009-2017 Tsuda Kageyu. All rights reserved. BSD 2-Clause licence, full
text in `third_party/minhook/LICENSE.txt` (shipped as `LICENSE-MINHOOK.txt`).

## Test data

`tests/data/fonts/Figtree.ttf`: Figtree, SIL Open Font License 1.1 (`tests/data/fonts/OFL.txt`).
