-- Ao: Shades of Death - Strider test room / night plaza (dev scaffold).
-- A scrolling plaza (tools/ao/tiles -> plaza_data.lua + data/images/ao/plaza) with the Strider fixed at screen
-- centre: 4-direction tile-step movement, the world scrolls around him. Hard-edged stepped colour light pools
-- (torches, lanterns, forge) sit under the props (strong) and over them (weak). No game files or server needed.
-- Reached from the character list: ENTER WORLD on a Strider.

local TILE = AO_PLAZA.tile              -- 64: 32px logical tile at 2x
local STEP_MS = 330                     -- one tile; a gait cycle (8 frames) = two tiles
local FRAME_MS = STEP_MS * 2 / AO_STRIDER.frames
local CELL = AO_STRIDER.cell
local FEET_PAD = AO_STRIDER.feet_pad or 0

local room, viewport, world, hero, shadow
local tx, ty = AO_PLAZA.start[1], AO_PLAZA.start[2]
local facing = 'S'
local moving = nil
local walkStart = nil
local tickEvent = nil
local fromScreen = nil
local propWidgets = {}              -- { w, y, frames, off }
local nBelow = 0                    -- base + strong pools
local lastHeroIndex = -1
local lastFlick = -1

local function underIndex() return nBelow + 1 end

local function blockedAt(x, y)
    if x < 0 or y < 0 or x >= AO_PLAZA.w or y >= AO_PLAZA.h then return true end
    return AO_PLAZA.blocked[y + 1]:sub(x + 1, x + 1) == '1'
end

local function mkWidget(img, w, h, x, y)
    local wd = g_ui.createWidget('UIWidget', world)
    wd:setSize({ width = w, height = h })
    wd:setImageSource(img)
    wd:setPhantom(true)
    wd:addAnchor(AnchorTop, 'parent', AnchorTop)
    wd:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    wd:setMarginLeft(math.floor(x)); wd:setMarginTop(math.floor(y))
    return wd
end

local function buildWorld()
    if world then world:destroy() end
    world = g_ui.createWidget('UIWidget', viewport)
    world:setSize({ width = AO_PLAZA.w * TILE, height = AO_PLAZA.h * TILE })
    world:setPhantom(true)
    world:addAnchor(AnchorTop, 'parent', AnchorTop)
    world:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    propWidgets = {}
    mkWidget('/images/ao/plaza/base_x2', AO_PLAZA.w * TILE, AO_PLAZA.h * TILE, 0, 0)
    for _, l in ipairs(AO_PLAZA.lights) do                 -- strong pools: under props and hero
        local pw, ph = AO_PLAZA.pools[l.kind][1], AO_PLAZA.pools[l.kind][2]
        mkWidget('/images/ao/plaza/pool_' .. l.kind .. '_x2', pw, ph, l.x * TILE - pw / 2, l.y * TILE - ph / 2)
    end
    nBelow = 1 + #AO_PLAZA.lights
    shadow = mkWidget('/images/ao/sprites/shadow_x2', 60, 20, 0, 0)
    for i, p in ipairs(AO_PLAZA.props) do
        local wd = mkWidget('/images/ao/plaza/' .. p.n .. '_x2', p.w, p.h, p.x * TILE - p.w / 2, p.y * TILE - p.h)
        if p.frames > 1 then wd:setImageClip(string.format('0 0 %d %d', p.w, p.h)) end
        table.insert(propWidgets, { w = wd, y = p.y, frames = p.frames, pw = p.w, ph = p.h, off = i })
    end
    hero = mkWidget('/images/ao/sprites/strider_walk_x2', CELL, CELL, 0, 0)
    hero:setImageClip(string.format('0 %d %d %d', AO_STRIDER.rows.S * CELL, CELL, CELL))
    mkWidget('/images/ao/plaza/night_x2', AO_PLAZA.w * TILE, AO_PLAZA.h * TILE, 0, 0)   -- night: dark layer with stepped holes at each light
    for _, l in ipairs(AO_PLAZA.lights) do                 -- weak pools: faint wash over everything
        local pw, ph = AO_PLAZA.pools[l.kind][1], AO_PLAZA.pools[l.kind][2]
        local wd = mkWidget('/images/ao/plaza/pool_' .. l.kind .. '_x2', pw, ph, l.x * TILE - pw / 2, l.y * TILE - ph / 2)
        wd:setOpacity(0.25)
    end
    lastHeroIndex = -1
end

local heroX, heroY = 0, 0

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
    local w = g_ui.createWidget('UIWidget', world)
    w:setSize({ width = d.cell[1], height = d.cell[2] })
    w:setImageSource('/images/ao/vfx/' .. key .. '_x2')
    w:setImageClip(string.format('0 0 %d %d', d.cell[1], d.cell[2]))
    w:setPhantom(true)
    w:addAnchor(AnchorTop, 'parent', AnchorTop)
    w:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    if opts and opts.under then world:moveChildToIndex(w, underIndex()) end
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
            local limx, limy = AO_PLAZA.w * TILE, AO_PLAZA.h * TILE
            local gx, gy = math.floor(e.x / TILE), math.floor((e.y + 46) / TILE)
            local hit = dt > 1.2 or (AO_PLAZA.blocked[gy + 1] and AO_PLAZA.blocked[gy + 1]:sub(gx + 1, gx + 1) == '1')
            if hit then
                e.w:destroy()
                spawnFx('fireball_hit', e.x, e.y)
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
        local x0, y0 = px + dv[1] * 36, py - 46 + dv[2] * 20
        local e = spawnFx('fireball_fly_' .. facing, x0, y0, { kind = 'fireball', x0 = x0, y0 = y0, dx = dv[1], dy = dv[2] })
    elseif name == 'slash' then
        spawnFx('slash_' .. facing, px, py, { follow = true })
    elseif name == 'heal' then
        spawnFx('heal', px, py, { follow = true, under = true })
    elseif name == 'shield' then
        spawnFx('shield', px, py, { follow = true })
    elseif name == 'ground' then
        local gx, gy = tx + dv[1] * 2, ty + dv[2] * 2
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

-- dev autopilot (key P): walks a fixed tour of the plaza so a clip can be recorded without a human
local DEMO = { { 'W', 5 }, { 'N', 9 }, { 'W', 8 }, { 'E', 23 }, { 'N', 1 }, { 'S', 10 }, { 'W', 9 } }
local demoI, demoLeft, demoPrev = nil, 0, false
local function demoDir()
    if not demoI then return nil end
    if demoLeft <= 0 then
        demoI = demoI + 1
        if not DEMO[demoI] then demoI = nil return nil end
        demoLeft = DEMO[demoI][2]
    end
    return DEMO[demoI][1]
end

local function readDirection()
    local pk = g_keyboard.isKeyPressed('P')
    if pk and not demoPrev then demoI, demoLeft = 0, 0 end
    demoPrev = pk
    local dd = demoDir()
    if dd then return dd end
    for _, d in ipairs(ORDER) do
        for _, k in ipairs(KEYS[d]) do
            if g_keyboard.isKeyPressed(k) then return d end
        end
    end
    return nil
end

tileFeet = function(x, y)
    return x * TILE + TILE / 2, y * TILE + 58
end

local function place(px, py, frame, now)
    heroX, heroY = px, py
    hero:setMarginLeft(math.floor(px - CELL / 2))
    hero:setMarginTop(math.floor(py - CELL + FEET_PAD))
    shadow:setMarginLeft(math.floor(px - 30))
    shadow:setMarginTop(math.floor(py - 12))
    local row = AO_STRIDER.rows[facing]
    hero:setImageClip(string.format('%d %d %d %d', frame * CELL, row * CELL, CELL, CELL))
    -- camera: hero stays at the centre of the viewport, the world scrolls
    local vw, vh = viewport:getWidth(), viewport:getHeight()
    world:setMarginLeft(math.floor(vw / 2 - px))
    world:setMarginTop(math.floor(vh / 2 - (py - 40)))
    -- y-sort hero among props (props are children after base + strong pools + shadow)
    local before = 0
    for _, p in ipairs(propWidgets) do if p.y * TILE <= py then before = before + 1 end end
    local idx = nBelow + 1 + before + 1
    if idx ~= lastHeroIndex then world:moveChildToIndex(hero, idx); lastHeroIndex = idx end
    -- torch / lantern flicker
    local f = math.floor(now / 140)
    if f ~= lastFlick then
        lastFlick = f
        for _, p in ipairs(propWidgets) do
            if p.frames > 1 then
                local k = (f + p.off) % p.frames
                p.w:setImageClip(string.format('%d 0 %d %d', k * p.pw, p.pw, p.ph))
            end
        end
    end
end

local function tryStep(d, now)
    facing = d
    local nx, ny = tx + DELTA[d][1], ty + DELTA[d][2]
    if blockedAt(nx, ny) then if demoI then demoLeft = 0 end return false end
    moving = { fx = tx, fy = ty, tx = nx, ty = ny, start = now }
    if demoI then demoLeft = demoLeft - 1 end
    return true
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
            if d then tryStep(d, nextStart) end            -- chained step: no idle blink
        end
    else
        local d = readDirection()
        if d then
            if tryStep(d, now) then walkStart = now end
        end
    end
    if moving then
        local t = math.max(0, math.min(1, (now - moving.start) / STEP_MS))
        local fx, fy = tileFeet(moving.fx, moving.fy)
        local gx, gy = tileFeet(moving.tx, moving.ty)
        px, py = fx + (gx - fx) * t, fy + (gy - fy) * t
        walkStart = walkStart or now
        local frame = math.floor((now - walkStart) / FRAME_MS) % AO_STRIDER.frames
        place(px, py, frame, now)
    else
        walkStart = nil
        px, py = tileFeet(tx, ty)
        place(px, py, 0, now)                              -- idle = first frame
    end
    pollCasts()
    tickFx(now)
end

function initTestRoom()
    room = g_ui.displayUI('testroom')
    room:hide()
    viewport = room:getChildById('content'):getChildById('viewport')
    buildWorld()
    room:getChildById('content'):getChildById('hint'):setText('Arrow keys or WASD to walk.   F fireball   Space slash   H heal\nV shield   G burning ground   Esc to go back.   P autopilot tour.')
    attachHoverGlowsIn(room)
end

function terminateTestRoom()
    if tickEvent then removeEvent(tickEvent) tickEvent = nil end
    if room then room:destroy() room = nil end
end

function showTestRoom(from)
    fromScreen = from
    tx, ty, facing, moving, walkStart = AO_PLAZA.start[1], AO_PLAZA.start[2], 'S', nil, nil
    for _, e in ipairs(effects) do e.w:destroy() end
    effects = {}
    buildWorld()
    tick()
    switchScreen(from, room)
    local content = room:getChildById('content')
    content:getChildById('heading'):show(); content:getChildById('hint'):show(); content:getChildById('backButton'):show()
    scheduleEvent(function()
        if room and room:isVisible() then content:getChildById('heading'):hide(); content:getChildById('hint'):hide(); content:getChildById('backButton'):hide() end
    end, 6000)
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
