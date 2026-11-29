# Simple HUD

A minimal Decky Loader plugin for the Steam Deck. One horizontal bar, four items:

- **Time** — clock, e.g. `14:32`
- **FPS** — frame rate
- **Battery %**
- **Battery time left** — time remaining, next to the battery %

No CPU/GPU/RAM, no graphs, no per-level presets. The background fits the
items instead of stretching across the top of the screen.

## How it works

The bar itself is drawn by mangoapp (MangoHud), the same renderer Steam's
Performance Overlay uses. This plugin only writes the config file
mangoapp reads, and re-applies it whenever Steam rewrites that file
(for example when you change the Performance Overlay level). The
config-discovery / rewrite approach follows MangoPeel (Gawah /
NeoSloth); the plugin code here is new and only carries those four items.

The key config lines are:

```
legacy_layout=0
horizontal
horizontal_stretch=0
```

MangoHud defaults `horizontal_stretch` to on, which stretches the
background to the full screen width. With `horizontal_stretch=0` the
background fits the content. Steam overlay level 0 still hides the bar.

## Settings (Quick Access → Simple HUD)

- **Enabled** — show the bar. Level 0 still hides it.
- **Time / FPS / Battery % / Battery time left** — show or hide each item.
- **Hide FPS / BATT labels** — see the caveat below.
- **Position** — where the bar sits (default top-left).
- **Background opacity** and **Font size**.

## FPS / BATT label caveat — read this before expecting them gone

MangoHud has no config flag to hide just the `FPS` and `BATT` labels
while keeping the numbers. `FPS` is MangoHud's engine label and `BATT`
is hardcoded in its battery code; there is no `battery_text` option.

The **Hide FPS / BATT labels** toggle is a colour trick: it sets the
label colours (`engine_color`, `battery_color`) to the background
colour, so the labels are invisible against a **solid** background.
It is only reliable with background opacity at 100%. On a translucent
background the dark labels can still show over bright game scenes.
If that bothers you, turn the labels toggle off, or hide the whole
FPS / battery item instead. Truly removing the labels would need a
change inside MangoHud itself, not in a config-writing plugin.

## Install

From a release zip: Decky Loader → Settings → Developer → Install
Plugin from ZIP File, then restart Steam if prompted. Set the
Performance Overlay level to 1–4 in Quick Access → Performance; level
0 hides the bar.

To build from source:

```bash
pnpm install
pnpm run build
bash build.sh   # produces SimpleHUD.zip
```

## Status

Built and type-checked, but **not yet tested on a Steam Deck**. The
config text the plugin writes is unit-tested (see `tests/`), but the
on-Deck behaviour — config discovery, level changes, and whether the
bar looks right in a game — still needs a real Deck check.

## License

BSD-3-Clause. Frontend template from
[SteamDeckHomebrew/decky-plugin-template](https://github.com/SteamDeckHomebrew/decky-plugin-template).
