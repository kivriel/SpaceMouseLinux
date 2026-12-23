"""Per-user SpaceMouse settings shared by GTK and the Onshape bridge."""
import ctypes as C
import json
import re
import os
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "konfigurasjon/standard.conf"
if (ROOT / ".git").is_dir():
    SETTINGS = BASE.parent / f"settings-{os.getuid()}.local.json"
    LEGACY = BASE.parent / f"buttons-{os.getuid()}.local.json"
else:
    SETTINGS = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home()/".config") / "spacemouse3d/settings.json"
    LEGACY = SETTINGS.with_name("buttons.json")

# The wired 046d:c62b report descriptor contains gaps between button usages.
IDS = (1, 2, 3, 5, 6, 9, 13, 14, 15, 16, 23, 24, 25, 26, 27)
ACTIONS = {
    "": "Unassigned",
    "fit": "Zoom to Fit",
    "zoom_in": "Zoom in",
    "zoom_out": "Zoom out",
    "left90": "Roll left 90°",
    "right90": "Roll right 90°",
    "precision": "Precision (hold)",
    "translate": "Pan and zoom only (hold)",
    "rotate": "Rotate only (hold)",
    "pause": "Pause navigation (hold)",
}
VIEWS = ("front", "back", "left", "right", "top", "bottom", "isometric", "trimetric", "dimetric")
ANGLES = (15, 30, 45, 90, 180)
DIRECTIONS = {"left":"Roll left", "right":"Roll right", "up":"Rotate up", "down":"Rotate down"}
ROTATIONS = {f"{d}{angle}": (d, angle) for d in DIRECTIONS for angle in ANGLES}
AXES = {"pan":"Pan only", "zoom":"Zoom only", "lock_x":"Lock X", "lock_y":"Lock Y", "lock_z":"Lock Z"}
KEYS = {"undo":"Ctrl+Z", "redo":"Ctrl+Y", "escape":"Escape", "delete":"Delete",
        "window":"W", "shortcuts":"Shift+slash"}
MODIFIERS = {"ctrl":"Ctrl", "shift":"Shift", "alt":"Alt"}
ACTIONS.update({"selection":"Zoom to Selection", "reset":"Reset view", "perspective":"Perspective",
                "orthographic":"Orthographic", "window":"Zoom to Window", "shortcuts":"Show shortcuts"})
ACTIONS.update({v:v.title() for v in VIEWS})
ACTIONS.update({k:f"{DIRECTIONS[d]} {n}°" for k,(d,n) in ROTATIONS.items()})
ACTIONS.update({k:v+" (hold)" for k,v in {**AXES, **MODIFIERS}.items()})
ACTIONS.update({k:k.title() for k in ("undo","redo","escape","delete")})
HELD = {"precision","translate","rotate","pause",*AXES}
ON_PRESS = set(ACTIONS) - HELD - set(MODIFIERS) - set(KEYS) - {""}
CHORD = re.compile(r"(?:Ctrl\+)?(?:Shift\+)?(?:Alt\+)?(?:[A-Z0-9]|F[1-9]|F1[0-2]|Space|Tab|Return|Escape|Delete|BackSpace|Left|Right|Up|Down|slash|minus|equal|period|comma)")


def custom(value):
    if not isinstance(value, str) or not value.startswith("keys:"):
        return False
    chords = value[5:].split(",")
    return len(chords) <= 4 and all(CHORD.fullmatch(c) for c in chords)


def describe(value):
    return " → ".join(value[5:].split(",")) if custom(value) else ACTIONS[value]


def defaults():
    result = dict.fromkeys(IDS, "")
    for line in BASE.read_text().splitlines():
        parts = line.partition("#")[0].split()
        if parts and parts[0] in ("button", "knapp"):
            _, key, value = parts
            if int(key) in result:
                result[int(key)] = {"presisjon":"precision", "flytt":"translate",
                                    "roter":"rotate"}.get(value, value)
    return result


def validate(mapping):
    if set(mapping) != set(IDS) or any(not isinstance(a, str) or (a not in ACTIONS and not custom(a))
                                      for a in mapping.values()):
        raise ValueError("Invalid button settings. Restore defaults in Buttons.")
    return mapping


NAMES = ("X", "Y", "Z", "Rx", "Ry", "Rz")
FORMAT = "3d-space-mouse-settings"
VERSION = 2
GROUPS = {"X": "pan", "Y": "zoom", "Z": "pan",
          "Rx": "rotation", "Ry": "rotation", "Rz": "rotation"}
SPEEDS = ("overall", "pan", "zoom", "rotation")


def effective_axes(data):
    """Combine percentage controls without changing the original axis calibration."""
    speeds = data["speeds"]
    axes = {}
    for name, (gain, zone, direction) in data["axes"].items():
        factor = speeds["overall"] * speeds[GROUPS[name]] / 10000
        axes[name] = [min(10.0, gain * factor), zone, direction]
    return axes


def base_axes():
    axes = {key: [1.0, 0, "normal"] for key in NAMES}
    seen = set()
    for line in BASE.read_text().splitlines():
        parts = line.partition("#")[0].split()
        if not parts or parts[0] in ("button", "knapp"):
            continue
        if len(parts) != 4 or parts[0] not in NAMES or parts[0] in seen:
            raise ValueError("Invalid axis in standard.conf")
        name, gain, zone, direction = parts
        seen.add(name)
        axes[name] = [float(gain), int(zone), "invert" if direction == "inverter" else direction]
    return axes


def profile(mapping, axes, speeds=None):
    if speeds is None:
        speeds = dict.fromkeys(SPEEDS, 100)
    if (not isinstance(speeds, dict) or set(speeds) != set(SPEEDS) or
            any(type(v) is not int or not 0 <= v <= 300 for v in speeds.values())):
        raise ValueError("Expected four speed percentages between 0 and 300.")
    validate(mapping)
    if not isinstance(axes, dict) or set(axes) != set(NAMES):
        raise ValueError("Expected settings for all six axes.")
    for key, values in axes.items():
        if not isinstance(values, list) or len(values) != 3:
            raise ValueError(f"Invalid settings for {key}.")
        gain, zone, direction = values
        if (type(gain) not in (int, float) or not 0 <= gain <= 10 or
                type(zone) is not int or not 0 <= zone <= 349 or
                direction not in ("normal", "invert")):
            raise ValueError(f"Invalid sensitivity, dead zone or direction for {key}.")
    return {"format": FORMAT, "version": VERSION, "axes": axes, "buttons": mapping, "speeds": speeds}


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate settings in file.")
    return result


def parse_file(path, *, legacy=False):
    if not path.is_file():
        raise ValueError("Select a regular JSON file.")
    with path.open("rb") as stream:
        raw = stream.read(65537)
    if len(raw) > 65536:
        raise ValueError("Settings file exceeds 64 KB.")
    try:
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Cannot read this JSON settings file.") from exc
    speeds = None
    if not legacy:
        fields = {"format", "version", "axes", "buttons"}
        if (not isinstance(data, dict) or data.get("format") != FORMAT or
                type(data.get("version")) is not int or data["version"] not in (1, VERSION)):
            raise ValueError("Choose a supported 3D Space Mouse Monitor settings export.")
        if data["version"] == VERSION:
            fields.add("speeds")
            speeds = data.get("speeds")
            if speeds is None:
                raise ValueError("Missing speed settings.")
        if set(data) != fields:
            raise ValueError("Unexpected or missing settings fields.")
    buttons = data if legacy else data["buttons"]
    if not isinstance(buttons, dict) or set(buttons) != {str(i) for i in IDS}:
        raise ValueError("Expected all 15 SpaceMouse button assignments.")
    return profile({i: buttons[str(i)] for i in IDS}, base_axes() if legacy else data["axes"], speeds)


def current():
    if SETTINGS.exists():
        return parse_file(SETTINGS)
    if LEGACY.exists():
        return parse_file(LEGACY, legacy=True)
    return profile(defaults(), base_axes())


def read():
    return current()["buttons"]


def write(path, data):
    """Publish one complete profile. Never expose a partial update to the bridge."""
    checked = profile(data["buttons"], data["axes"], data["speeds"])
    out = tempfile.NamedTemporaryFile(mode="w", encoding="utf8", dir=path.parent, delete=False)
    tmp = Path(out.name)
    try:
        with out:
            json.dump(checked, out, indent=2, allow_nan=False)
            out.write("\n")
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def export(path):
    if path.suffix.lower() != ".json" or path.is_symlink() or path.resolve() in {
            x.resolve() for x in (SETTINGS, LEGACY, BASE)}:
        raise ValueError("Choose a separate .json file for export.")
    write(path, current())


def apply(data):
    SETTINGS.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    write(SETTINGS, data)


def save(mapping):
    data = current() if SETTINGS.exists() else profile(mapping, base_axes())
    apply(profile(mapping, data["axes"], data["speeds"]))


def revision():
    for path in (SETTINGS, LEGACY):
        try:
            info = path.stat()
            return path, info.st_ino, info.st_mtime_ns
        except FileNotFoundError:
            continue
    return None


def load(lib, buf):
    data = current()
    mapping = data["buttons"]
    lines = [f"{key} {gain} {zone} {direction}"
             for key, (gain, zone, direction) in effective_axes(data).items()]
    # Non-motion actions are handled by the bridge.
    native = HELD | {"fit", "left90", "right90", "zoom_in", "zoom_out"}
    lines.extend(f"button {i} {a}" for i, a in mapping.items() if a in native)
    lib.load_settings.argtypes = [C.c_char_p, C.c_char_p, C.c_size_t]
    lib.load_settings.restype = C.c_bool
    if not lib.load_settings("\n".join(lines).encode(), *buf):
        raise ValueError(buf[0].value.decode())
    return mapping
