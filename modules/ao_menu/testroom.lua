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

-- ---------------------------------------------------------------- VFX (Pixel VFX Codex sheets, see tools/ao/vfx)
-- Keys: F fireball, Space slash, H heal, V shield, G burning ground. Sheets are x2 PNGs with a frame grid.
local tileFeet
local effects = {}                 -- active: { w, d, start, x, y, layer, follow, onEnd }
local prevKey = {}
local CAST_KEYS = { F = 'fireball', Space = 'slash', H = 'heal', V = 'shield', G = 'ground' }
local FIREBALL_SPEED = 440         -- plaza pixels (2x) per second, about 7 tiles/s
local DIRV = { N = { 0, -1 }, S = { 0, 1 }, W = { -1, 0 }, E = { 1, 0 } }
local heroX, heroY = 0, 0          -- last feet position

local function spawnFx(key, x, y, opts)
    -- x, y: where the sheet's anchor lands in plaza pixels
    local d = AO_VFX[key]
    local w = g_ui.createWidget('UIWidget', plaza)
    w:setSize({ width = d.cell[1], height = d.cell[2] })
    w:setImageSource('/images/ao/vfx/' .. key .. '_x2')
    w:setImageClip(string.format('0 0 %d %d', d.cell[1], d.cell[2]))
    w:setPhantom(true)
    w:addAnchor(AnchorTop, 'parent', AnchorTop)
    w:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    if opts and opts.under then w:lower() end
    local e = { w = w, d = d, key = key, start = g_clock.millis(), x = x, y = y }
    if opts then for k, v in pairs(opts) do e[k] = v end end
    table.insert(effects, e)
    return e
end

local function drawFx(e, now)
    local d = e.d
    local f = math.floor((now - e.start) * d.fps / 1000)
    if f >= d.frames then
        if d.loop and not e.finished then f = f % d.frames else return false end
    end
    local col, row = f % d.cols, math.floor(f / d.cols)
    e.w:setImageClip(string.format('%d %d %d %d', col * d.cell[1], row * d.cell[2], d.cell[1], d.cell[2]))
    e.w:setMarginLeft(math.floor(e.x - d.anchor[1]))
    e.w:setMarginTop(math.floor(e.y - d.anchor[2]))
    return true
end

local function tickFx(now)
    local keep = {}
    for _, e in ipairs(effects) do
        if e.follow then e.x, e.y = heroX, heroY end
        if e.kind == 'fireball' then
            local dt = (now - e.start) / 1000
            e.x = e.x0 + e.dx * FIREBALL_SPEED * dt
            e.y = e.y0 + e.dy * FIREBALL_SPEED * dt
            local lim = N * TILE
            if dt > 1.2 or e.x < 24 or e.x > lim - 24 or e.y < 80 or e.y > lim - 10 then
                e.w:destroy()
                spawnFx('fireball_hit', math.max(24, math.min(lim - 24, e.x)), math.max(80, math.min(lim - 10, e.y)))
                e = nil
            end
        end
        if e then
            if drawFx(e, now) then table.insert(keep, e) else e.w:destroy() end
        end
    end
    effects = keep
end

local function cast(name)
    local px, py = heroX, heroY
    local dv = DIRV[facing]
    if name == 'fireball' then
        -- leaves the hand: chest height, a little out in front
        local x0, y0 = px + dv[1] * 52, py - 66 + dv[2] * 30
        local e = spawnFx('fireball_fly_' .. facing, x0, y0, { kind = 'fireball', x0 = x0, y0 = y0, dx = dv[1], dy = dv[2] })
    elseif name == 'slash' then
        spawnFx('slash_' .. facing, px, py, { follow = true })
    elseif name == 'heal' then
        spawnFx('heal', px, py, { follow = true, under = true })
    elseif name == 'shield' then
        spawnFx('shield', px, py, { follow = true })
    elseif name == 'ground' then
        local gx = math.max(1, math.min(N - 2, tx + dv[1] * 2)); local gy = math.max(1, math.min(N - 2, ty + dv[2] * 2))
        local fx, fy = tileFeet(gx, gy)
        spawnFx('burning_ground', fx, fy - 6, { under = true })
    end
end

local function pollCasts()
    for k, name in pairs(CAST_KEYS) do
        local down = g_keyboard.isKeyPressed(k)
        if down and not prevKey[k] then cast(name) end
        prevKey[k] = down
    end
end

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
    heroX, heroY = px, py
    -- px, py: feet position in plaza pixels (2x)
    hero:setMarginLeft(math.floor(px - CELL / 2))
    hero:setMarginTop(math.floor(py - CELL))
    shadow:setMarginLeft(math.floor(px - 30))
    shadow:setMarginTop(math.floor(py - 12))
    local row = AO_STRIDER.rows[facing]
    hero:setImageClip(string.format('%d %d %d %d', frame * CELL, row * CELL, CELL, CELL))
end

tileFeet = function(x, y)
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
    pollCasts()
    tickFx(now)
end

function initTestRoom()
    room = g_ui.displayUI('testroom')
    room:hide()
    plaza = room:getChildById('content'):getChildById('plaza')
    hero = plaza:getChildById('hero')
    shadow = plaza:getChildById('shadow')
    room:getChildById('content'):getChildById('hint'):setText('Arrow keys or WASD to walk.\nF fireball   Space slash   H heal\nV shield   G burning ground\nEsc to go back.')
    attachHoverGlowsIn(room)
end

function terminateTestRoom()
    if tickEvent then removeEvent(tickEvent) tickEvent = nil end
    if room then room:destroy() room = nil end
end

function showTestRoom(from)
    fromScreen = from
    tx, ty, facing, moving, walkStart = 5, 5, 'S', nil, nil
    for _, e in ipairs(effects) do e.w:destroy() end
    effects = {}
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
