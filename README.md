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
- **Spacing** — Compact spacing, Hide divider lines, Edge offset X/Y,
  Vertical padding. See the spacing note below.

## Spacing — what can and cannot be configured

MangoHud has no config for the sideways gap between items in
horizontal mode: the item spacing and the separator spacing are
hardcoded in its rendering code, and the horizontal cell padding is
not exposed as a config option. So there is no slider that closes the
gap between e.g. the FPS number and the battery number.

What the spacing settings do change:

- **Compact spacing** (`hud_compact`) — removes the bar's window
  padding, and shortens `BATT` to `BAT`. That last part matters with
  labels hidden: the invisible label still occupies its column, so a
  shorter label means a smaller gap. Caution: with Battery time left
  also on, MangoHud's compact code path can misplace the time value;
  if the time lands in the wrong spot, turn Compact off or turn
  Battery time left off.
- **Hide divider lines** — colours the vertical divider lines
  between items the same as the background. The gap stays, the line
  goes. Only seamless on a solid background, like the label trick.
- **Edge offset X/Y** (`offset_x` / `offset_y`) — how far the bar
  sits from the screen edge.
- **Vertical padding** (`cellpadding_y`, default −0.085) — vertical
  cell padding inside the bar only; it does not change the sideways
  gap. Smaller (more negative) values tighten the bar vertically.

With labels hidden, the remaining gap is the invisible label's
column width plus the fixed separator spacing. A smaller font size
shrinks the label column too. Truly removing the gap would need a
change inside MangoHud itself, not in a config-writing plugin.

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
