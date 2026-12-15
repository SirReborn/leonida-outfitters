# WardrobeStudioArchives: third-party material

WardrobeStudioArchives.dll is Wardrobe Studio's archive part (serves rebuilt archives from `mods\rpf`, switches the
game's archive signature check off, runs the add-on pack wardrobe000's changeset groups).

- Code adapted from the Wardrobe Studio fork of ViceHook (`src/archives.cpp`), ViceHook by Ethan Aldrich
  (github.com/0x000NULL/vicehook), MIT, Copyright (c) 2026 Ethan Aldrich: `LICENSE-VICEHOOK.txt`.
- Archive method after vicerpf's mod loader by Ethan Aldrich (github.com/0x000NULL/vicerpf, `tools/modloader`):
  the signature switch's byte pattern and patch, the path rule. MIT, Copyright (c) 2026 Ethan Aldrich:
  `LICENSE-VICERPF.txt`.
- MinHook v1.3.3, Copyright (C) 2009-2017 Tsuda Kageyu, BSD 2-Clause: `third_party/minhook/LICENSE.txt`.

Not made or supported by the authors of ViceHook or vicerpf.
