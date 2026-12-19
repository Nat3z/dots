-- ~/.config/hypr/hyprland.lua
-- Standalone Hyprland config. No HyDE: everything the session needs is in
-- this directory (plus waybar/rofi/kitty/dunst configs in ~/.config).
--
--   animations/optimized.lua  animation curves
--   scripts/                  small helpers called from binds and waybar
--   wallpapers/current        symlink to the active wallpaper
--   hyprlock.conf, hypridle.conf, hyprsunset.conf

local HOME = os.getenv("HOME")
local HYPR = HOME .. "/.config/hypr"
local SCRIPTS = HYPR .. "/scripts"

local terminal = "kitty"
local browser = "helium-browser"
local files = "dolphin"

local cursor_theme = "Bibata-Modern-Ice"
local cursor_size = 24

-- ─── Monitor ─────────────────────────────────────────────────────────────────

hl.monitor({
	output = "eDP-1",
	mode = "1920x1080@144",
	position = "0x0",
	scale = 1.25,
})

-- ─── Environment ─────────────────────────────────────────────────────────────

hl.env("XDG_CURRENT_DESKTOP", "Hyprland")
hl.env("XDG_SESSION_TYPE", "wayland")
hl.env("XDG_SESSION_DESKTOP", "Hyprland")
hl.env("QT_AUTO_SCREEN_SCALE_FACTOR", "1")
hl.env("QT_QPA_PLATFORM", "wayland;xcb")
hl.env("QT_WAYLAND_DISABLE_WINDOWDECORATION", "1")
hl.env("QT_QPA_PLATFORMTHEME", "qt6ct")
hl.env("MOZ_ENABLE_WAYLAND", "1")
hl.env("GDK_SCALE", "1")
hl.env("ELECTRON_OZONE_PLATFORM_HINT", "auto")
hl.env("XCURSOR_THEME", cursor_theme)
hl.env("XCURSOR_SIZE", tostring(cursor_size))
hl.env("HYPRCURSOR_THEME", cursor_theme)
hl.env("HYPRCURSOR_SIZE", tostring(cursor_size))

-- ─── Look & feel (Catppuccin Mocha)────────────────────────────────────────────

require("animations.optimized")

hl.config({
	general = {
		gaps_in = 3,
		gaps_out = 6,
		border_size = 1,
		layout = "dwindle",
		resize_on_border = false,
		col = {
			active_border = { colors = { "rgba(89b4faf2)", "rgba(cba6f7f2)" }, angle = 45 },
			inactive_border = { colors = { "rgba(313244f2)", "rgba(313244f2)" }, angle = 45 },
		},
		snap = {
			enabled = true,
			border_overlap = true,
			monitor_gap = 1,
			respect_gaps = true,
			window_gap = 1,
		},
	},
	decoration = {
		rounding = 10,
		active_opacity = 0.98,
		inactive_opacity = 0.95,
		fullscreen_opacity = 1.0,
		dim_special = 0.3,
		shadow = { enabled = true },
		blur = {
			enabled = true,
			size = 8,
			passes = 1,
			new_optimizations = true,
			ignore_opacity = true,
			xray = false,
			special = true,
		},
	},
	group = {
		col = {
			border_active = { colors = { "rgba(89b4faf2)", "rgba(cba6f7f2)" }, angle = 45 },
			border_inactive = { colors = { "rgba(313244f2)", "rgba(313244f2)" }, angle = 45 },
			border_locked_active = { colors = { "rgba(f9e2aff2)", "rgba(fab387f2)" }, angle = 45 },
			border_locked_inactive = { colors = { "rgba(45475af2)", "rgba(45475af2)" }, angle = 45 },
		},
		groupbar = {
			enabled = true,
			gradients = 1,
			render_titles = 1,
			blur = true,
			font_family = "Cantarell",
			font_size = 10,
			font_weight_inactive = "normal",
			font_weight_active = "semibold",
			text_color = "rgba(cdd6f4ee)",
			text_color_inactive = "rgba(cdd6f4ee)",
			col = {
				active = { colors = { "rgba(45475af2)" }, angle = 45 },
				inactive = { colors = { "rgba(1e1e2ef2)" }, angle = 45 },
				locked_active = { colors = { "rgba(585b70f2)" }, angle = 45 },
				locked_inactive = { colors = { "rgba(313244f2)" }, angle = 45 },
			},
		},
	},
	input = {
		kb_layout = "us",
		accel_profile = "flat",
		numlock_by_default = true,
		follow_mouse = 1,
		touchpad = { natural_scroll = false },
	},
	-- force_split 2: new windows always open right/bottom, not on the mouse's side
	dwindle = { preserve_split = true, force_split = 2 },
	master = { new_status = "master" },
	misc = {
		vrr = 0,
		disable_hyprland_logo = true,
		disable_splash_rendering = true,
		force_default_wallpaper = 0,
		anr_missed_pings = 5,
		allow_session_lock_restore = true,
		font_family = "Cantarell",
		background_color = "rgba(1e1e2ef2)",
	},
	xwayland = { force_zero_scaling = true },
})

-- ─── Autostart ───────────────────────────────────────────────────────────────

local session_env = "WAYLAND_DISPLAY XDG_CURRENT_DESKTOP XDG_SESSION_TYPE XDG_SESSION_DESKTOP QT_QPA_PLATFORMTHEME"

hl.on("hyprland.start", function()
	-- keep first: locks after auto-login, or fades the desktop in after a password login
	hl.exec_cmd(SCRIPTS .. "/session-start.sh")
	hl.exec_cmd("dbus-update-activation-environment --systemd " .. session_env)
	hl.exec_cmd("systemctl --user import-environment " .. session_env)
	hl.exec_cmd("hyprctl setcursor " .. cursor_theme .. " " .. cursor_size)

	hl.exec_cmd(SCRIPTS .. "/wallpaper.sh")
	hl.exec_cmd("waybar")
	hl.exec_cmd(HOME .. "/.config/launcher/launcher.py --daemon")
	hl.exec_cmd("dunst")
	hl.exec_cmd("hypridle")
	hl.exec_cmd("hyprsunset")
	hl.exec_cmd("/usr/lib/hyprpolkitagent/hyprpolkitagent")

	hl.exec_cmd("wl-paste --type text --watch cliphist store")
	hl.exec_cmd("wl-paste --type image --watch cliphist store")
	hl.exec_cmd("wl-clip-persist --clipboard regular")

	-- after-unlock.sh: these use the keyring, so they wait for the hyprlock password
	hl.exec_cmd(SCRIPTS .. "/after-unlock.sh nm-applet --indicator")
	hl.exec_cmd("blueman-applet")
	hl.exec_cmd("udiskie --no-automount --smart-tray")
	hl.exec_cmd(SCRIPTS .. "/battery-notify.sh")

	hl.exec_cmd(SCRIPTS .. "/after-unlock.sh steam")
	hl.exec_cmd(SCRIPTS .. "/after-unlock.sh discord")
end)

-- ─── Layer rules ─────────────────────────────────────────────────────────────

hl.layer_rule({
	name = "blur_layers",
	match = { namespace = "^(rofi|notifications|waybar|logout_dialog)$" },
	blur = true,
})
hl.layer_rule({
	name = "ignore_alpha_layers",
	match = { namespace = "^(rofi|notifications|waybar|logout_dialog|selection)$" },
	ignore_alpha = true,
})
hl.layer_rule({
	name = "launcher_fade",
	match = { namespace = "launcher" },
	animation = "fade",
})
hl.layer_rule({
	name = "selection_no_anim",
	match = { namespace = "selection" },
	no_anim = true,
})

hl.layer_rule({
	name = "curtain_no_anim",
	match = { namespace = "curtain" },
	no_anim = true,
})

-- ─── Window rules ────────────────────────────────────────────────────────────

hl.window_rule({
	name = "float_by_class",
	match = {
		class = "^(Bitwarden|org\\.keepassxc\\.KeePassXC|hyprland-share-picker|blueman-manager"
			.. "|local\\.wallpapers|pavucontrol-qt|com\\.gabm\\.satty|vlc|kvantummanager|qt[56]ct|nwg-(look|displays)"
			.. "|org\\.kde\\.ark|org\\.pulseaudio\\.pavucontrol|nm-(applet|connection-editor)"
			.. "|hyprpolkitagent|.*dialog.*|[Xx]dg-desktop-portal-gtk"
			.. "|org\\.freedesktop\\.impl\\.portal\\.desktop\\.(hyprland|gtk))$",
	},
	float = true,
})
hl.window_rule({
	name = "float_by_title",
	match = {
		title = "^(Progress Dialog — Dolphin|Copying — Dolphin|Choose Files|Save As|Confirm to replace files"
			.. "|File Operation Progress|Open|Authentication Required|Add Folder to Workspace|File Upload.*"
			.. "|Library.*|.*dialog.*|Open File|Volume Control|Save As.*)$",
	},
	float = true,
})
hl.window_rule({
	name = "picture_in_picture",
	match = { title = "^([Pp]icture[-\\s]?[Ii]n[-\\s]?[Pp]icture(.*))$" },
	float = true,
	pin = true,
	move = "(monitor_w*0.73) (monitor_h*0.72)",
	size = "(monitor_w*0.25) (monitor_h*0.25)",
})
hl.window_rule({
	name = "modals",
	match = {
		class = "^(pinentry-.*)$",
		title = "^(Choose Files|Open File|Save As.*|File Operation Progress|Authentication Required|File Upload.*)$",
		initial_title = "^(Open File|Save As.*)$",
		modal = true,
	},
	float = true,
	center = true,
	pin = true,
})
hl.window_rule({
	name = "xwayland_video_bridge",
	match = { class = "xwaylandvideobridge" },
	no_initial_focus = true,
	no_focus = true,
	no_anim = true,
	no_blur = true,
	no_follow_mouse = true,
	max_size = { 1, 1 },
	opacity = 0.0,
	float = true,
	workspace = "special:xwayland_video_bridge silent",
})

-- Epic's notification popup is a tall, mostly transparent window with the card
-- at the bottom, so keep its own size and line it up with the bottom right.
hl.window_rule({
	name = "epic_notifications",
	match = { class = "^(EpicGamesLauncher)$", title = "^(Notifications)$" },
	float = true,
	pin = true,
	move = "(monitor_w-window_w) (monitor_h-window_h)",
	no_blur = true,
	no_shadow = true,
	border_size = 0,
	rounding = 0,
	no_initial_focus = true,
})

-- Apps can't maximize themselves (kitty remembers being maximized and would
-- open on top of everything else). SUPER + CTRL + F still works.
hl.window_rule({ name = "suppress_maximize", match = { class = ".*" }, suppress_event = "maximize" })
hl.window_rule({ name = "discord_workspace", match = { class = "^(discord|vesktop)$" }, workspace = "9 silent" })
hl.window_rule({ name = "steam_workspace", match = { class = "^([Ss]team|steamwebhelper)$" }, workspace = "5 silent" })
hl.window_rule({ name = "kitty_opacity", match = { class = "^(kitty)$" }, opacity = "0.98 0.95 1.0" })
hl.window_rule({ name = "code_opacity", match = { class = "^(Code)$" }, opacity = "0.98 0.95 1.0" })

-- ─── Keybinds ────────────────────────────────────────────────────────────────
-- SUPER + / shows this list in rofi (built from the descriptions below).

local MOD = "SUPER"

local function bind(keys, action, description, flags)
	flags = flags or {}
	flags.description = description
	hl.bind(keys, action, flags)
end
local function exec(cmd)
	return hl.dsp.exec_cmd(cmd)
end

local cycle_fullscreen = function()
	local win = hl.get_active_window()
	if not win then
		return
	end
	local nxt = ((tonumber(win.fullscreen) or 0) + 1) % 3
	hl.dispatch(hl.dsp.window.fullscreen_state({ internal = nxt, client = nxt, window = win }))
end

local move_window = function(dir)
	return function()
		local win = hl.get_active_window()
		if not win then
			return
		end
		local d = ({ l = { -1, 0 }, r = { 1, 0 }, u = { 0, -1 }, d = { 0, 1 } })[dir]
		local full = ({ l = "left", r = "right", u = "up", d = "down" })[dir]
		if win.floating then
			hl.dispatch(hl.dsp.window.move({ x = d[1] * 30, y = d[2] * 30, relative = true }))
		else
			hl.dispatch(hl.dsp.window.move({ direction = full }))
		end
	end
end

-- Apps
bind(MOD .. " + Q", exec(terminal), "[Apps] terminal")
bind(MOD .. " + E", exec(files), "[Apps] file manager")
bind(MOD .. " + R", exec(browser), "[Apps] browser")
bind(MOD .. " + D", exec("hypr-caffeinate-toggle"), "[Utilities] toggle caffeine")

-- Menus (the app launcher is ~/.config/launcher, the rest are rofi)
bind(MOD .. " + SPACE", exec(SCRIPTS .. "/rofi.sh apps"), "[Menus] app launcher")
bind(MOD .. " + A", exec(SCRIPTS .. "/rofi.sh apps"), "[Menus] app launcher")
bind(MOD .. " + TAB", exec(SCRIPTS .. "/rofi.sh windows"), "[Menus] window switcher")
bind(MOD .. " + SHIFT + E", exec(SCRIPTS .. "/rofi.sh files"), "[Menus] file finder")
bind(MOD .. " + CTRL + V", exec(SCRIPTS .. "/rofi.sh clipboard"), "[Menus] clipboard history")
bind(MOD .. " + CTRL + SHIFT + V", exec(SCRIPTS .. "/rofi.sh clipboard-delete"), "[Menus] delete clipboard entries")
bind(MOD .. " + comma", exec(SCRIPTS .. "/rofi.sh emoji"), "[Menus] emoji picker")
bind(MOD .. " + slash", exec(SCRIPTS .. "/rofi.sh keybinds"), "[Menus] keybinds cheatsheet")
bind(MOD .. " + period", exec("wofi -H 400 -W 600 --show drun --insensitive -I"), "[Menus] wofi app menu")
bind("CTRL + ALT + DELETE", exec(SCRIPTS .. "/rofi.sh power"), "[Session] power menu")

-- Session
bind(MOD .. " + M", hl.dsp.exit(), "[Session] exit Hyprland")
bind(MOD .. " + Delete", hl.dsp.exit(), "[Session] exit Hyprland")
bind(MOD .. " + CTRL + B", exec("pkill -SIGUSR1 waybar"), "[Session] show/hide bar")

-- Windows
bind(MOD .. " + C", hl.dsp.window.close(), "[Window] close")
bind("ALT + F4", hl.dsp.window.close(), "[Window] close")
bind(MOD .. " + ALT + F4", hl.dsp.window.kill(), "[Window] kill")
bind(MOD .. " + T", hl.dsp.window.float({ action = "toggle" }), "[Window] toggle floating")
bind(MOD .. " + W", hl.dsp.window.float({ action = "toggle" }), "[Window] toggle floating")
bind(MOD .. " + CTRL + F", hl.dsp.window.fullscreen({ action = "toggle" }), "[Window] toggle fullscreen")
bind("SHIFT + F11", cycle_fullscreen, "[Window] cycle fullscreen mode")
bind(MOD .. " + CTRL + SHIFT + F", hl.dsp.window.pin(), "[Window] toggle pin")
bind(MOD .. " + P", hl.dsp.window.pseudo(), "[Window] toggle pseudotile")
bind("ALT + P", hl.dsp.window.pseudo(), "[Window] toggle pseudotile")
bind(MOD .. " + G", hl.dsp.group.toggle(), "[Window] toggle group")
bind(MOD .. " + CTRL + H", hl.dsp.group.prev(), "[Window] previous in group")
bind(MOD .. " + CTRL + L", hl.dsp.group.next(), "[Window] next in group")
bind("ALT + TAB", hl.dsp.window.cycle_next(), "[Window] cycle focus")

-- Focus (vim keys)
bind(MOD .. " + H", hl.dsp.focus({ direction = "left" }), "[Focus] left")
bind(MOD .. " + J", hl.dsp.focus({ direction = "down" }), "[Focus] down")
bind(MOD .. " + K", hl.dsp.focus({ direction = "up" }), "[Focus] up")
bind(MOD .. " + L", hl.dsp.focus({ direction = "right" }), "[Focus] right")

-- Move (tiled: swap direction; floating: nudge 30px)
bind(MOD .. " + SHIFT + H", hl.dsp.window.move({ direction = "left" }), "[Move] left")
bind(MOD .. " + SHIFT + J", hl.dsp.window.move({ direction = "down" }), "[Move] down")
bind(MOD .. " + SHIFT + K", hl.dsp.window.move({ direction = "up" }), "[Move] up")
bind(MOD .. " + SHIFT + L", hl.dsp.window.move({ direction = "right" }), "[Move] right")
bind(MOD .. " + SHIFT + CTRL + LEFT", move_window("l"), "[Move] left", { repeating = true })
bind(MOD .. " + SHIFT + CTRL + RIGHT", move_window("r"), "[Move] right", { repeating = true })
bind(MOD .. " + SHIFT + CTRL + UP", move_window("u"), "[Move] up", { repeating = true })
bind(MOD .. " + SHIFT + CTRL + DOWN", move_window("d"), "[Move] down", { repeating = true })

-- Resize
for _, m in ipairs({ MOD, MOD .. " + SHIFT" }) do
	bind(
		m .. " + RIGHT",
		hl.dsp.window.resize({ x = 30, y = 0, relative = true }),
		"[Resize] wider",
		{ repeating = true }
	)
	bind(
		m .. " + LEFT",
		hl.dsp.window.resize({ x = -30, y = 0, relative = true }),
		"[Resize] narrower",
		{ repeating = true }
	)
	bind(
		m .. " + UP",
		hl.dsp.window.resize({ x = 0, y = -30, relative = true }),
		"[Resize] shorter",
		{ repeating = true }
	)
	bind(
		m .. " + DOWN",
		hl.dsp.window.resize({ x = 0, y = 30, relative = true }),
		"[Resize] taller",
		{ repeating = true }
	)
end

-- Mouse
bind(MOD .. " + mouse:272", hl.dsp.window.drag(), "[Mouse] drag window", { mouse = true })
bind(MOD .. " + mouse:273", hl.dsp.window.resize(), "[Mouse] resize window", { mouse = true })
bind(MOD .. " + Z", hl.dsp.window.drag(), "[Mouse] hold to drag window", { mouse = true })
bind(MOD .. " + X", hl.dsp.window.resize(), "[Mouse] hold to resize window", { mouse = true })
bind(MOD .. " + mouse_down", hl.dsp.focus({ workspace = "e+1" }), "[Workspace] next")
bind(MOD .. " + mouse_up", hl.dsp.focus({ workspace = "e-1" }), "[Workspace] previous")

-- Workspaces (V and F are extra keys for 8 and 9)
local bind_workspace = function(key, i)
	bind(MOD .. " + " .. key, hl.dsp.focus({ workspace = i }), "[Workspace] go to " .. i)
	bind(MOD .. " + SHIFT + " .. key, hl.dsp.window.move({ workspace = i }), "[Workspace] move window to " .. i)
	bind(
		MOD .. " + ALT + " .. key,
		hl.dsp.window.move({ workspace = i, follow = false }),
		"[Workspace] send window to " .. i
	)
end
for i = 1, 10 do
	bind_workspace((i == 10) and "0" or tostring(i), i)
end
bind_workspace("V", 8)
bind_workspace("F", 9)
bind(MOD .. " + CTRL + RIGHT", hl.dsp.focus({ workspace = "r+1" }), "[Workspace] next")
bind(MOD .. " + CTRL + LEFT", hl.dsp.focus({ workspace = "r-1" }), "[Workspace] previous")
bind(MOD .. " + CTRL + DOWN", hl.dsp.focus({ workspace = "empty" }), "[Workspace] first empty")
bind(MOD .. " + CTRL + ALT + RIGHT", hl.dsp.window.move({ workspace = "r+1" }), "[Workspace] move window to next")
bind(MOD .. " + CTRL + ALT + LEFT", hl.dsp.window.move({ workspace = "r-1" }), "[Workspace] move window to previous")
bind(MOD .. " + S", hl.dsp.workspace.toggle_special(), "[Workspace] toggle scratchpad")
bind(MOD .. " + SHIFT + S", hl.dsp.window.move({ workspace = "special" }), "[Workspace] move window to scratchpad")
bind(
	MOD .. " + ALT + S",
	hl.dsp.window.move({ workspace = "special", follow = false }),
	"[Workspace] send window to scratchpad"
)

-- Audio / media / brightness
local vol_up = exec("wpctl set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ 5%+")
local vol_down = exec("wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-")
local vol_mute = exec("wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle")
bind("XF86AudioRaiseVolume", vol_up, "[Audio] volume up", { locked = true, repeating = true })
bind("XF86AudioLowerVolume", vol_down, "[Audio] volume down", { locked = true, repeating = true })
bind("XF86AudioMute", vol_mute, "[Audio] mute output", { locked = true })
bind("F12", vol_up, "[Audio] volume up", { locked = true, repeating = true })
bind("F11", vol_down, "[Audio] volume down", { locked = true, repeating = true })
bind("F10", vol_mute, "[Audio] mute output", { locked = true })
bind(
	"XF86AudioMicMute",
	exec("wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle"),
	"[Audio] mute microphone",
	{ locked = true }
)
bind("XF86AudioPlay", exec("playerctl play-pause"), "[Media] play/pause", { locked = true })
bind("XF86AudioPause", exec("playerctl play-pause"), "[Media] play/pause", { locked = true })
bind("XF86AudioNext", exec("playerctl next"), "[Media] next", { locked = true })
bind("XF86AudioPrev", exec("playerctl previous"), "[Media] previous", { locked = true })
bind("XF86MonBrightnessUp", exec("brightnessctl s 10%+"), "[Brightness] up", { locked = true, repeating = true })
bind("XF86MonBrightnessDown", exec("brightnessctl s 10%-"), "[Brightness] down", { locked = true, repeating = true })

-- Screenshots
bind("Print", exec("hyprshot -m output"), "[Screenshot] monitor")
bind(MOD .. " + PRINT", exec("hyprshot -m window"), "[Screenshot] active window")
bind(MOD .. " + SHIFT + PRINT", exec("hyprshot -m region"), "[Screenshot] region")
bind(MOD .. " + CTRL + P", exec("hyprshot -m region -z"), "[Screenshot] freeze screen, then region")
bind(MOD .. " + ALT + P", exec("hyprshot -m output"), "[Screenshot] monitor")
bind(MOD .. " + SHIFT + P", exec("hyprpicker -an"), "[Utilities] color picker")
