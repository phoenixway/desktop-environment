local entry = assert(loadfile("mods/native-refresh/native-refresh.lua"))()
local events, applied = {}, {}

local function mode(width, height, refresh)
    return { width = width, height = height, refresh_rate = refresh }
end

local function monitor(name, current, modes)
    return {
        name = name, description = name, enabled = true,
        size = current, mode = current, available_modes = modes,
    }
end

local dell = monitor("DP-8", mode(1920, 1080, 60), {
    mode(1920, 1080, 60), mode(1280, 1024, 75.03),
})
local lg = monitor("DP-6", mode(2560, 1080, 60), {
    mode(2560, 1080, 99.943), mode(1920, 1080, 144),
})
local source = { output = "DP-6", mode = "preferred", position = "0x0", scale = 1, transform = 1 }
entry({
    on = function(event, callback) events[event] = callback end,
    monitor = function(rule) applied[#applied + 1] = rule end,
    get_monitors = function() return {dell, lg} end,
}, {
    [""] = { output = "", position = "auto", scale = 1 },
    ["DP-6"] = source,
})

events["config.reloaded"]()
assert(#applied == 1)
assert(applied[1].mode == "2560x1080@99.943")
assert(applied[1].position == source.position and applied[1].transform == 1)
assert(source.mode == "preferred")

local hotplug = monitor("HDMI-A-1", mode(1920, 1080, 60), {mode(1920, 1080, 120)})
events["monitor.added"](hotplug)
assert(applied[2].output == "HDMI-A-1")
assert(applied[2].mode == "1920x1080@120.000")
hotplug.is_mirror = true
events["monitor.added"](hotplug)
assert(#applied == 2)

print("Same-resolution limit, monitor geometry, hotplug and mirror handling passed.")
