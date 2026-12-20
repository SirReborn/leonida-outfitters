# Wardrobe Studio UI: one look, one place

The wardrobe page is the game's own. The plugin draws only messages (toasts), the progress line and the fade.

| File | What it holds |
|---|---|
| `src/theme.h` | Every colour, size, position and timing. |
| `src/ui.cpp` | The only code that draws. |

## Rules
1. **Only `ui.cpp` draws.** Nothing else calls `drawRect`, `drawText`, `drawImage` or `createTexture`.
2. **No ViceHook toasts.** Nothing calls `showNotification`. Messages go through `ws::notify(...)`, which draws them in
   our style and writes them to `ViceHook.log`.
3. **No literal colours or sizes in `ui.cpp`.** Add a named value to `theme.h` and use it.

`cmake/check_ui.cmake` checks rules 1 and 2 before every compile and fails the build if they are broken.
ViceHook's own messages ("Plugins reloaded ...") are not ours and keep its look.
