"""Overlay showing the lock screen's background that fades out over the desktop.

  --lock     wait for the running hyprlock to exit, then fade; also drives the
             hover states of the power buttons (started by hyprlock.conf)
  --login    show at once, hold briefly while the desktop starts, then fade
"""
import fcntl, json, os, socket, subprocess, sys, time

# Drop pipes inherited from hyprlock: it waits for them to close before it can
# exit, so keeping them open would deadlock the two.
os.closerange(3, 1024)

import gi
gi.require_version("Gdk", "4.0")
gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, GLib, Gtk, Gtk4LayerShell as LS
import cairo

FADE = 0.9          # seconds
LOGIN_HOLD = 1.5    # seconds
BG = os.path.expanduser("~/.cache/hyprlock/bg.png")
RUN = os.path.join(os.environ["XDG_RUNTIME_DIR"], "lockui")
# name, x offset from screen centre; y from bottom (physical px, as hyprlock.conf)
BUTTONS = [("suspend", -90), ("reboot", 0), ("poweroff", 90)]
BTN_Y, BTN_R = 85, 25

pid = None
if sys.argv[1:2] == ["--lock"]:
    os.makedirs(RUN, exist_ok=True)
    # one helper only (hyprlock runs the label once per monitor)
    guard = open(os.path.join(RUN, ".guard"), "w")
    try:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit(0)
    found = subprocess.run(["pidof", "-s", "hyprlock"], capture_output=True, text=True).stdout
    if not found.strip():
        sys.exit(0)
    pid = int(found)
    for stale in ("armed", "buttons"):
        if os.path.exists(f"{RUN}/{stale}"):
            os.remove(f"{RUN}/{stale}")
loop = GLib.MainLoop()
windows = []


def hypr(cmd):
    path = f"{os.environ['XDG_RUNTIME_DIR']}/hypr/{os.environ['HYPRLAND_INSTANCE_SIGNATURE']}/.socket.sock"
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(0.5)
        s.connect(path)
        s.sendall(cmd.encode())
        out = b""
        while chunk := s.recv(8192):
            out += chunk
    return out.decode()


def put(name, text):
    tmp = f"{RUN}/.{name}"
    with open(tmp, "w") as f:
        f.write(text + "\n")
    os.replace(tmp, f"{RUN}/{name}")


def show():
    texture = Gdk.Texture.new_from_filename(BG)
    mons = Gdk.Display.get_default().get_monitors()
    for i in range(mons.get_n_items()):
        w = Gtk.Window()
        LS.init_for_window(w)
        LS.set_namespace(w, "curtain")
        LS.set_monitor(w, mons.get_item(i))
        LS.set_layer(w, LS.Layer.OVERLAY)
        LS.set_exclusive_zone(w, -1)
        LS.set_keyboard_mode(w, LS.KeyboardMode.NONE)
        for e in (LS.Edge.TOP, LS.Edge.BOTTOM, LS.Edge.LEFT, LS.Edge.RIGHT):
            LS.set_anchor(w, e, True)
        pic = Gtk.Picture.new_for_paintable(texture)
        pic.set_content_fit(Gtk.ContentFit.COVER)
        w.set_child(pic)
        w.pic = pic
        # let clicks through to whatever is underneath
        w.connect("map", lambda w: w.get_surface().set_input_region(cairo.Region()))
        w.present()
        windows.append(w)
    return False


def fade():
    start = time.monotonic()

    def step():
        t = min((time.monotonic() - start) / FADE, 1)
        eased = t * t * (3 - 2 * t)
        for w in windows:
            w.pic.set_opacity(1 - eased)
        if t >= 1:
            loop.quit()
        return t < 1

    GLib.timeout_add(8, step)
    return False


def alive():
    try:
        with open(f"/proc/{pid}/comm") as f:
            return f.read().strip() == "hyprlock"
    except OSError:
        return False


def is_locked():
    return json.loads(hypr("j/locked"))["locked"]


was_locked = False


def watch_exit():
    # go by the compositor's lock state, not just the process: the desktop must
    # never stay covered because hyprlock is slow to exit
    if alive():
        try:
            if not was_locked or is_locked():
                return True
        except (OSError, ValueError, KeyError):
            return True
    if windows:
        fade()
    else:
        loop.quit()
    return False


def wait_locked():
    # never cover the desktop before the lock itself is up
    global was_locked
    try:
        if is_locked():
            was_locked = True
            GLib.timeout_add(300, lambda: show() if is_locked() else False)
            GLib.timeout_add(80, hover)
            return False
    except (OSError, ValueError, KeyError):
        pass
    return alive()


def monitors():
    now = time.monotonic()
    if now - monitors.at > 3:
        monitors.at, monitors.value = now, json.loads(hypr("j/monitors"))
    return monitors.value


monitors.at, monitors.value = -10, []

level = {n: 0.0 for n, _ in BUTTONS}
shown = {}


def hover():
    if windows and windows[0].pic.get_opacity() < 1 or not alive():
        return False
    try:
        cx, cy = (float(v) for v in hypr("cursorpos").split(","))
        mon = next(m for m in monitors()
                   if 0 <= cx - m["x"] < m["width"] / m["scale"]
                   and 0 <= cy - m["y"] < m["height"] / m["scale"])
        px, py = (cx - mon["x"]) * mon["scale"], (cy - mon["y"]) * mon["scale"]
    except (OSError, ValueError, KeyError, StopIteration):
        return True
    armed = None
    try:
        with open(f"{RUN}/armed") as f:
            name, stamp = f.read().split()
        if time.time() * 1000 - int(stamp) <= 4000:
            armed = name
    except (OSError, ValueError):
        pass
    discs = ""
    for name, off in BUTTONS:
        over = (px - mon["width"] / 2 - off) ** 2 + (py - mon["height"] + BTN_Y) ** 2 <= BTN_R ** 2
        goal = 1.0 if over or armed == name else 0.0
        level[name] += max(-0.5, min(0.5, goal - level[name]))
        color = "#f38ba8" if armed == name else "#89b4fa"
        discs += f'<span foreground="{color}" alpha="{max(1, round(level[name] * 90))}%">●</span>'
    # letter_spacing makes the pitch match the 90px button spacing
    discs = f'<span letter_spacing="47923">{discs}</span>'
    if shown.get("buttons") != discs:
        shown["buttons"] = discs
        put("buttons", discs)
    return True


Gtk.init()
css = Gtk.CssProvider()
css.load_from_string("window { background: transparent; }")
Gtk.StyleContext.add_provider_for_display(
    Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER)
if pid:
    GLib.timeout_add(30, wait_locked)
    GLib.timeout_add(30, watch_exit)
else:
    show()
    GLib.timeout_add(int(LOGIN_HOLD * 1000), fade)
    GLib.timeout_add_seconds(8, loop.quit)  # never leave the desktop covered
loop.run()
