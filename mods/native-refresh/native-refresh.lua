-- Runs inside Hyprland Lua 0.57.2+ through the clean profile's monitor hook.
return function(hl, rules)
    local function apply(monitor)
        if not monitor or not monitor.enabled or monitor.is_mirror then
            return
        end

        local current = monitor.size
        local rate = monitor.mode.refresh_rate
        local best = rate
        for _, mode in ipairs(monitor.available_modes or {}) do
            if mode.width == current.width and mode.height == current.height then
                best = math.max(best, mode.refresh_rate)
            end
        end
        if best - rate < 0.01 then
            return
        end

        -- Keep all the fields of the original output rule.
        local source = rules[monitor.name] or rules["desc:" .. monitor.description] or rules[""]
        if not source or source.disabled or (source.mirror and source.mirror ~= "") then
            return
        end
        local updated = {}
        for key, value in pairs(source) do
            updated[key] = value
        end
        updated.output = monitor.name
        updated.mode = string.format("%dx%d@%.3f", current.width, current.height, best)
        hl.monitor(updated)
    end

    local function applyAll()
        for _, monitor in ipairs(hl.get_monitors()) do
            apply(monitor)
        end
    end

    hl.on("hyprland.start", applyAll)
    hl.on("config.reloaded", applyAll)
    hl.on("monitor.added", apply)
end
