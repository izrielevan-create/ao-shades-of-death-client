-- Ao: Shades of Death - Strider test room / night plaza v3 (dev scaffold).
-- Pixel scale = screen scale (64 px tile). The ground, walls and buildings are one baked map; props and the Strider are
-- y-sorted widgets; a baked light pass (ambient + stepped coloured lights, 8 breathing frames cross-faded) sits on top, then
-- fog and a vignette. Strider stays at screen centre, 4-direction tile-step movement, world scrolls.
-- Reached from the character list: ENTER WORLD on a Strider.  Keys: arrows/WASD walk, P autopilot tour, F/Space/H/V/G effects.

local TILE = AO_PLAZA.tile
local STEP_MS = 330
local FRAME_MS = STEP_MS * 2 / AO_STRIDER.frames
local CELL = AO_STRIDER.cell
local FEET_Y = AO_STRIDER.feet_y

local room, viewport, world, hero, heroBack, liftBody, liftBack, shadow, glow, overlay, overlay2, fogA, fogB
local backItem = 'hammer'
local enterAt = 0
local LIGHT_FRAMES = 8
local LIGHT_MS = 190
local LIFT = 0.42
local lastLightIdx = -1
local lastHeroKey = ''
local tx, ty = AO_PLAZA.start[1], AO_PLAZA.start[2]
local facing = 'S'
local moving = nil
local walkStart = nil
local tickEvent = nil
local fromScreen = nil
local propWidgets = {}
local nBelow = 0
local lastHeroIndex = -1
local lastFlick = -1
local lastLight = -1
local embers = {}
local heroX, heroY = 0, 0
local DIRV = { N = { 0, -1 }, S = { 0, 1 }, W = { -1, 0 }, E = { 1, 0 } }
local effects = {}
local prevKey = {}
local tileFeet

local function underIndex() return nBelow + 1 end

local function blockedAt(x, y)
    if x < 0 or y < 0 or x >= AO_PLAZA.w or y >= AO_PLAZA.h then return true end
    return AO_PLAZA.blocked[y + 1]:sub(x + 1, x + 1) == '1'
end

local function mkWidget(parent, img, w, h, x, y)
    local wd = g_ui.createWidget('UIWidget', parent)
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
    embers = {}
    world = g_ui.createWidget('UIWidget', viewport)
    world:setSize({ width = AO_PLAZA.w * TILE, height = AO_PLAZA.h * TILE })
    world:setPhantom(true)
    world:addAnchor(AnchorTop, 'parent', AnchorTop)
    world:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    propWidgets = {}
    local W, H = AO_PLAZA.w * TILE, AO_PLAZA.h * TILE
    mkWidget(world, '/images/ao/plaza3/base', W, H, 0, 0)
    local fg = AO_PLAZA.forge
    local forge = mkWidget(world, '/images/ao/plaza3/forge_strip', fg[3], fg[4], fg[1], fg[2])
    forge:setImageClip(string.format('0 0 %d %d', fg[3], fg[4]))
    table.insert(propWidgets, { w = forge, y = -1, frames = 3, pw = fg[3], ph = fg[4], off = 0, fixed = true })
    nBelow = 2
    glow = mkWidget(world, '/images/ao/plaza3/hero_glow', 200, 170, 0, 0)
    shadow = mkWidget(world, '/images/ao/plaza3/hero_shadow', 64, 18, 0, 0)
    for i, p in ipairs(AO_PLAZA.props) do
        local img = p.strip and ('/images/ao/plaza3/' .. p.n .. '_strip') or ('/images/ao/plaza3/' .. p.n)
        local wd = mkWidget(world, img, p.w, p.h, p.x * TILE - p.w / 2, p.y * TILE - p.h + 4)
        if p.strip then wd:setImageClip(string.format('0 0 %d %d', p.w, p.h)) end
        table.insert(propWidgets, { w = wd, y = p.y, frames = p.strip and 3 or 1, pw = p.w, ph = p.h, off = i })
    end
    heroBack = mkWidget(world, '/images/ao/sprites/strider_back_' .. backItem, CELL, CELL, 0, 0)
    hero = mkWidget(world, '/images/ao/sprites/strider_walk_x2', CELL, CELL, 0, 0)
    hero:setImageClip(string.format('0 %d %d %d', AO_STRIDER.rows.S * CELL, CELL, CELL))
    heroBack:setImageClip(string.format('0 %d %d %d', AO_STRIDER.rows.S * CELL, CELL, CELL))
    overlay = mkWidget(world, '/images/ao/plaza3/night_0', W, H, 0, 0)
    overlay2 = mkWidget(world, '/images/ao/plaza3/night_1', W, H, 0, 0)
    -- self-lit lift: a translucent copy of Strider above the light pass keeps him readable in the dark
    liftBack = mkWidget(world, '/images/ao/sprites/strider_back_' .. backItem, CELL, CELL, 0, 0)
    liftBody = mkWidget(world, '/images/ao/sprites/strider_walk_x2', CELL, CELL, 0, 0)
    liftBack:setOpacity(LIFT); liftBody:setOpacity(LIFT)
    for i = 1, 14 do
        local e = mkWidget(world, '/images/ao/plaza3/ember', 4, 4, 0, 0)
        embers[i] = { w = e, born = -i * 170, life = 1500 + (i * 137) % 1100, x0 = 0, dx = 0 }
    end
    lastHeroIndex = -1; lastLight = -1; lastFlick = -1; lastLightIdx = -1; lastHeroKey = ''; enterAt = g_clock.millis()
end

-- ---------------------------------------------------------------- VFX (Pixel VFX Codex sheets, see tools/ao/vfx)
-- Keys: F fireball, Space slash, H heal, V shield, G burning ground. Sheets are x2 PNGs with a frame grid.
local CAST_KEYS = { F = 'fireball', Space = 'slash', H = 'heal', V = 'shield', G = 'ground' }
local FIREBALL_SPEED = 440         -- world pixels per second, about 7 tiles/s
local VS = 0.86                    -- VFX sheets were drawn for the old, larger Strider; scaled to the new one

local function spawnFx(key, x, y, opts)
    -- x, y: where the sheet's anchor lands in plaza pixels
    local d = AO_VFX[key]
    local w = g_ui.createWidget('UIWidget', world)
    w:setSize({ width = math.floor(d.cell[1] * VS), height = math.floor(d.cell[2] * VS) })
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
    e.w:setMarginLeft(math.floor(e.x - d.anchor[1] * VS))
    e.w:setMarginTop(math.floor(e.y - d.anchor[2] * VS))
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
        local x0, y0 = px + dv[1] * 44, py - 60 + dv[2] * 20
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

local KEYS = {
    N = { 'Up', 'W' }, S = { 'Down', 'S' }, W = { 'Left', 'A' }, E = { 'Right', 'D' },
}
local ORDER = { 'N', 'S', 'W', 'E' }
local DELTA = { N = { 0, -1 }, S = { 0, 1 }, W = { -1, 0 }, E = { 1, 0 } }

-- dev autopilot (key P): walks a fixed tour so a clip can be recorded without a human
local DEMO = { { 'W', 7 }, { 'N', 13 }, { 'S', 1 }, { 'W', 4 }, { 'E', 4 }, { 'E', 18 }, { 'S', 12 }, { 'W', 11 } }
local BACK_KEYS = { ['1'] = 'hammer', ['2'] = 'sword', ['3'] = 'staff', ['0'] = 'none' }
local backPrev = {}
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

local function updateAtmosphere(now)
    -- light pass: neighbouring breathing frames cross-fade (opacity), so intensity eases in and out instead of snapping
    local li = math.floor(now / LIGHT_MS)
    local t = (now % LIGHT_MS) / LIGHT_MS
    if li ~= lastLightIdx then
        lastLightIdx = li
        overlay:setImageSource('/images/ao/plaza3/night_' .. (li % LIGHT_FRAMES))
        overlay2:setImageSource('/images/ao/plaza3/night_' .. ((li + 1) % LIGHT_FRAMES))
    end
    local fade = math.min(1, (now - enterAt) / 2200)          -- lights come up slowly on entering the plaza
    fade = fade * fade * (3 - 2 * fade)
    overlay:setOpacity(fade)
    overlay2:setOpacity(fade * t * t * (3 - 2 * t))
    local ff = math.floor(now / 140)
    if ff ~= lastFlick then
        lastFlick = ff
        for _, p in ipairs(propWidgets) do
            if p.frames > 1 then
                local k = (ff + p.off) % p.frames
                p.w:setImageClip(string.format('%d 0 %d %d', k * p.pw, p.pw, p.ph))
            end
        end
    end
    glow:setOpacity(0.78 + 0.22 * math.sin(now / 260))
    -- forge embers
    local mx, my = AO_PLAZA.mouth[1], AO_PLAZA.mouth[2]
    for i, e in ipairs(embers) do
        local age = now - e.born
        if age > e.life then
            e.born = now; e.life = 1300 + math.random(0, 1200); e.x0 = mx + math.random(-34, 34); e.dx = math.random(-22, 22); age = 0
        end
        if age >= 0 then
            local t = age / e.life
            e.w:setMarginLeft(math.floor(e.x0 + e.dx * t + 6 * math.sin(age / 190 + i)))
            e.w:setMarginTop(math.floor(my - 130 * t))
            e.w:setOpacity(math.max(0, 1 - t * t))
            e.w:setVisible(true)
        else
            e.w:setVisible(false)
        end
    end
    -- drifting fog (screen space), two copies wrap
    local off = (now / 80) % 1280
    fogA:setMarginLeft(math.floor(-off)); fogB:setMarginLeft(math.floor(1280 - off))
end

local function place(px, py, frame, now)
    heroX, heroY = px, py
    hero:setMarginLeft(math.floor(px - CELL / 2)); hero:setMarginTop(math.floor(py - FEET_Y))
    heroBack:setMarginLeft(math.floor(px - CELL / 2)); heroBack:setMarginTop(math.floor(py - FEET_Y))
    shadow:setMarginLeft(math.floor(px - 32)); shadow:setMarginTop(math.floor(py - 11))
    glow:setMarginLeft(math.floor(px - 100)); glow:setMarginTop(math.floor(py - 95))
    local row = AO_STRIDER.rows[facing]
    local clip = string.format('%d %d %d %d', frame * CELL, row * CELL, CELL, CELL)
    hero:setImageClip(clip); heroBack:setImageClip(clip)
    heroBack:setVisible(backItem ~= 'none')
    liftBody:setMarginLeft(math.floor(px - CELL / 2)); liftBody:setMarginTop(math.floor(py - FEET_Y))
    liftBack:setMarginLeft(math.floor(px - CELL / 2)); liftBack:setMarginTop(math.floor(py - FEET_Y))
    liftBody:setImageClip(clip); liftBack:setImageClip(clip)
    liftBack:setVisible(backItem ~= 'none')
    local vw, vh = viewport:getWidth(), viewport:getHeight()
    world:setMarginLeft(math.floor(vw / 2 - px))
    world:setMarginTop(math.floor(vh / 2 - (py - 50)))
    local before = 0
    for _, p in ipairs(propWidgets) do if not p.fixed and p.y * TILE <= py then before = before + 1 end end
    local idx = nBelow + 2 + before + 1          -- base, forge, glow, shadow, props..., [back, body] or [body, back]
    local under = AO_STRIDER.back_under[facing]
    local key = idx .. (under and 'u' or 'o')
    if key ~= lastHeroKey then
        local li = #AO_PLAZA.props + 9
        if under then
            world:moveChildToIndex(heroBack, idx); world:moveChildToIndex(hero, idx + 1)
            world:moveChildToIndex(liftBack, li); world:moveChildToIndex(liftBody, li + 1)
        else
            world:moveChildToIndex(hero, idx); world:moveChildToIndex(heroBack, idx + 1)
            world:moveChildToIndex(liftBody, li); world:moveChildToIndex(liftBack, li + 1)
        end
        lastHeroKey = key
    end
    updateAtmosphere(now)
end

local function tryStep(d, now)
    facing = d
    local nx, ny = tx + DELTA[d][1], ty + DELTA[d][2]
    if blockedAt(nx, ny) then if demoI then demoLeft = 0 end return false end
    moving = { fx = tx, fy = ty, tx = nx, ty = ny, start = now }
    if demoI then demoLeft = demoLeft - 1 end
    return true
end

local function pollBackSlot()
    for k, item in pairs(BACK_KEYS) do
        local down = g_keyboard.isKeyPressed(k)
        if down and not backPrev[k] and item ~= backItem then
            backItem = item
            if item ~= 'none' then
                heroBack:setImageSource('/images/ao/sprites/strider_back_' .. item)
                liftBack:setImageSource('/images/ao/sprites/strider_back_' .. item)
            end
        end
        backPrev[k] = down
    end
end

local function tick()
    if not room or not room:isVisible() then return end
    local now = g_clock.millis()
    pollBackSlot()
    local px, py
    if moving then
        local t = (now - moving.start) / STEP_MS
        if t >= 1 then
            tx, ty = moving.tx, moving.ty
            local nextStart = moving.start + STEP_MS
            moving = nil
            local d = readDirection()
            if d then tryStep(d, nextStart) end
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
        place(px, py, 0, now)
    end
    pollCasts()
    tickFx(now)
end

function initTestRoom()
    room = g_ui.displayUI('testroom')
    room:hide()
    viewport = room:getChildById('content'):getChildById('viewport')
    local content = room:getChildById('content')
    fogA = content:getChildById('fogA'); fogB = content:getChildById('fogB')
    buildWorld()
    content:getChildById('hint'):setText('Arrow keys or WASD to walk.   F fireball   Space slash   H heal\nV shield   G burning ground   1/2/3 back weapon   P autopilot tour   Esc to go back.')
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
