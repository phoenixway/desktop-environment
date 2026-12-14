-- Ambxst
-- axctl generates the include after the first launch, including its start hook.
local home = os.getenv("HOME")
local fallback = home .. "/.local/lib/ambxst-bootstrap"
local path = os.getenv("PATH") or "/usr/bin:/bin"
if not path:find(fallback, 1, true) then
    hl.env("PATH", home .. "/.local/bin:/usr/local/bin:" .. path .. ":" .. fallback)
end

hl.on("hyprland.start", function()
    hl.exec_cmd("dbus-update-activation-environment --systemd WAYLAND_DISPLAY HYPRLAND_INSTANCE_SIGNATURE XDG_CURRENT_DESKTOP XDG_SESSION_TYPE")
end)

local generated = home .. "/.local/share/ambxst/hyprland.lua"
local chunk = loadfile(generated)
if chunk then
    local ok, err = pcall(chunk)
    if not ok then print("Ambxst config: " .. tostring(err)) end
else
    hl.on("hyprland.start", function()
        hl.exec_cmd("ambxst")
    end)
    hl.bind("SUPER + SHIFT + C", hl.dsp.exec_cmd("ambxst run config"))
    hl.bind("SUPER + C", hl.dsp.window.close())
end

hl.on("hyprland.shutdown", function()
    os.execute("ambxst quit >/dev/null 2>&1")
end)

local monitorRules = {
    [""] = { output = "", mode = "preferred", position = "auto", scale = 1 },
    ["DP-6"] = { output = "DP-6", mode = "2560x1080@99.94", position = "0x0", scale = 1 },
    ["DP-8"] = { output = "DP-8", mode = "1920x1080@60", position = "2560x0", scale = 1, transform = 1 },
}
hl.monitor(monitorRules[""])
hl.monitor(monitorRules["DP-6"])
hl.monitor(monitorRules["DP-8"])

local configRoot = os.getenv("XDG_CONFIG_HOME") or home .. "/.config"
local monitorPolicy = loadfile(configRoot .. "/hypr/ambxst-monitor-policy.lua")
if monitorPolicy then
    monitorPolicy()(hl, monitorRules)
end

-- Hardware and recovery shortcuts are independent of the shell.
hl.config({ input = { kb_layout = "us,ua", kb_options = "grp:caps_toggle" } })
hl.bind("SUPER + Return", hl.dsp.exec_cmd("kitty"))
hl.bind("SUPER + SHIFT + ESCAPE", hl.dsp.exit())
