-- Ao: Shades of Death - v5 street. A real engine map (Ao.dat/Ao.cwm + items.otb + street.otbm) drawn by the OTClient
-- MapView, offline: the Strider walks tile by tile, doors open on use/click, roofs hide per building (C++ hook),
-- day/night uses the soft additive light hook. Data comes from tools/ao/tiles5/ao_v5_world.py.
local root, mapw, hint, player, tickEv
local npcs = {}
local loaded, night, nightT, lastTick = false, false, 0.0, 0
local backItem, pds = 0, {}
local keysDown = {}
local lastSize = 0
local tour = nil
local fromScreen = nil
local D = { [North] = {0, -1}, [East] = {1, 0}, [South] = {0, 1}, [West] = {-1, 0} }
local KEYDIR = { { 'Up', North }, { 'W', North }, { 'Right', East }, { 'D', East }, { 'Down', South }, { 'S', South }, { 'Left', West }, { 'A', West } }
local DAY = { 255, 252, 244 }
local NIGHT = { 30, 34, 58 }          -- v5: real dark between the pools

local function P(x, y, z) return { x = AO_WORLD.X0 + x, y = AO_WORLD.Y0 + y, z = z or 7 } end
local function L(pos) return pos.x - AO_WORLD.X0, pos.y - AO_WORLD.Y0 end

local function loadThings()
    if loaded then return true end
    modules.game_things.setFileName('ao/Ao')
    g_game.setClientVersion(860)
    g_game.setProtocolVersion(860)
    g_game.enableFeature(GameCreaturePaperdoll)
    if not g_things.isOtbLoaded() then g_things.loadOtb('/data/things/ao/items.otb') end
    g_map.clean()
    g_map.loadOtbm('/data/things/ao/street.otbm')
    loaded = true
    return true
end

local function doorAt(x, y)
    for _, d in ipairs(AO_WORLD.doors) do
        if d.x == x and d.y == y then return d end
    end
end

local function doorItem(tile, d)
    for _, it in ipairs(tile:getItems()) do
        local id = it:getId()
        if id == d.closed or id == d.open then return it, id == d.open end
    end
end

local function toggleDoor(d)
    if not d.enter then return false end                    -- closed shops stay locked
    local pos = P(d.x, d.y)
    local tile = g_map.getTile(pos)
    if not tile then return false end
    local it, isOpen = doorItem(tile, d)
    if not it then return false end
    if isOpen and #tile:getCreatures() > 0 then return false end
    g_map.removeThing(it)
    g_map.addThing(Item.create(isOpen and d.closed or d.open), pos, -1)
    return true
end

local function isOpenDoor(d)
    local tile = g_map.getTile(P(d.x, d.y))
    local _, o = doorItem(tile, d)
    return o
end

local function front()
    local x, y = L(player:getPosition())
    local v = D[player:getDirection()] or { 0, 1 }
    return x + v[1], y + v[2]
end

local function step(dir)
    player:setDirection(dir)
    local x, y = L(player:getPosition())
    local v = D[dir]
    local nx, ny = x + v[1], y + v[2]
    local d = doorAt(nx, ny)
    if d and d.enter and not isOpenDoor(d) then toggleDoor(d) return end   -- bumping a door opens it
    local tile = g_map.getTile(P(nx, ny))
    if not tile or not tile:isWalkable() then return end
    aoStep(player, P(nx, ny))
    g_map.setCentralPosition(P(nx, ny))
end

local function setBack(n)
    for id, _ in pairs(pds) do player:detachPaperdollById(900 + id) end
    backItem = n
    if n == 0 then return end
    local pd = pds[n]
    if not pd then
        local id = 900 + n                               -- thing 2 hammer, 3 sword, 4 staff (creature things)
        local PM = PaperdollManager or (modules.game_paperdolls and modules.game_paperdolls.PaperdollManager)
        if PM and not PM.get(id) then
            PM.register(id, 'ao back ' .. n, 1 + n, { dirOffset = { [North] = { true }, [East] = { false }, [South] = { false }, [West] = { false } } })
        end
        pd = g_paperdolls.getById(id)
        if not pd then return end
        pd:setOnTopByDir(North, true)
        pd:setOnTopByDir(East, false); pd:setOnTopByDir(South, false); pd:setOnTopByDir(West, false)
        pds[n] = pd
    end
    player:attachPaperdoll(pd)
end

local function applyLight()
    local t = nightT
    local r = DAY[1] + (NIGHT[1] - DAY[1]) * t
    local g = DAY[2] + (NIGHT[2] - DAY[2]) * t
    local b = DAY[3] + (NIGHT[3] - DAY[3]) * t
    aoSetLighting(true, 0.28 * t, 8)
    aoSetAmbient(math.floor(r), math.floor(g), math.floor(b))
end

function aoWorldSetNight(on, instant)
    night = on
    if instant then nightT = on and 1 or 0 end
    applyLight()
end

-- scripted walk for the capture: list of { 'walk', dir } / { 'use' } / { 'wait', ms } / { 'face', dir } / { 'night', bool }
local function runTour(now)
    if not tour then return end
    if tour.waitUntil and now < tour.waitUntil then return end
    if player:isWalking() then return end
    tour.i = tour.i + 1
    local s = tour.steps[tour.i]
    if not s then tour = nil return end
    if s[1] == 'walk' then step(s[2])
    elseif s[1] == 'face' then player:setDirection(s[2])
    elseif s[1] == 'use' then local fx, fy = front(); local d = doorAt(fx, fy); if d then toggleDoor(d) end; tour.waitUntil = now + 250
    elseif s[1] == 'wait' then tour.waitUntil = now + s[2]
    elseif s[1] == 'night' then aoWorldSetNight(s[2]) end
end

function aoWorldTour()
    local s = {}
    local function add(a, n) for _ = 1, n or 1 do s[#s + 1] = a end end
    add({ 'wait', 900 })
    add({ 'walk', East }, 7)                    -- (6,11) -> (13,11) along the street
    add({ 'walk', North }, 2)                   -- to the sidewalk in front of the shop
    add({ 'wait', 400 }); add({ 'use' }); add({ 'wait', 600 })
    add({ 'walk', North }, 3)                   -- through the door: roof fades, shop interior + keeper
    add({ 'face', West }); add({ 'wait', 400 }); add({ 'face', North }); add({ 'wait', 1200 })
    add({ 'walk', South }, 3)                   -- back out: roof returns
    add({ 'face', North }); add({ 'wait', 250 }); add({ 'use' }); add({ 'wait', 500 }); add({ 'walk', South })
    add({ 'walk', East }, 11)                   -- (13,10) -> (24,10)
    add({ 'walk', South }, 5)                   -- across the street to the inn's door step (24,15)
    add({ 'wait', 300 }); add({ 'use' }); add({ 'wait', 600 })
    add({ 'walk', South }, 3)                   -- into the inn: its roof fades, the fronts across stay
    add({ 'wait', 1200 }); add({ 'walk', North }, 3)
    add({ 'face', South }); add({ 'wait', 250 }); add({ 'use' }); add({ 'wait', 500 })
    add({ 'walk', North }, 3); add({ 'night', true }); add({ 'walk', West }, 6); add({ 'wait', 1800 })
    tour = { steps = s, i = 0 }
end

function aoWorldTeleport(x, y, dir)
    g_map.removeThing(player)
    g_map.addThing(player, P(x, y), -1)
    g_map.setCentralPosition(P(x, y))
    if dir then player:setDirection(dir) end
end

local function edge(k)
    local down = g_keyboard.isKeyPressed(k)
    local was = keysDown[k]
    keysDown[k] = down
    return down and not was
end

local PRESETS = { { 24, 11, South }, { 13, 10, North }, { 13, 6, North }, { 25, 19, West }, { 31, 7, North }, { 21, 7, North } }
local function tick()
    local now = g_clock.millis()
    local dt = math.min(100, now - (lastTick > 0 and lastTick or now)); lastTick = now
    local target = night and 1 or 0
    if nightT ~= target then
        local s = dt / 2200
        nightT = target > nightT and math.min(target, nightT + s) or math.max(target, nightT - s)
        applyLight()
    end
    if not root or not root:isVisible() then return end
    local sz = mapw:getWidth() * 10000 + mapw:getHeight()
    if sz ~= lastSize then                          -- window resized: refit 21x13 tiles (exact 64 px at 1344x832)
        lastSize = sz
        mapw:setZoom(13)
        mapw:setVisibleDimension({ width = 21, height = 13 })
        mapw:setKeepAspectRatio(true)
    end
    if edge('Escape') then onAoWorldBack() return end
    if edge('N') then aoWorldSetNight(not night) end
    if edge('P') then aoWorldTour() end
    if edge('E') or edge('Space') then local fx, fy = front(); local d = doorAt(fx, fy); if d then toggleDoor(d) end end
    for i, k in ipairs({ '0', '1', '2', '3' }) do if edge(k) then setBack(i - 1) end end
    for i, k in ipairs({ 'F5', 'F6', 'F7', 'F8', 'F9', 'F10' }) do
        if edge(k) then local p = PRESETS[i]; aoWorldTeleport(p[1], p[2], p[3]) end
    end
    for _, kf in ipairs({ { 'I', North }, { 'L', East }, { 'K', South }, { 'J', West } }) do
        if edge(kf[1]) then player:setDirection(kf[2]) end      -- face without stepping
    end
    if tour then runTour(now) return end
    if not player:isWalking() then
        for _, kd in ipairs(KEYDIR) do
            if g_keyboard.isKeyPressed(kd[1]) then step(kd[2]) break end
        end
    end
end

local function onMapClick(widget, mousePos, button)
    local pos = mapw:getPosition(mousePos)
    if not pos then return false end
    local x, y = L(pos)
    for _, cand in ipairs({ { x, y }, { x, y + 1 }, { x - 1, y + 1 } }) do      -- click may land on the door's top half
        local d = doorAt(cand[1], cand[2])
        if d then
            local px, py = L(player:getPosition())
            if math.abs(px - d.x) + math.abs(py - d.y) <= 1 then toggleDoor(d) end
            return true
        end
    end
    return false
end

local function build()
    root = g_ui.createWidget('UIWidget', rootWidget)
    root:setId('aoWorld'); root:fill('parent'); root:setBackgroundColor('#000000'); root:setFocusable(true)
    mapw = g_ui.createWidget('UIMap', root)
    mapw:fill('parent')
    mapw:setVisibleDimension({ width = 21, height = 13 })
    mapw:setKeepAspectRatio(true)
    mapw:setDrawNames(false)
    mapw:setDrawHealthBars(false)
    mapw:setDrawLights(true)
    mapw:setFloorViewMode(3)                       -- ALWAYS; the Ao roof hook decides per building
    mapw:setAntiAliasingMode(0)
    mapw.onMouseRelease = onMapClick
    hint = g_ui.createWidget('Label', root)
    hint:setText('WASD / arrows walk   E or click: open door   N day/night   1/2/3/0 back weapon   P tour   Esc back')
    hint:setColor('#d8ccb0'); hint:addAnchor(AnchorTop, 'parent', AnchorTop); hint:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
    hint:setMarginTop(8); hint:resizeToText()
    root:hide()
end

local function spawn()
    if player then g_map.removeThing(player) end
    for _, c in ipairs(npcs) do g_map.removeThing(c) end
    npcs = {}
    player = Creature.create()
    player:setId(0x10000001)
    player:setName('Strider')
    player:setOutfit({ type = AO_WORLD.outfits.body })
    player:setSpeed(260); player:setBaseSpeed(260)
    if aoSetCreatureLight then aoSetCreatureLight(player, 2, 207) end   -- faint warm lantern-on-the-belt so he reads in the dark
    player:setDirection(South)
    g_map.addThing(player, P(AO_WORLD.spawn.x, AO_WORLD.spawn.y), -1)
    g_map.setCentralPosition(P(AO_WORLD.spawn.x, AO_WORLD.spawn.y))
    for i, n in ipairs(AO_WORLD.npcs) do
        local c = Creature.create()
        c:setId(0x10000001 + i)
        c:setName(n.name)
        c:setOutfit({ type = n.outfit })
        c:setDirection(South)
        g_map.addThing(c, P(n.x, n.y), -1)
        npcs[#npcs + 1] = c
    end
    pds = {}
    setBack(1)
    mapw:followCreature(player)
end

function showAoWorld(from)
    fromScreen = from
    loadThings()
    if not root then build() end
    aoSetRoofMode(true)
    aoSetOfflineMap(mapw)
    spawn()
    aoWorldSetNight(false, true)
    if from then from:hide() end
    root:show(); root:raise(); root:focus()
    scheduleEvent(function() if hint then hint:hide() end end, 4000)
    local tile = g_map.getTile(P(AO_WORLD.spawn.x, AO_WORLD.spawn.y))
    g_logger.info(string.format('[aoworld] dat=%s spr=%d otb=%s tile=%s things=%d cam=%s', tostring(g_things.isDatLoaded()), (g_sprites.getSpritesCount and g_sprites.getSpritesCount() or -1),
        tostring(g_things.isOtbLoaded()), tostring(tile ~= nil), tile and #tile:getThings() or -1, tostring(mapw:getCameraPosition() and mapw:getCameraPosition().x)) .. ' vis=' .. mapw:getVisibleDimension().width .. 'x' .. mapw:getVisibleDimension().height .. ' rect=' .. mapw:getWidth() .. 'x' .. mapw:getHeight())
    if tickEv then removeEvent(tickEv) end
    tickEv = cycleEvent(tick, 16)
end

function onAoWorldBack()
    if tickEv then removeEvent(tickEv) tickEv = nil end
    aoSetRoofMode(false)
    aoSetOfflineMap(nil)
    root:hide()
    showCharList(root)
end

function terminateAoWorld()
    if tickEv then removeEvent(tickEv) tickEv = nil end
    if root then root:destroy() root = nil end
end
