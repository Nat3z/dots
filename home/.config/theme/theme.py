#!/usr/bin/env python3
"""Colours for waybar, the app menu and the Wallpapers app, chosen per wallpaper.

  theme.py                     apply the theme of the current wallpaper
  theme.py set THEME [IMAGE]   choose auto, a preset name or #rrggbb for a wallpaper
  theme.py list                show the choices

Results go to colors.css, which the style sheets import. Choices are kept in
themes.json; wallpapers that are not listed there use "auto".
"""
import colorsys, fcntl, json, math, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
CURRENT = os.path.expanduser("~/.config/hypr/wallpapers/current")
CSS = os.path.join(HERE, "colors.css")
CHOICES = os.path.join(HERE, "themes.json")
CACHE = os.path.expanduser("~/.cache/wallpaper-themes.json")
VERSION = 1  # raise after changing how palettes are made, to ignore the cache

KEYS = ("base", "mantle", "surface", "overlay", "dim", "text", "accent", "second",
        "good", "warn", "bad")
PRESETS = {name: dict(zip(KEYS, ("#" + c for c in colours.split())))
           for name, colours in {
    "Catppuccin":  "1e1e2e 181825 313244 45475a 7f849c cdd6f4 89b4fa 89dceb a6e3a1 f9e2af f38ba8",
    "Decay Green": "0d0f18 0a0c13 1c1e27 2c2f3b 6c7080 cbced3 90ceaa 93cee9 90ceaa ecd3a0 dd6777",
    "Tokyo Night": "1a1b26 16161e 292e42 414868 737aa2 c0caf5 7aa2f7 7dcfff 9ece6a e0af68 f7768e",
    "Gruvbox":     "282828 1d2021 3c3836 504945 928374 ebdbb2 fabd2f 8ec07c b8bb26 fe8019 fb4934",
    "Nord":        "2e3440 272c36 3b4252 4c566a 8490a8 e5e9f0 88c0d0 81a1c1 a3be8c ebcb8b d0707a",
    "Rosé Pine":   "191724 14121d 26233a 403d52 817c9c e0def4 ebbcba 9ccfd8 8fc5a5 f6c177 eb6f92",
    "Dracula":     "282a36 21222c 3a3d4e 4d5066 7f8bb3 f8f8f2 bd93f9 8be9fd 50fa7b f1fa8c ff5555",
}.items()}


# ── colour maths (OKLCH: equal steps look equal, whatever the hue) ───────────

def to_lch(r, g, b):
    r, g, b = (c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in (r, g, b))
    l = (.4122214708 * r + .5363325363 * g + .0514459929 * b) ** (1 / 3)
    m = (.2119034982 * r + .6806995451 * g + .1073969566 * b) ** (1 / 3)
    s = (.0883024619 * r + .2817188376 * g + .6299787005 * b) ** (1 / 3)
    a = 1.9779984951 * l - 2.4285922050 * m + .4505937099 * s
    b = .0259040371 * l + .7827717662 * m - .8086757660 * s
    return (.2104542553 * l + .7936177850 * m - .0040720468 * s,
            math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360)


def to_hex(light, chroma, hue):
    while True:  # reduce chroma until the screen can show the colour
        a, b = chroma * math.cos(math.radians(hue)), chroma * math.sin(math.radians(hue))
        l = (light + .3963377774 * a + .2158037573 * b) ** 3
        m = (light - .1055613458 * a - .0638541728 * b) ** 3
        s = (light - .0894841775 * a - 1.2914855480 * b) ** 3
        rgb = (4.0767416621 * l - 3.3077115913 * m + .2309699292 * s,
               -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s,
               -.0041960863 * l - .7034186147 * m + 1.7076147010 * s)
        if all(-.001 <= c <= 1.001 for c in rgb) or chroma < .002:
            break
        chroma *= .95
    out = (min(1, max(0, c)) for c in rgb)
    return "#" + "".join(f"{round(255 * (12.92 * c if c <= .0031308 else 1.055 * c ** (1 / 2.4) - .055)):02x}"
                         for c in out)


def apart(a, b):
    return abs((a - b + 180) % 360 - 180)


def build(hue, chroma, second=None, tint=None):
    """Full dark palette from an accent hue. Lightness is fixed so text stays readable."""
    tint = hue if tint is None else tint
    second = (hue + 50) % 360 if second is None else second
    grey = min(1, chroma / .06)  # colourless wallpapers give neutral greys
    accent = min(.125, max(chroma, .085 * grey))
    p = {"base": (.235, .026), "mantle": (.205, .023), "surface": (.325, .032),
         "overlay": (.40, .034), "dim": (.63, .034), "text": (.885, .026)}
    p = {k: to_hex(l, c * grey, tint) for k, (l, c) in p.items()}
    return p | {"accent": to_hex(.78, accent, hue), "second": to_hex(.83, accent * .75, second),
                "good": "#a6e3a1", "warn": "#f9e2af", "bad": "#f38ba8"}


def from_colour(value):
    rgb = [int(value[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    _, chroma, hue = to_lch(*rgb)
    return build(hue, chroma)


def from_image(path):
    raw = subprocess.run(["magick", path + "[0]", "-alpha", "off", "-colorspace", "sRGB",
                          "-resize", "72x72!", "-depth", "8", "rgb:-"],
                         check=True, capture_output=True).stdout
    # Vote per 10° of hue: strong colours count most, near-black and near-white little.
    votes, area = [0.0] * 36, [0.0] * 36
    pixels = [to_lch(*(c / 255 for c in raw[i:i + 3])) for i in range(0, len(raw) - 2, 3)]
    for light, chroma, hue in pixels:
        bin_ = int(hue / 10) % 36
        area[bin_] += min(chroma, .05)
        if light > .25 and chroma > .02:
            votes[bin_] += chroma ** 1.5 * min(1, (light - .2) / .3)
    if sum(votes) < .00025 * len(pixels):  # hardly any colour anywhere
        tint = area.index(max(area)) * 10 + 5
        average = sum(p[1] for p in pixels) / max(1, len(pixels))
        return build(tint, min(.05, average * 2))
    smooth = [votes[i] + .6 * (votes[i - 1] + votes[(i + 1) % 36]) for i in range(36)]
    best = smooth.index(max(smooth))

    def average(bin_):  # exact hue and typical strength around a peak
        near = [(c, h) for l, c, h in pixels if l > .25 and c > .02 and apart(h, bin_ * 10 + 5) < 16]
        x = sum(c * math.cos(math.radians(h)) for c, h in near)
        y = sum(c * math.sin(math.radians(h)) for c, h in near)
        total = sum(c for c, _ in near) or 1
        return math.degrees(math.atan2(y, x)) % 360, sum(c * c for c, _ in near) / total
    hue, chroma = average(best)
    others = [(v, i) for i, v in enumerate(smooth) if apart(i * 10 + 5, hue) >= 45]
    weight, other = max(others)
    second = average(other)[0] if weight > .12 * smooth[best] else None
    return build(hue, chroma, second)


# ── choices ─────────────────────────────────────────────────────────────────

def load(path):
    try:
        with open(path) as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(path + ".tmp", path)


def is_colour(text):
    return (isinstance(text, str) and len(text) == 7 and text[0] == "#"
            and all(c in "0123456789abcdefABCDEF" for c in text[1:]))


def choice(image):
    chosen = load(CHOICES).get(os.path.basename(image), "auto")
    return chosen if chosen in PRESETS or is_colour(chosen) else "auto"


def auto(image):
    stat = os.stat(image)
    key = f"{image} {stat.st_mtime_ns} {stat.st_size} v{VERSION}"
    cache = load(CACHE)
    if key not in cache:
        palette = from_image(image)
        cache = {k: v for k, v in load(CACHE).items() if not k.startswith(image + " ")}
        cache[key] = palette
        save(CACHE, cache)
    return cache[key]


def palette(image, name=None):
    name = name or choice(image)
    if name in PRESETS:
        return PRESETS[name]
    if is_colour(name):
        return from_colour(name)
    try:
        return auto(image)
    except (OSError, subprocess.CalledProcessError):
        return PRESETS["Catppuccin"]


def locked(work):
    with open(os.path.join(HERE, ".lock"), "w") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX)  # the last change always wins
        return work()


def write():
    colours = palette(os.path.realpath(CURRENT))
    text = ("/* Written by theme.py for the current wallpaper. Edits here are overwritten. */\n"
            + "".join(f"@define-color {k} {colours[k].lower()};\n" for k in KEYS))
    data = text.encode()
    # Waybar watches this exact file, so it is overwritten in place. The length
    # never changes, so there is no moment where the file is empty or cut off.
    same = os.path.exists(CSS) and os.path.getsize(CSS) == len(data)
    with open(CSS, "r+b" if same else "wb", buffering=0) as f:
        if not same or f.read() != data:
            f.seek(0)
            f.write(data)


def apply():
    locked(write)


def choose(name, image):
    def work():
        data = load(CHOICES)
        data.pop(os.path.basename(image), None)
        if name != "auto":
            data[os.path.basename(image)] = name
        save(CHOICES, data)
        write()
    locked(work)


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args == ["apply"]:
        apply()
    elif args[0] == "list":
        print("\n".join(["auto", *PRESETS, "#rrggbb (any colour)"]))
    elif args[0] == "set" and len(args) in (2, 3):
        wanted = next((n for n in ("auto", *PRESETS) if n.lower() == args[1].lower()), args[1])
        if wanted != "auto" and wanted not in PRESETS and not is_colour(wanted):
            sys.exit(f"Unknown theme: {args[1]} (see theme.py list)")
        choose(wanted, os.path.realpath(args[2] if len(args) == 3 else CURRENT))
    else:
        sys.exit(__doc__)
