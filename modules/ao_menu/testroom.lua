-- Ao: Shades of Death - Strider test room (dev scaffold).
-- The starter plaza (11x11 flagstones, same size as the server's stub map) with the Strider walking in 4
-- directions. No game files or server needed: the sprite sheet from tools/ao/sprites is drawn with image-clip.
-- Reached from the character list: ENTER WORLD on a Strider.

local TILE = 64                 -- 32px tile at 2x
local N = 11
local STEP_MS = math.floor(AO_STRIDER.cycle_ms / 2)    -- one gait cycle = two steps = two tiles
local FRAME_MS = AO_STRIDER.cycle_ms / AO_STRIDER.frames
local CELL = AO_STRIDER.cell

local room, plaza, hero, shadow
local tx, ty = 5, 5             -- logical tile (temple in the middle)
local facing = 'S'
local moving = nil              -- { fx, fy, tx, ty, start }
local walkStart = nil
local tickEvent = nil
local fromScreen = nil

local KEYS = {
    N = { 'Up', 'W' }, S = { 'Down', 'S' }, W = { 'Left', 'A' }, E = { 'Right', 'D' },
}
local ORDER = { 'N', 'S', 'W', 'E' }
local DELTA = { N = { 0, -1 }, S = { 0, 1 }, W = { -1, 0 }, E = { 1, 0 } }

local function readDirection()
    for _, d in ipairs(ORDER) do
        for _, k in ipairs(KEYS[d]) do
            if g_keyboard.isKeyPressed(k) then return d end
        end
    end
    return nil
end

local function place(px, py, frame)
    -- px, py: feet position in plaza pixels (2x)
    hero:setMarginLeft(math.floor(px - CELL / 2))
    hero:setMarginTop(math.floor(py - CELL))
    shadow:setMarginLeft(math.floor(px - 30))
    shadow:setMarginTop(math.floor(py - 12))
    local row = AO_STRIDER.rows[facing]
    hero:setImageClip(string.format('%d %d %d %d', frame * CELL, row * CELL, CELL, CELL))
end

local function tileFeet(x, y)
    return x * TILE + TILE / 2, y * TILE + 60
end

local function tick()
    if not room or not room:isVisible() then return end
    local now = g_clock.millis()
    local px, py
    if moving then
        local t = (now - moving.start) / STEP_MS
        if t >= 1 then
            tx, ty = moving.tx, moving.ty
            local nextStart = moving.start + STEP_MS
            moving = nil
            local d = readDirection()
            if d then                                  -- still holding a key: chain the next step with no idle blink
                facing = d
                local nx, ny = tx + DELTA[d][1], ty + DELTA[d][2]
                if nx >= 0 and nx < N and ny >= 0 and ny < N then
                    moving = { fx = tx, fy = ty, tx = nx, ty = ny, start = nextStart }
                end
            end
        end
    else
        local d = readDirection()
        if d then
            facing = d
            local nx, ny = tx + DELTA[d][1], ty + DELTA[d][2]
            if nx >= 0 and nx < N and ny >= 0 and ny < N then
                moving = { fx = tx, fy = ty, tx = nx, ty = ny, start = now }
                walkStart = now
            end
        end
    end
    if moving then
        local t = math.max(0, math.min(1, (now - moving.start) / STEP_MS))
        local fx, fy = tileFeet(moving.fx, moving.fy)
        local gx, gy = tileFeet(moving.tx, moving.ty)
        px, py = fx + (gx - fx) * t, fy + (gy - fy) * t
        walkStart = walkStart or now
        local frame = math.floor((now - walkStart) / FRAME_MS) % AO_STRIDER.frames
        place(px, py, frame)
    else
        walkStart = nil
        px, py = tileFeet(tx, ty)
        place(px, py, 0)                                -- idle = first frame (the neutral standing pose)
    end
end

function initTestRoom()
    room = g_ui.displayUI('testroom')
    room:hide()
    plaza = room:getChildById('content'):getChildById('plaza')
    hero = plaza:getChildById('hero')
    shadow = plaza:getChildById('shadow')
    room:getChildById('content'):getChildById('hint'):setText('Arrow keys or WASD to walk.\nHe idles when you stop.\nEsc to go back.')
    attachHoverGlowsIn(room)
end

function terminateTestRoom()
    if tickEvent then removeEvent(tickEvent) tickEvent = nil end
    if room then room:destroy() room = nil end
end

function showTestRoom(from)
    fromScreen = from
    tx, ty, facing, moving, walkStart = 5, 5, 'S', nil, nil
    tick()
    switchScreen(from, room)
    if tickEvent then removeEvent(tickEvent) end
    tickEvent = cycleEvent(tick, 16)
end

function hideTestRoom()
    if tickEvent then removeEvent(tickEvent) tickEvent = nil end
    if room then room:hide() end
end

function isTestRoomVisible()
    return room ~= nil and room:isVisible()
end

function onTestRoomBack()
    if tickEvent then removeEvent(tickEvent) tickEvent = nil end
    showCharList(room)
end
