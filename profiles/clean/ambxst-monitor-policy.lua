-- Load the monitor policy only from the active Ambxst generation.
local home = os.getenv("HOME")
local config = os.getenv("XDG_CONFIG_HOME") or home .. "/.config"
local data = os.getenv("XDG_DATA_HOME") or home .. "/.local/share"

local function shellQuote(value)
    return "'" .. value:gsub("'", "'\\''") .. "'"
end

return function(hl, rules)
    if os.getenv("AMBXST_MODS_DISABLED") == "1" then
        return
    end
    local state = config .. "/ambxst/mods.json"
    local query = "'select(.disabled != true) | .activeGeneration // empty'"
    local status = io.popen("/usr/bin/jq -r " .. query .. " " .. shellQuote(state) .. " 2>/dev/null", "r")
    if not status then
        return
    end
    local generation = status:read("*l")
    status:close()
    if not generation or not generation:match("^%w[%w-]+$") then
        return
    end
    local file = data .. "/ambxst/mods/generations/" .. generation .. "/assets/hyprland/native-refresh.lua"
    local chunk = loadfile(file)
    if chunk then
        chunk()(hl, rules)
    end
end
