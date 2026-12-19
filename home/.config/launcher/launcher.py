#!/usr/bin/env python3
"""Application menu attached to waybar (SUPER+SPACE, or the Arch button).

  launcher.py            open/close the menu (starts the daemon if needed)
  launcher.py --daemon   stay resident without opening, so the menu opens instantly

Sizes are in style.css; colours come from ~/.config/theme. Pinned apps and launch counts are in
~/.local/state/launcher.json.
"""
import ctypes, json, os, shlex, subprocess, sys

# The resident process should stay on the integrated GPU (Vulkan wakes NVIDIA).
INHERITED_RENDERER = os.environ.get("GSK_RENDERER")
os.environ.setdefault("GSK_RENDERER", "gl")
ctypes.CDLL("libgtk4-layer-shell.so.0")  # has to load before libwayland-client

import gi
gi.require_version("Gdk", "4.0")
gi.require_version("Gtk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, Gio, GLib, GObject, Gtk, Graphene, Pango, Gtk4LayerShell as LS

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.expanduser("~/.local/state/launcher.json")
ROFI_HISTORY = os.path.expanduser("~/.cache/rofi3.druncache")
TERMINAL = ["kitty", "-e"]
COLUMNS = 4

DEFAULT_PINS = [
    "zen.desktop", "kitty.desktop", "org.kde.dolphin.desktop", "OpenGameInstaller.desktop",
    "steam.desktop", "vesktop.desktop", "cider.desktop", "code-oss.desktop",
]

# An app goes in the first category that matches, so Steam (Network;Game) is a game.
CATEGORIES = [
    ("Games", "applications-games", {"Game"}),
    ("Development", "applications-development", {"Development"}),
    ("Graphics", "applications-graphics", {"Graphics"}),
    ("Office", "applications-office", {"Office"}),
    ("Media", "applications-multimedia", {"AudioVideo", "Audio", "Video"}),
    ("Internet", "applications-internet", {"Network"}),
    ("Settings", "systemsettings", {"Settings"}),
    ("System", "applications-system", {"System"}),
    ("Utilities", "applications-utilities", {"Utility"}),
]
OTHER = ("Other", "package-x-generic")

# Replacement icons for apps whose own icon file is missing
ICONS = {"OpenGameInstaller.desktop": "~/.local/share/OpenGameInstaller/favicon.png"}

# label, icon, command, needs a second click
POWER = [
    ("Lock", "system-lock-screen-symbolic", ["loginctl", "lock-session"], False),
    ("Sleep", "weather-clear-night-symbolic", ["systemctl", "suspend"], False),
    ("Log out", "system-log-out-symbolic", ["hyprctl", "dispatch", "hl.dsp.exit()"], True),
    ("Restart", "system-reboot-symbolic", ["systemctl", "reboot"], True),
    ("Shut down", "system-shutdown-symbolic", ["systemctl", "poweroff"], True),
]


class App:
    def __init__(self, info):
        self.info = info
        self.id = info.get_id()
        self.name = info.get_display_name()
        self.about = info.get_description() or info.get_generic_name() or ""
        tags = set((info.get_categories() or "").split(";"))
        self.category = next((c[0] for c in CATEGORIES if c[2] & tags), OTHER[0])
        self.low = self.name.lower()
        self.words = self.low.replace("-", " ").replace(":", " ").split()
        self.initials = "".join(w[0] for w in self.words)
        self.extra = " ".join([
            info.get_generic_name() or "", *info.get_keywords(),
            os.path.basename(info.get_executable() or ""), self.category,
        ]).lower()

    def score(self, q):
        """How well the query matches; 0 hides the app."""
        if self.low == q:
            return 100
        if self.low.startswith(q):
            return 90
        if any(w.startswith(q) for w in self.words):
            return 80
        if len(q) > 1 and self.initials.startswith(q):
            return 70
        if q in self.low:
            return 60
        text = f"{self.low} {self.extra}"
        if all(part in text for part in q.split()):
            return 45
        if q in self.about.lower():
            return 30
        if len(q) > 2:  # letters in order: "dscrd" finds Discord
            rest = iter(self.low)
            if all(ch in rest for ch in q):
                return 15
        return 0


class State:
    def __init__(self):
        try:
            with open(STATE) as f:
                data = json.load(f)
        except (OSError, ValueError):
            data = {"pins": DEFAULT_PINS, "counts": self.rofi_counts()}
        self.pins = list(data.get("pins", []))
        self.counts = dict(data.get("counts", {}))

    @staticmethod
    def rofi_counts():
        counts = {}
        try:
            with open(ROFI_HISTORY) as f:
                for line in f:
                    n, _, app = line.strip().partition(" ")
                    if n.isdigit() and int(n):
                        counts[app] = int(n)
        except OSError:
            pass
        return counts

    def save(self):
        os.makedirs(os.path.dirname(STATE), exist_ok=True)
        with open(STATE + ".tmp", "w") as f:
            json.dump({"pins": self.pins, "counts": self.counts}, f, indent=2)
        os.replace(STATE + ".tmp", STATE)


def label(text, css, **props):
    w = Gtk.Label(label=text, ellipsize=Pango.EllipsizeMode.END, **props)
    w.add_css_class(css)
    return w


class Menu(Gtk.ApplicationWindow):
    def __init__(self, app, keyboard=LS.KeyboardMode.EXCLUSIVE):
        super().__init__(application=app, title="Launcher")
        self.add_css_class("launcher")
        self.state = State()
        self.apps = []
        self.view = "Favorites"
        self.items = []        # [(widget, App)] in display order
        self.lines = []        # item indexes per visual line, for arrow keys
        self.selected = -1
        self.pointer = None
        self.dropped = None    # id of the app just dropped on a new spot
        self.armed = None      # power button waiting for its second click
        self.stale = True

        # The surface covers everything below the bar so a click outside closes it.
        LS.init_for_window(self)
        LS.set_namespace(self, "launcher")
        LS.set_layer(self, LS.Layer.OVERLAY)
        LS.set_keyboard_mode(self, keyboard)
        for edge in (LS.Edge.TOP, LS.Edge.BOTTOM, LS.Edge.LEFT, LS.Edge.RIGHT):
            LS.set_anchor(self, edge, True)

        self.build()

        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.on_key)
        self.add_controller(keys)
        motion = Gtk.EventControllerMotion(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        motion.connect("motion", self.on_motion)
        self.add_controller(motion)
        outside = Gtk.GestureClick(button=0)
        outside.connect("pressed", self.on_press)
        self.add_controller(outside)

        self.monitor = Gio.AppInfoMonitor.get()
        self.monitor.connect("changed", self.on_apps_changed)

    # ── layout ──────────────────────────────────────────────────────────────

    def build(self):
        self.panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,
                             halign=Gtk.Align.START, valign=Gtk.Align.START)
        self.panel.add_css_class("panel")
        self.set_child(self.panel)

        self.entry = Gtk.Entry(placeholder_text="Search apps…", hexpand=True)
        self.entry.add_css_class("search")
        self.entry.set_icon_from_icon_name(Gtk.EntryIconPosition.PRIMARY, "system-search-symbolic")
        self.entry.connect("changed", self.on_search)
        self.entry.connect("icon-release", self.on_entry_icon)
        self.panel.append(self.entry)

        middle = Gtk.Box()
        middle.add_css_class("middle")
        self.panel.append(middle)

        self.sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.sidebar.add_css_class("categories")
        middle.append(self.sidebar)

        self.content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.content.add_css_class("content")
        self.scroll = Gtk.ScrolledWindow(hexpand=True, vexpand=True,
                                         hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.scroll.set_child(self.content)
        middle.append(self.scroll)

        self.panel.append(self.build_footer())

    def build_footer(self):
        footer = Gtk.Box()
        footer.add_css_class("footer")
        try:
            face = Gdk.Texture.new_from_filename(os.path.expanduser("~/.face"))
            avatar = Gtk.Image(paintable=face, pixel_size=26, overflow=Gtk.Overflow.HIDDEN,
                               valign=Gtk.Align.CENTER)
        except GLib.Error:
            avatar = Gtk.Image(icon_name="avatar-default-symbolic", pixel_size=20)
        avatar.add_css_class("avatar")
        footer.append(avatar)
        footer.append(label(GLib.get_user_name(), "user", hexpand=True, xalign=0))

        self.power = []
        for spec in POWER:
            text, icon, _, _ = spec
            button = Gtk.Button(focusable=False, tooltip_text=text)
            button.add_css_class("power")
            box = Gtk.Box()
            box.append(Gtk.Image(icon_name=icon, pixel_size=16))
            caption = label(f"{text}?", "confirm", visible=False)
            box.append(caption)
            button.set_child(box)
            button.connect("clicked", self.on_power, spec)
            footer.append(button)
            self.power.append((button, caption))
        return footer

    def build_sidebar(self):
        while child := self.sidebar.get_first_child():
            self.sidebar.remove(child)
        used = {a.category for a in self.apps}
        self.views = [("Favorites", "emblem-favorite"), ("All apps", "applications-all")]
        self.views += [(n, i) for n, i, _ in CATEGORIES if n in used]
        if OTHER[0] in used:
            self.views.append(OTHER)
        if self.view not in [v[0] for v in self.views]:
            self.view = "Favorites"
        theme = Gtk.IconTheme.get_for_display(self.get_display())
        fallback = {"Favorites": "starred-symbolic", "All apps": "view-app-grid-symbolic"}
        self.tabs = {}
        for name, icon in self.views:
            button = Gtk.Button(focusable=False)
            button.add_css_class("tab")
            box = Gtk.Box()
            if not theme.has_icon(icon):
                icon = fallback.get(name, "application-x-executable")
            box.append(Gtk.Image(icon_name=icon, pixel_size=22))
            box.append(label(name, "tab-name", xalign=0))
            button.set_child(box)
            button.connect("clicked", lambda _b, n=name: self.show_view(n))
            self.sidebar.append(button)
            self.tabs[name] = button

    # ── contents ────────────────────────────────────────────────────────────

    def on_apps_changed(self, _monitor):
        self.stale = True
        if self.get_visible():
            self.reload()
            self.refresh()

    def reload(self):
        self.apps = sorted((App(i) for i in Gio.AppInfo.get_all()
                            if i.should_show() and i.get_id()), key=lambda a: a.low)
        self.by_id = {a.id: a for a in self.apps}
        self.build_sidebar()
        self.stale = False

    def show_view(self, name):
        self.view = name
        if self.entry.get_text():
            self.entry.set_text("")  # triggers refresh
        else:
            self.refresh()

    def uses(self, app):
        return self.state.counts.get(app.id, 0)

    def refresh(self):
        self.disarm()
        while child := self.content.get_first_child():
            self.content.remove(child)
        self.items, self.lines, self.selected = [], [], -1

        query = " ".join(self.entry.get_text().lower().split())
        for name, tab in self.tabs.items():
            (tab.add_css_class if name == self.view and not query
             else tab.remove_css_class)("active")

        if query:
            hits = [(a.score(query), self.uses(a), a) for a in self.apps]
            hits = [h for h in hits if h[0]]
            hits.sort(key=lambda h: (-h[0], -h[1], h[2].low))
            self.add_rows([h[2] for h in hits])
            if not hits:
                self.add_note(f"No apps match “{query}”")
        elif self.view == "Favorites":
            pins = [self.by_id[i] for i in self.state.pins if i in self.by_id]
            if pins:
                self.add_title("Pinned")
                self.add_tiles(pins)
            often = sorted((a for a in self.apps if self.uses(a) and a not in pins),
                           key=lambda a: -self.uses(a))[:COLUMNS * 2]
            if often:
                self.add_title("Most used")
                self.add_tiles(often)
            if not pins and not often:
                self.add_note("Right-click any app to pin it here")
        elif self.view == "All apps":
            groups = {}
            for a in self.apps:
                groups.setdefault(a.low[0].upper() if a.low[0].isalpha() else "#", []).append(a)
            for letter, group in sorted(groups.items()):
                self.add_title(letter)
                self.add_rows(group)
        else:
            self.add_title(self.view)
            self.add_rows([a for a in self.apps if a.category == self.view])

        self.scroll.get_vadjustment().set_value(0)
        self.select(0)

    def add_title(self, text):
        self.content.append(label(text, "title", xalign=0))

    def add_note(self, text):
        self.content.append(label(text, "note", vexpand=True))

    def icon(self, app, size):
        icon = app.info.get_icon()
        if app.id in ICONS:
            icon = Gio.FileIcon.new(Gio.File.new_for_path(os.path.expanduser(ICONS[app.id])))
        image = Gtk.Image(pixel_size=size)
        theme = Gtk.IconTheme.get_for_display(self.get_display())
        if isinstance(icon, Gio.FileIcon):
            found = os.path.exists(icon.get_file().get_path() or "")
        else:
            found = icon is not None and theme.has_gicon(icon)
        if found:
            image.set_from_gicon(icon)
        else:
            image.set_from_icon_name("application-default-icon")
        return image

    def register(self, widget, app):
        index = len(self.items)
        self.items.append((widget, app))
        click = Gtk.GestureClick(button=0)
        click.connect("released", self.on_item_click, index)
        widget.add_controller(click)
        widget.set_cursor_from_name("pointer")
        return index

    def add_rows(self, apps):
        for app in apps:
            row = Gtk.Box()
            row.add_css_class("item")
            row.add_css_class("row")
            row.append(self.icon(app, 32))
            text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True,
                           valign=Gtk.Align.CENTER)
            text.append(label(app.name, "name", xalign=0))
            if app.about and app.about != app.name:
                text.append(label(app.about, "about", xalign=0))
            row.append(text)
            if app.id in self.state.pins:
                row.append(Gtk.Image(icon_name="starred-symbolic", pixel_size=12))
            self.content.append(row)
            self.lines.append([self.register(row, app)])

    def add_tiles(self, apps):
        grid = Gtk.Grid(column_homogeneous=True)
        grid.add_css_class("tiles")
        for n in range(COLUMNS):  # keep the column width when a line is not full
            grid.attach(Gtk.Box(hexpand=True), n, 0, 1, 1)
        for n, app in enumerate(apps):
            tile = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            tile.add_css_class("item")
            tile.add_css_class("tile")
            tile.set_tooltip_text(app.name)
            tile.append(self.icon(app, 44))
            tile.append(label(app.name, "name", max_width_chars=16, lines=2, wrap=True,
                              wrap_mode=Pango.WrapMode.WORD_CHAR, justify=Gtk.Justification.CENTER))
            grid.attach(tile, n % COLUMNS, 1 + n // COLUMNS, 1, 1)
            if n % COLUMNS == 0:
                self.lines.append([])
            self.lines[-1].append(self.register(tile, app))
            self.make_draggable(tile, app)
        self.content.append(grid)

    # ── reordering favorites ────────────────────────────────────────────────

    def make_draggable(self, tile, app):
        """Any tile can be dragged; only pinned tiles accept a drop."""
        source = Gtk.DragSource(actions=Gdk.DragAction.MOVE)
        source.connect("prepare", lambda *_: Gdk.ContentProvider.new_for_value(app.id))

        def begin(src, _drag):
            self.dropped = None
            src.set_icon(Gtk.WidgetPaintable.new(tile).get_current_image(),
                         tile.get_width() // 2, tile.get_height() // 2)
            tile.add_css_class("dragged")

        def end(*_):
            tile.remove_css_class("dragged")
            if self.dropped:  # rebuild only now: the drag still needs its tile until here
                moved, self.dropped = self.dropped, None
                GLib.idle_add(self.show_moved, moved)
        source.connect("drag-begin", begin)
        source.connect("drag-end", end)
        tile.add_controller(source)

        if app.id not in self.state.pins:
            return

        def mark(side=None):
            for css in ("drop-before", "drop-after"):
                (tile.add_css_class if css == side else tile.remove_css_class)(css)

        def over(_target, x, _y):
            mark("drop-after" if x > tile.get_width() / 2 else "drop-before")
            return Gdk.DragAction.MOVE

        def drop(_target, app_id, x, _y):
            mark()
            if app_id not in self.by_id:
                return False
            if self.place_pin(app_id, app.id, x > tile.get_width() / 2):
                self.dropped = app_id
            return True
        target = Gtk.DropTarget.new(GObject.TYPE_STRING, Gdk.DragAction.MOVE)
        target.connect("enter", over)
        target.connect("motion", over)
        target.connect("leave", lambda _t: mark())
        target.connect("drop", drop)
        tile.add_controller(target)

    def place_pin(self, app_id, target_id, after):
        """Put an app right before/after a pinned one, pinning it if needed."""
        if app_id == target_id:
            return False
        pins = [p for p in self.state.pins if p != app_id]
        pins.insert(pins.index(target_id) + bool(after), app_id)
        if pins == self.state.pins:
            return False
        self.state.pins = pins
        self.state.save()
        return True

    def move_pin(self, step):
        """Move the selected favorite by some places (keyboard)."""
        if self.selected < 0:
            return
        app_id = self.items[self.selected][1].id
        shown = [p for p in self.state.pins if p in self.by_id]
        if app_id not in shown:
            return
        old = shown.index(app_id)
        new = old + step
        if 0 <= new < len(shown) and self.place_pin(app_id, shown[new], new > old):
            self.show_moved(app_id)

    def show_moved(self, app_id):
        position = self.scroll.get_vadjustment().get_value()
        self.refresh()
        self.scroll.get_vadjustment().set_value(position)
        for n, (_, app) in enumerate(self.items):
            if app.id == app_id:
                self.select(n)
                break
        return False

    # ── selection ───────────────────────────────────────────────────────────

    def select(self, index, scroll=True):
        if 0 <= self.selected < len(self.items):
            self.items[self.selected][0].remove_css_class("selected")
        if not 0 <= index < len(self.items):
            self.selected = -1
            return
        self.selected = index
        widget = self.items[index][0]
        widget.add_css_class("selected")
        if scroll:
            ok, box = widget.compute_bounds(self.content)
            if ok and box.size.height:
                adj = self.scroll.get_vadjustment()
                top = 0 if index in self.lines[0] else box.origin.y - 8
                adj.clamp_page(top, box.origin.y + box.size.height + 8)

    def move(self, dx, dy):
        if not self.items:
            return
        line = next((n for n, l in enumerate(self.lines) if self.selected in l), 0)
        if dx:
            self.select((self.selected + dx) % len(self.items))
            return
        column = self.lines[line].index(self.selected) if self.selected >= 0 else 0
        target = line + dy
        if abs(dy) == 1:
            target %= len(self.lines)
        target = max(0, min(target, len(self.lines) - 1))
        self.select(self.lines[target][min(column, len(self.lines[target]) - 1)])

    def on_motion(self, _ctrl, x, y):
        # Only a real mouse movement selects. Contents changing under a resting
        # pointer must not steal the selection while typing.
        last, self.pointer = self.pointer, (x, y)
        if last is None or last == (x, y):
            return
        widget = self.pick(x, y, Gtk.PickFlags.DEFAULT)
        while widget and not widget.has_css_class("item"):
            widget = widget.get_parent()
        if widget:
            for n, (item, _) in enumerate(self.items):
                if item == widget and n != self.selected:
                    self.select(n, scroll=False)

    # ── input ───────────────────────────────────────────────────────────────

    def on_search(self, entry):
        entry.set_icon_from_icon_name(Gtk.EntryIconPosition.SECONDARY,
                                      "edit-clear-symbolic" if entry.get_text() else None)
        self.refresh()

    def on_entry_icon(self, entry, position):
        if position == Gtk.EntryIconPosition.SECONDARY:
            entry.set_text("")

    def on_key(self, _ctrl, key, _code, mods):
        ctrl = mods & Gdk.ModifierType.CONTROL_MASK
        shift = mods & Gdk.ModifierType.SHIFT_MASK
        tiles = self.view == "Favorites" and not self.entry.get_text()
        steps = {Gdk.KEY_Left: -1, Gdk.KEY_Right: 1, Gdk.KEY_Up: -COLUMNS, Gdk.KEY_Down: COLUMNS}
        if tiles and ctrl and key in steps:
            self.move_pin(steps[key])
        elif key == Gdk.KEY_Escape:
            if self.entry.get_text():
                self.entry.set_text("")
            else:
                self.close_menu()
        elif key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            if self.selected >= 0:
                self.launch(self.items[self.selected][1])
        elif key == Gdk.KEY_Down or (ctrl and key == Gdk.KEY_j):
            self.move(0, 1)
        elif key == Gdk.KEY_Up or (ctrl and key == Gdk.KEY_k):
            self.move(0, -1)
        elif key == Gdk.KEY_Page_Down:
            self.move(0, 7)
        elif key == Gdk.KEY_Page_Up:
            self.move(0, -7)
        elif tiles and key == Gdk.KEY_Right:
            self.move(1, 0)
        elif tiles and key == Gdk.KEY_Left:
            self.move(-1, 0)
        elif key in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab):
            names = [v[0] for v in self.views]
            step = -1 if shift or key == Gdk.KEY_ISO_Left_Tab else 1
            self.show_view(names[(names.index(self.view) + step) % len(names)])
        elif ctrl and key == Gdk.KEY_p:
            if self.selected >= 0:
                self.toggle_pin(self.items[self.selected][1])
        elif key == Gdk.KEY_Menu or (shift and key == Gdk.KEY_F10):
            if self.selected >= 0:
                widget, app = self.items[self.selected]
                ok, box = widget.compute_bounds(self.panel)
                if ok:
                    self.context_menu(app, box.origin.x + box.size.width / 2,
                                      box.origin.y + box.size.height / 2)
        else:
            return False
        return True

    def on_press(self, _gesture, _n, x, y):
        ok, box = self.panel.compute_bounds(self)
        if ok and not box.contains_point(Graphene.Point().init(x, y)):
            self.close_menu()

    def on_item_click(self, gesture, _n, x, y, index):
        widget, app = self.items[index]
        if not widget.contains(x, y):
            return  # dragged off before releasing
        button = gesture.get_current_button()
        if button == 1:
            self.launch(app)
        elif button == 3:
            self.select(index, scroll=False)
            ok, point = widget.compute_point(self.panel, Graphene.Point().init(x, y))
            if ok:
                self.context_menu(app, point.x, point.y)

    def context_menu(self, app, x, y):
        pop = Gtk.Popover(has_arrow=False, halign=Gtk.Align.START)
        pop.add_css_class("context")
        pop.set_parent(self.panel)
        spot = Gdk.Rectangle()
        spot.x, spot.y, spot.width, spot.height = int(x), int(y), 1, 1
        pop.set_pointing_to(spot)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        pop.set_child(box)

        def add(text, action):
            button = Gtk.Button()
            button.set_child(label(text, "context-item", xalign=0))

            def clicked(_b):
                pop.popdown()
                action()
            button.connect("clicked", clicked)
            box.append(button)

        add("Open", lambda: self.launch(app))
        for action in app.info.list_actions():
            add(app.info.get_action_name(action), lambda a=action: self.launch(app, a))
        box.append(Gtk.Separator())
        add("Unpin from favorites" if app.id in self.state.pins else "Pin to favorites",
            lambda: self.toggle_pin(app))
        pop.connect("closed", lambda p: GLib.idle_add(p.unparent))
        pop.popup()

    # ── actions ─────────────────────────────────────────────────────────────

    def launch(self, app, action=None):
        context = self.get_display().get_app_launch_context()
        if INHERITED_RENDERER is None:
            context.unsetenv("GSK_RENDERER")
        try:
            if action:
                app.info.launch_action(action, context)
            elif app.info.get_boolean("Terminal"):
                # GLib doesn't know kitty, so terminal apps are started here
                args = [a for a in shlex.split(app.info.get_commandline())
                        if not (len(a) == 2 and a[0] == "%")]
                env = dict(os.environ)
                if INHERITED_RENDERER is None:
                    env.pop("GSK_RENDERER", None)
                subprocess.Popen(TERMINAL + args, env=env, start_new_session=True)
            else:
                app.info.launch([], context)
        except (GLib.Error, OSError, ValueError) as error:
            message = getattr(error, "message", None) or str(error)
            subprocess.Popen(["notify-send", f"Could not open {app.name}", message])
        else:
            self.state.counts[app.id] = self.uses(app) + 1
            self.state.save()
        self.close_menu()

    def toggle_pin(self, app):
        pins = self.state.pins
        if app.id in pins:
            pins.remove(app.id)
        else:
            pins.append(app.id)
        self.state.save()
        position = self.scroll.get_vadjustment().get_value()
        index = self.selected
        self.refresh()
        self.select(min(index, len(self.items) - 1), scroll=False)
        GLib.idle_add(lambda: self.scroll.get_vadjustment().set_value(position) and False)

    def disarm(self):
        if self.armed:
            self.armed.remove_css_class("armed")
            for button, caption in self.power:
                if button == self.armed:
                    caption.set_visible(False)
            self.armed = None

    def on_power(self, button, spec):
        _, _, command, confirm = spec
        if confirm and self.armed != button:
            self.disarm()
            self.armed = button
            button.add_css_class("armed")
            for other, caption in self.power:
                if other == button:
                    caption.set_visible(True)
            return
        self.close_menu()
        subprocess.Popen(command, start_new_session=True)

    def toggle(self):
        if self.get_visible():
            self.close_menu()
            return
        if self.stale:
            self.reload()
        self.pointer = None
        self.view = "Favorites"
        self.entry.set_text("")
        self.refresh()
        self.present()
        self.entry.grab_focus()

    def close_menu(self):
        self.disarm()
        self.set_visible(False)


class Launcher(Gtk.Application):
    def __init__(self, daemon=False):
        flags = Gio.ApplicationFlags.IS_SERVICE if daemon else Gio.ApplicationFlags.DEFAULT_FLAGS
        super().__init__(application_id="local.launcher", flags=flags)
        self.menu = None

    def do_startup(self):
        Gtk.Application.do_startup(self)
        self.hold()
        load_css()
        self.menu = Menu(self)
        self.menu.reload()

    def do_activate(self):
        self.menu.toggle()


def load_css():
    css = Gtk.CssProvider()
    style = os.path.join(HERE, "style.css")
    css.load_from_path(style)
    # reload when the wallpaper theme changes
    colours = Gio.File.new_for_path(os.path.join(HERE, "../theme/colors.css"))
    css.monitor = colours.monitor_file(Gio.FileMonitorFlags.NONE, None)
    css.monitor.connect("changed", lambda *_: css.load_from_path(style))
    # above ~/.config/gtk-4.0/gtk.css, which would otherwise win
    Gtk.StyleContext.add_provider_for_display(
        Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)


if __name__ == "__main__":
    os.chdir(os.path.expanduser("~"))
    sys.exit(Launcher(daemon="--daemon" in sys.argv).run(sys.argv[:1]))
