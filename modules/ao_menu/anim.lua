-- Small tween helpers for the Ao menus (fades, slides, hover glows, pulses).
-- Everything is driven by one short cycleEvent per tween and cancels cleanly.

local tweens = {}  -- key -> event

local function easeOutCubic(t)
    local u = 1 - t
    return 1 - u * u * u
end

-- tween(key, durationMs, fromValue, toValue, setter(value), onDone)
function tween(key, duration, from, to, setter, onDone)
    if tweens[key] then
        removeEvent(tweens[key])
        tweens[key] = nil
    end
    local start = g_clock.millis()
    setter(from)
    local ev
    ev = cycleEvent(function()
        local t = math.min(1, (g_clock.millis() - start) / math.max(1, duration))
        setter(from + (to - from) * easeOutCubic(t))
        if t >= 1 then
            removeEvent(ev)
            if tweens[key] == ev then tweens[key] = nil end
            if onDone then onDone() end
        end
    end, 16)
    tweens[key] = ev
    return ev
end

function cancelTween(key)
    if tweens[key] then
        removeEvent(tweens[key])
        tweens[key] = nil
    end
end

function cancelAllTweens()
    for key, ev in pairs(tweens) do
        removeEvent(ev)
        tweens[key] = nil
    end
end

-- Fade + small upward slide from one full-screen widget to another.
function switchScreen(fromWidget, toWidget, onShown)
    local function showTo()
        toWidget:setOpacity(0)
        toWidget:show()
        toWidget:raise()
        toWidget:focus()
        local content = toWidget:getChildById('content')
        tween('screen-in', 280, 0, 1, function(v)
            toWidget:setOpacity(v)
            if content then content:setMarginTop(math.floor((1 - v) * 18)) end
        end, onShown)
    end
    if fromWidget and fromWidget:isVisible() then
        tween('screen-out', 160, 1, 0, function(v) fromWidget:setOpacity(v) end, function()
            fromWidget:hide()
            fromWidget:setOpacity(1)
            showTo()
        end)
    else
        showTo()
    end
end

-- Smooth hover glow: fades a child (id 'hoverGlow') in and out.
local hoverSeq = 0
function attachHoverGlow(widget, maxOpacity)
    local glow = widget:getChildById('hoverGlow')
    if not glow then return end
    hoverSeq = hoverSeq + 1
    local key = 'hover-' .. hoverSeq
    glow:setOpacity(0)
    widget.onHoverChange = function(w, hovered)
        if w.hoverLocked then return end
        local target = hovered and (maxOpacity or 1) or 0
        tween(key, hovered and 140 or 220, glow:getOpacity(), target, function(v) glow:setOpacity(v) end)
    end
end

-- Walk a widget tree and attach hover glows to every widget that has a hoverGlow child.
function attachHoverGlowsIn(root)
    for _, child in ipairs(root:getChildren()) do
        if child:getChildById('hoverGlow') then
            attachHoverGlow(child, child.hoverGlowMax)
        end
        attachHoverGlowsIn(child)
    end
end
