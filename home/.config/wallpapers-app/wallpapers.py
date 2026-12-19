#!/usr/bin/env python3
"""Wallpaper picker. Shows ~/.config/hypr/wallpapers and applies the chosen image
with ~/.config/hypr/scripts/wallpaper.sh (which also updates the lock screen and
the colours). The bottom row picks the colour theme for the current wallpaper."""
import hashlib, os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

import gi
gi.require_version("Gdk", "4.0")
gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango

sys.path.insert(0, os.path.expanduser("~/.config/theme"))
import theme

FOLDER = os.path.expanduser("~/.config/hypr/wallpapers")
SCRIPT = os.path.expanduser("~/.config/hypr/scripts/wallpaper.sh")
THUMBS = os.path.expanduser("~/.cache/wallpapers-app")
FORMATS = (".png", ".jpg", ".jpeg", ".webp", ".gif")  # others become PNG when added
WIDTH, HEIGHT = 220, 124

CSS = """
window.wallpapers { background: @base; color: @text; }
.wallpapers * { font-family: "Inter"; font-size: 13px; }
.wallpapers .top { padding: 14px 16px 6px 18px; border-spacing: 8px; }
.wallpapers .heading { font-size: 16px; font-weight: 600; }
.wallpapers .status { color: @dim; }
.wallpapers .status.error { color: @bad; }
.wallpapers button { background: @surface; color: @text; border: none; box-shadow: none;
    border-radius: 10px; padding: 7px 14px; }
.wallpapers button:hover { background: @overlay; }
.wallpapers flowbox { padding: 8px 12px 14px 12px; }
.wallpapers flowboxchild { background: transparent; padding: 6px; border-radius: 14px; outline: none; }
.wallpapers flowboxchild:hover { background: alpha(@surface, 0.8); }
.wallpapers flowboxchild:focus-visible { background: alpha(@accent, 0.22); }
.wallpapers .thumb { background: @surface; border-radius: 10px; border: 2px solid transparent; }
.wallpapers .current .thumb { border-color: @accent; }
.wallpapers .current label { color: @accent; font-weight: 600; }
.wallpapers .themes { background: @mantle; padding: 10px 16px 12px 16px; border-spacing: 8px; }
.wallpapers .themes button { padding: 5px 11px; border: 2px solid transparent; }
.wallpapers .themes button.chosen { border-color: @accent; }
.wallpapers .themes flowbox { padding: 0; }
.wallpapers .themes flowboxchild { padding: 0; }
.wallpapers .themes flowboxchild:hover { background: transparent; }
.wallpapers.dropping { box-shadow: inset 0 0 0 3px @accent; }
"""


def current():
    return os.path.realpath(os.path.join(FOLDER, "current"))


def pretty(path):
    name = os.path.splitext(os.path.basename(path))[0].replace("_", " ").replace("-", " ")
    return name[:1].upper() + name[1:]


def images():
    return sorted((e.path for e in os.scandir(FOLDER)
                   if e.is_file() and not e.is_symlink() and e.name.lower().endswith(FORMATS)),
                  key=lambda p: os.path.basename(p).lower())


def thumbnail(path):
    """Path of a cached preview, made if needed. Raises if it is not an image."""
    key = f"{path} {os.stat(path).st_mtime_ns} {WIDTH}"
    out = os.path.join(THUMBS, hashlib.sha1(key.encode()).hexdigest() + ".jpg")
    if not os.path.exists(out):
        os.makedirs(THUMBS, exist_ok=True)
        size = f"{WIDTH * 2}x{HEIGHT * 2}"
        subprocess.run(["magick", path + "[0]", "-auto-orient", "-resize", size + "^",
                        "-gravity", "center", "-extent", size, "-quality", "88",
                        "jpg:" + out + ".tmp"], check=True, capture_output=True)
        os.replace(out + ".tmp", out)
    return out


def add_file(source):
    """Copy an image into the folder without replacing anything; returns its path."""
    stem, ext = os.path.splitext(os.path.basename(source))
    convert = ext.lower() not in FORMATS
    ext = ".png" if convert else ext
    if not convert:
        thumbnail(source)  # refuses files that are not images
    target, n = os.path.join(FOLDER, stem + ext), 2
    while os.path.lexists(target):
        target, n = os.path.join(FOLDER, f"{stem}-{n}{ext}"), n + 1
    if convert:
        partial = target + ".part"  # not listed, so a failure leaves no broken tile
        try:
            if subprocess.run(["magick", source + "[0]", "-auto-orient", "png:" + partial],
                              capture_output=True).returncode:
                # ImageMagick may lack AVIF/HEIC support; ffmpeg usually has it
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", source, "-frames:v", "1",
                                "-c:v", "png", "-f", "image2", partial],
                               check=True, capture_output=True)
            os.replace(partial, target)
        finally:
            if os.path.exists(partial):
                os.remove(partial)
    else:
        shutil.copyfile(source, target)
    return target


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Wallpapers", decorated=False,
                         default_width=840, default_height=640)
        self.add_css_class("wallpapers")
        self.pool = ThreadPoolExecutor(2)
        self.busy, self.queued = False, None
        self.tiles = {}

        top = Gtk.Box()
        top.add_css_class("top")
        heading = Gtk.Label(label="Wallpapers")
        heading.add_css_class("heading")
        self.status = Gtk.Label(hexpand=True, xalign=0, ellipsize=Pango.EllipsizeMode.END)
        self.status.add_css_class("status")
        add = Gtk.Button(label="Add image…")
        add.connect("clicked", self.choose)
        folder = Gtk.Button(label="Open folder")
        folder.connect("clicked", lambda _b: Gtk.FileLauncher.new(
            Gio.File.new_for_path(FOLDER)).launch(self, None, None))
        for w in (heading, self.status, folder, add):
            top.append(w)

        self.grid = Gtk.FlowBox(homogeneous=True, min_children_per_line=3, max_children_per_line=6,
                                selection_mode=Gtk.SelectionMode.NONE, valign=Gtk.Align.START,
                                activate_on_single_click=True)
        self.grid.connect("child-activated", lambda _g, child: self.apply(child.path))
        scroll = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.set_child(self.grid)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.append(top)
        box.append(scroll)
        box.append(self.build_themes())
        self.set_child(box)

        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", lambda _c, key, *_: key == Gdk.KEY_Escape and (self.close() or True))
        self.add_controller(keys)
        drop = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY)
        drop.connect("enter", lambda *_: self.add_css_class("dropping") or Gdk.DragAction.COPY)
        drop.connect("leave", lambda *_: self.remove_css_class("dropping"))
        drop.connect("drop", self.on_drop)
        self.add_controller(drop)

        self.colours = Gio.File.new_for_path(theme.CSS).monitor_file(Gio.FileMonitorFlags.NONE, None)
        self.colours.connect("changed", lambda *_: load_css())
        self.monitor = Gio.File.new_for_path(FOLDER).monitor_directory(Gio.FileMonitorFlags.NONE, None)
        self.monitor.connect("changed", self.on_folder_changed)
        self.pending_fill = 0
        self.fill()

    # ── colour theme of the current wallpaper ───────────────────────────────

    def build_themes(self):
        area = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        area.add_css_class("themes")
        self.theme_title = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END)
        self.theme_title.add_css_class("status")
        area.append(self.theme_title)
        row = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=12,
                          column_spacing=6, row_spacing=6)
        self.chips = {}
        for name in ("auto", *theme.PRESETS, "custom"):
            text = Gtk.Label()
            chip = Gtk.Button(child=text)
            chip.connect("clicked", self.on_chip, name)
            child = Gtk.FlowBoxChild(child=chip, focusable=False)
            row.append(child)
            self.chips[name] = (chip, text)
        self.chips["auto"][0].set_tooltip_text("Colors taken from the wallpaper")
        area.append(row)
        return area

    def show_theme(self):
        image = current()
        chosen = theme.choice(image)
        active = chosen if chosen in self.chips else "custom"
        self.theme_title.set_text(f"Colors for {pretty(image)}")
        for name, (chip, text) in self.chips.items():
            (chip.add_css_class if name == active else chip.remove_css_class)("chosen")
            if name in theme.PRESETS:
                self.paint_chip(text, name, theme.PRESETS[name])
            elif name == "custom":
                self.paint_chip(text, "Custom…", theme.from_colour(chosen) if active == name else None)
        self.paint_chip(self.chips["auto"][1], "Auto", None)

        def work():  # reading the image takes a moment the first time
            colours = theme.palette(image, "auto")
            GLib.idle_add(lambda: current() == image and self.paint_chip(
                self.chips["auto"][1], "Auto", colours) and False)
        self.pool.submit(work)

    @staticmethod
    def paint_chip(text, name, colours):
        name = GLib.markup_escape_text(name)
        if colours:
            name = (f'<span foreground="{colours["accent"]}">●</span>'
                    f'<span foreground="{colours["second"]}">●</span>  ' + name)
        text.set_markup(name)

    def on_chip(self, _chip, name):
        image = current()
        if name != "custom":
            self.set_theme(name, image)
            return
        start = Gdk.RGBA()
        chosen = theme.choice(image)
        start.parse(chosen if theme.is_colour(chosen) else theme.palette(image)["accent"])

        def picked(dialog, result):
            try:
                c = dialog.choose_rgba_finish(result)
            except GLib.Error:
                return  # cancelled
            self.set_theme("#" + "".join(f"{round(v * 255):02x}" for v in (c.red, c.green, c.blue)),
                           image)
        Gtk.ColorDialog(title="Accent color", with_alpha=False).choose_rgba(self, start, None, picked)

    def set_theme(self, name, image):
        try:
            theme.choose(name, image)
        except OSError as error:
            self.say(str(error), error=True)
        self.show_theme()

    def say(self, text, error=False):
        self.status.set_text(text)
        (self.status.add_css_class if error else self.status.remove_css_class)("error")

    def on_folder_changed(self, *_):
        if self.pending_fill:
            GLib.source_remove(self.pending_fill)
        self.pending_fill = GLib.timeout_add(250, self.refill)

    def refill(self):
        self.pending_fill = 0
        if images() != list(self.tiles):
            self.fill()
        self.mark()
        return False

    def fill(self):
        self.grid.remove_all()
        self.tiles = {}
        for path in images():
            self.tiles[path] = self.tile(path)
            self.grid.append(self.tiles[path])
        self.mark()
        chosen = self.tiles.get(current())
        if chosen:
            chosen.grab_focus()

    def tile(self, path):
        child = Gtk.FlowBoxChild()
        child.path = path
        picture = Gtk.Picture(content_fit=Gtk.ContentFit.COVER, overflow=Gtk.Overflow.HIDDEN)
        picture.set_size_request(WIDTH, HEIGHT)
        picture.add_css_class("thumb")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.append(picture)
        box.append(Gtk.Label(label=pretty(path), max_width_chars=20,
                             ellipsize=Pango.EllipsizeMode.END))
        child.set_child(box)
        child.set_cursor_from_name("pointer")
        click = Gtk.GestureClick(button=3)
        click.connect("pressed", lambda _g, _n, x, y: self.context_menu(child, x, y))
        child.add_controller(click)

        def load():
            try:
                thumb = thumbnail(path)
            except (OSError, subprocess.CalledProcessError):
                return
            GLib.idle_add(lambda: picture.set_filename(thumb) and False)
        self.pool.submit(load)
        return child

    def mark(self):
        now = current()
        for path, child in self.tiles.items():
            (child.add_css_class if path == now else child.remove_css_class)("current")
        self.show_theme()

    def apply(self, path):
        if self.busy:  # finish the running change first, then do only the newest click
            self.queued = path
            return
        self.busy = True

        def done(process, result):
            process.wait_finish(result)
            self.busy = False
            if not process.get_successful():
                self.say("Could not set that wallpaper", error=True)
            else:
                self.say("")
            self.mark()
            if self.queued:
                path, self.queued = self.queued, None
                self.apply(path)
        try:
            Gio.Subprocess.new([SCRIPT, path], Gio.SubprocessFlags.NONE).wait_async(None, done)
        except GLib.Error as error:
            self.busy = False
            self.say(error.message, error=True)

    def choose(self, _button):
        only = Gtk.FileFilter(name="Images")
        only.add_mime_type("image/*")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(only)
        dialog = Gtk.FileDialog(title="Add wallpapers", filters=filters)

        def chosen(dialog, result):
            try:
                files = dialog.open_multiple_finish(result)
            except GLib.Error:
                return  # cancelled
            self.add_files([f.get_path() for f in files])
        dialog.open_multiple(self, None, chosen)

    def on_drop(self, _target, files, _x, _y):
        self.remove_css_class("dropping")
        self.add_files([f.get_path() for f in files.get_files()])
        return True

    def add_files(self, paths):
        self.say("Adding…")

        def work():
            added, failed = [], []
            for path in paths:
                try:
                    added.append(add_file(path))
                except (OSError, TypeError, subprocess.CalledProcessError):
                    failed.append(os.path.basename(path or "file"))
            GLib.idle_add(finish, added, failed)

        def finish(added, failed):
            self.refill()
            if failed:
                self.say("Not a usable image: " + ", ".join(failed), error=True)
            else:
                self.say(f"Added {len(added)}")
            return False
        self.pool.submit(work)

    def context_menu(self, child, x, y):
        pop = Gtk.Popover()
        pop.set_parent(child)
        spot = Gdk.Rectangle()
        spot.x, spot.y, spot.width, spot.height = int(x), int(y), 1, 1
        pop.set_pointing_to(spot)
        in_use = child.path == current()
        button = Gtk.Button(label="In use, can't delete" if in_use else "Move to trash",
                            sensitive=not in_use)

        def trash(_b):
            pop.popdown()
            try:
                Gio.File.new_for_path(child.path).trash(None)
            except GLib.Error as error:
                self.say(error.message, error=True)
        button.connect("clicked", trash)
        pop.set_child(button)
        pop.connect("closed", lambda p: GLib.idle_add(p.unparent))
        pop.popup()


PROVIDER = Gtk.CssProvider()


def load_css():
    try:
        with open(theme.CSS) as f:
            colours = f.read()
    except OSError:
        colours = "".join(f"@define-color {k} {v};" for k, v in theme.PRESETS["Catppuccin"].items())
    PROVIDER.load_from_string(colours + CSS)
    Gtk.StyleContext.add_provider_for_display(
        Gdk.Display.get_default(), PROVIDER, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)


def main():
    app = Gtk.Application(application_id="local.wallpapers")

    def activate(app):
        window = app.get_active_window()
        if not window:
            load_css()
            window = Window(app)
        window.present()
    app.connect("activate", activate)
    return app.run(sys.argv[:1])


if __name__ == "__main__":
    sys.exit(main())
