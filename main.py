"""Simple HUD: a minimal Decky plugin that owns one mangoapp config.

The overlay itself is drawn by mangoapp (MangoHud), the same renderer
Steam's Performance Overlay uses. This plugin only writes the config
file mangoapp reads, with exactly four items: clock, FPS, battery %,
and battery time remaining. It does not draw anything itself.

Config discovery / rewrite-on-Steam-change follows the approach used
by MangoPeel (Gawah / NeoSloth): find the mangoapp process in /proc,
read MANGOHUD_CONFIGFILE from its environment, watch that file, and
re-apply this plugin's config whenever Steam rewrites it (e.g. when
the Performance Overlay level changes). A first-line flag records
which Steam overlay level (0-4) is active, so level 0 still hides
the HUD.
"""

import ctypes
import logging
import os
import re
import struct
import sys
import threading
import time
from ctypes import CDLL, get_errno
from threading import Thread, Timer

import decky
from settings import SettingsManager

CONFIG_FLAG = "simplehud_flag"
SETTINGS_KEY = "options"

IN_MODIFY = 0x00000002

# Steam's own per-level configs, used ONLY to detect which overlay
# level Steam selected when the file has no Simple HUD flag yet.
STEAM_CONFIG = [
    [
        "control=mangohud\nmangoapp_steam\nfsr_steam_sharpness=5\nnis_steam_sharpness=10\nno_display",
        "control=mangohud\nmangoapp_steam\nfsr_steam_sharpness=5\nnis_steam_sharpness=10\npreset=0",
    ],
    [
        "control=mangohud\nmangoapp_steam\nfsr_steam_sharpness=5\nnis_steam_sharpness=10\nframe_timing=0\ncpu_stats=0\ngpu_stats=0\nfps=1\nfps_only\nlegacy_layout=0\nwidth=40\nframetime=0",
        "control=mangohud\nmangoapp_steam\nfsr_steam_sharpness=5\nnis_steam_sharpness=10\npreset=1",
    ],
    [
        "control=mangohud\nmangoapp_steam\nfsr_steam_sharpness=5\nnis_steam_sharpness=10\nlegacy_layout=0\nhorizontal\nbattery\ngpu_stats\ncpu_stats\ncpu_power\ngpu_power\nram\nfps\nframetime=0\nhud_no_margin\ntable_columns=14\nframe_timing=1",
        "control=mangohud\nmangoapp_steam\nfsr_steam_sharpness=5\nnis_steam_sharpness=10\npreset=2",
    ],
    [
        "control=mangohud\nmangoapp_steam\nfsr_steam_sharpness=5\nnis_steam_sharpness=10\ncpu_temp\ngpu_temp\nram\nvram\nio_read\nio_write\narch\ngpu_name\ncpu_power\ngpu_power\nwine\nframetime\nbattery",
        "control=mangohud\nmangoapp_steam\nfsr_steam_sharpness=5\nnis_steam_sharpness=10\npreset=3",
    ],
    [
        "control=mangohud\nmangoapp_steam\nfsr_steam_sharpness=5\nnis_steam_sharpness=10\nfull\ncpu_temp\ngpu_temp\nram\nvram\nio_read\nio_write\narch\ngpu_name\ncpu_power\ngpu_power\nwine\nframetime\nbattery",
        "control=mangohud\nmangoapp_steam\nfsr_steam_sharpness=5\nnis_steam_sharpness=10\npreset=4",
    ],
]

POSITIONS = (
    "top-left",
    "top-center",
    "top-right",
    "middle-left",
    "middle-right",
    "bottom-left",
    "bottom-center",
    "bottom-right",
)

DEFAULT_OPTIONS = {
    "enabled": True,
    "show_time": True,
    "show_fps": True,
    "show_battery": True,
    "show_battery_time": True,
    # MangoHud has no flag to hide just the FPS/BATT labels. When on,
    # the label colours are set to the background colour, so the
    # labels are invisible against a solid background. Only reliable
    # with background_alpha = 1. See README.
    "hide_labels": False,
    "position": "top-left",
    "background_alpha": 0.5,
    "background_color": "020202",
    "font_size": 24,
    # Spacing: MangoHud has no config for the horizontal gap between
    # items in horizontal mode (ItemSpacing and the separator spacing
    # are hardcoded in overlay.cpp, and CellPadding.x is not exposed).
    # What can be configured is the bar's edge padding, its offset
    # from the screen edge, vertical cell padding, and the divider
    # lines between items. "compact" also shortens BATT to BAT, which
    # shrinks the invisible label column when hide_labels is on.
    "compact": False,
    "hide_dividers": False,
    "offset_x": 0,
    "offset_y": 0,
    "cellpadding_y": -0.085,
}


def _as_bool(value, default):
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    if isinstance(value, (int, float)):
        return bool(value)
    return default


def sanitize_options(raw):
    """Merge user options over the defaults, with bounds checking."""
    options = dict(DEFAULT_OPTIONS)
    if isinstance(raw, dict):
        options.update(raw)
    options["enabled"] = _as_bool(options["enabled"], True)
    for key in (
        "show_time",
        "show_fps",
        "show_battery",
        "show_battery_time",
        "hide_labels",
        "compact",
        "hide_dividers",
    ):
        options[key] = _as_bool(options[key], DEFAULT_OPTIONS[key])
    if options["position"] not in POSITIONS:
        options["position"] = DEFAULT_OPTIONS["position"]
    try:
        alpha = float(options["background_alpha"])
    except (TypeError, ValueError):
        alpha = DEFAULT_OPTIONS["background_alpha"]
    options["background_alpha"] = min(1.0, max(0.0, alpha))
    bg = str(options["background_color"]).strip().lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", bg):
        bg = DEFAULT_OPTIONS["background_color"]
    options["background_color"] = bg.lower()
    try:
        options["font_size"] = int(options["font_size"])
    except (TypeError, ValueError):
        options["font_size"] = DEFAULT_OPTIONS["font_size"]
    options["font_size"] = min(32, max(16, options["font_size"]))
    for key in ("offset_x", "offset_y"):
        try:
            options[key] = int(options[key])
        except (TypeError, ValueError):
            options[key] = DEFAULT_OPTIONS[key]
        options[key] = min(200, max(0, options[key]))
    try:
        padding = float(options["cellpadding_y"])
    except (TypeError, ValueError):
        padding = DEFAULT_OPTIONS["cellpadding_y"]
    options["cellpadding_y"] = min(1.0, max(-1.0, padding))
    return options


def build_config(raw_options, level):
    """Build the mangoapp config text for one Steam overlay level.

    Level 0 is Steam's "off" level and always produces no_display.
    For levels 1-4 the same four-item horizontal bar is written.
    ``horizontal_stretch=0`` is the key line: MangoHud defaults it
    to on, which stretches the background across the full screen
    width. With it off, the background fits the items.
    """
    options = sanitize_options(raw_options)
    lines = [f"{CONFIG_FLAG}={level}", "mangoapp_steam"]
    any_item = options["show_time"] or options["show_fps"] or options["show_battery"]
    if level == 0 or not options["enabled"] or not any_item:
        lines.append("no_display")
        return "\n".join(lines) + "\n"

    lines += [
        "legacy_layout=0",
        "horizontal",
        "horizontal_stretch=0",
        "hud_no_margin",
        "table_columns=12",
        f"position={options['position']}",
        f"font_size={options['font_size']}",
        f"background_alpha={options['background_alpha']}",
        f"background_color={options['background_color']}",
        "text_color=FFFFFF",
    ]
    # Spacing options, emitted only when they differ from the
    # MangoHud defaults so the default config stays as documented.
    if options["compact"]:
        lines.append("hud_compact")
    if options["offset_x"] > 0:
        lines.append(f"offset_x={options['offset_x']}")
    if options["offset_y"] > 0:
        lines.append(f"offset_y={options['offset_y']}")
    if options["cellpadding_y"] != DEFAULT_OPTIONS["cellpadding_y"]:
        lines.append(f"cellpadding_y={options['cellpadding_y']:g}")
    if options["hide_dividers"]:
        # The divider line between items uses
        # horizontal_separator_color; colouring it like the
        # background hides the line (the gap itself stays, it is
        # hardcoded in MangoHud).
        lines.append(f"horizontal_separator_color={options['background_color']}")
    if options["show_time"]:
        # In horizontal mode MangoHud already omits the "Time" label;
        # time_no_label is stated explicitly so the intent is clear.
        lines += ["time", "time_format=%H:%M", "time_no_label"]
    if options["show_fps"]:
        lines += ["fps", "frametime=0", "frame_timing=0"]
    if options["show_battery"]:
        lines.append("battery")
        lines.append("battery_watt=0")
        if options["show_battery_time"]:
            lines.append("battery_time")
    if options["hide_labels"]:
        bg = options["background_color"]
        lines.append(f"engine_color={bg}")
        lines.append(f"battery_color={bg}")
    return "\n".join(lines) + "\n"


class Inotify:
    """Minimal inotify wrapper: call back (debounced) on file writes."""

    def __init__(self):
        self._libc = CDLL(None, use_errno=True)
        self._libc.inotify_init.argtypes = []
        self._libc.inotify_init.restype = ctypes.c_int
        self._libc.inotify_add_watch.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_uint32]
        self._libc.inotify_add_watch.restype = ctypes.c_int
        self._libc.inotify_rm_watch.argtypes = [ctypes.c_int, ctypes.c_int]
        self._libc.inotify_rm_watch.restype = ctypes.c_int
        self.fd = self._libc.inotify_init()
        self._wd_map = {}
        self._delay = 0.002
        self._delay_timer = None
        self._run_thread = None

    def _process(self):
        try:
            thread = self._run_thread
            while self._run_thread is thread:
                buf = os.read(self.fd, 4096)
                pos = 0
                wd_map = self._wd_map.copy()
                while pos < len(buf):
                    wd, _mask, _cookie, name_len = struct.unpack("iIII", buf[pos : pos + 16])
                    pos += 16 + name_len
                    item = wd_map.get(wd)
                    if item and self._run_thread is thread:
                        self._delay_call(item["callback"], item["path"])
        except Exception as exc:  # noqa: BLE001 - keep the watcher alive
            logging.error(exc)

    def _delay_call(self, callback, *args):
        if self._delay_timer is not None and self._delay_timer.is_alive():
            self._delay_timer.cancel()
        self._delay_timer = Timer(self._delay, lambda: callback(*args))
        self._delay_timer.start()

    def add_watch(self, path, mask, callback):
        path_buf = ctypes.create_string_buffer(path.encode(sys.getfilesystemencoding()))
        wd = self._libc.inotify_add_watch(self.fd, path_buf, mask)
        if wd < 0:
            sys.stderr.write(f"can't add watch for {path}: {os.strerror(get_errno())}\n")
            return wd
        self._wd_map[wd] = {"path": path, "callback": callback}
        return wd

    def remove_watch(self, path):
        for wd in list(self._wd_map):
            if self._wd_map[wd]["path"] == path:
                self._libc.inotify_rm_watch(self.fd, wd)
                self._wd_map.pop(wd)

    def run(self):
        if self._run_thread is None:
            self._run_thread = Thread(target=self._process, daemon=True)
            self._run_thread.start()

    def stop(self):
        self._run_thread = None


class SimpleHud:
    def __init__(self):
        self._config_path = ""
        self._inotify = Inotify()
        self._steam_index = -1
        self._found = False
        self._find_count = 0
        self._options = dict(DEFAULT_OPTIONS)

    def set_options(self, options):
        self._options = sanitize_options(options)

    def find_config_path(self, refind):
        if not refind and self._found:
            return True
        found_pid = None
        for procdir in os.listdir("/proc"):
            try:
                pid = int(procdir)
                proc_path = f"/proc/{procdir}"
                if not os.path.isdir(proc_path):
                    continue
                with open(f"{proc_path}/cmdline", "rb") as handle:
                    cmdline = handle.read().decode(errors="ignore")
                if "mangoapp" in cmdline:
                    found_pid = (pid, proc_path)
                    break
            except (ValueError, OSError):
                continue
        if found_pid is None:
            logging.error("mangoapp process not found")
            time.sleep(2)
            if self._find_count + 1 < 3:
                self._find_count += 1
                return self.find_config_path(True)
            self._find_count = 0
            return False
        _pid, proc_path = found_pid
        try:
            with open(f"{proc_path}/environ", "rb") as handle:
                environ = handle.read().decode(errors="ignore")
        except OSError as exc:
            logging.error(exc)
            return False
        for env in environ.split("\0"):
            if env.startswith("MANGOHUD_CONFIGFILE="):
                self._config_path = env.split("=", 1)[1]
                self._found = True
                self._inotify.add_watch(self._config_path, IN_MODIFY, self._on_config_changed)
                logging.info(f"mangoapp config: {self._config_path}")
                return True
        return False

    def _on_config_changed(self, _path):
        self.overwrite_config()

    def _parse_flag(self, config):
        if not config:
            return None
        match = re.fullmatch(rf"{re.escape(CONFIG_FLAG)}=([0-4])", config.splitlines()[0])
        return int(match.group(1)) if match else None

    def overwrite_config(self):
        if not self._found or not self._config_path:
            return
        try:
            with open(self._config_path, "r", encoding="utf-8") as handle:
                now_config = handle.read().strip()
        except OSError as exc:
            logging.error(exc)
            return
        flag_index = self._parse_flag(now_config)
        if now_config.startswith(CONFIG_FLAG):
            if flag_index is None:
                self._steam_index = -1
                return
            self._steam_index = flag_index
        else:
            self._steam_index = -1
            for index, variants in enumerate(STEAM_CONFIG):
                if now_config in variants:
                    self._steam_index = index
                    break
                for variant in variants:
                    if variant.replace("mangoapp_steam\n", "") == now_config:
                        self._steam_index = index
                        break
                if self._steam_index >= 0:
                    break
        if not 0 <= self._steam_index <= 4:
            return
        write_str = build_config(self._options, self._steam_index)
        if write_str.strip() != now_config:
            with open(self._config_path, "w", encoding="utf-8") as handle:
                handle.write(write_str)
            logging.debug(f"wrote Simple HUD config for level {self._steam_index}")

    def register(self):
        self.find_config_path(True)
        self.overwrite_config()
        self._inotify.run()

    def unregister(self):
        self._inotify.stop()


class Plugin:
    async def _main(self):
        self.settings = SettingsManager(
            name="config", settings_directory=decky.DECKY_PLUGIN_SETTINGS_DIR
        )
        saved = self.settings.getSetting(SETTINGS_KEY)
        self._hud = SimpleHud()
        if isinstance(saved, dict):
            self._hud.set_options(saved)
        self._hud.register()
        decky.logger.info("Simple HUD started")

    async def _unload(self):
        self._hud.unregister()
        decky.logger.info("Simple HUD stopped")

    async def get_options(self):
        return self._hud._options

    async def set_options(self, options):
        self.settings.setSetting(SETTINGS_KEY, sanitize_options(options))
        self._hud.set_options(options)
        if self._hud.find_config_path(False):
            self._hud.overwrite_config()
        return True

    async def reload_config_path(self):
        if self._hud.find_config_path(True):
            self._hud.overwrite_config()
            return True
        return False
