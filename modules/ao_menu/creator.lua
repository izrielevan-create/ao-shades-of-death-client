-- Ao: Shades of Death - character creator (Q53: race, body type, 4 outfit colour
-- zones, skin tone, hairstyles, beards, large still portrait; plus name + class).

AO_CLASSES = {
    { id = 'wizard', name = 'Wizard',
      line = 'Old knowledge, older spells. The book remembers everything.',
      play = {
        { 'Spellbook', 'Learns more spells than any class. No book, no spells.' },
        { 'Runes', 'Crafts runes that anyone can carry into a fight.' },
        { 'Control', 'Slows, roots and pushes. Decides where the fight happens.' },
        { 'Sage', 'Deep mana, weak in melee. Stays behind the steel.' },
      } },
    { id = 'sorceress', name = 'Sorceress',
      line = 'Bends raw power through the orb. Burns bright, burns fast.',
      play = {
        { 'Orb Focus', 'Casts through a floating orb. The power is in the blood, not a book.' },
        { 'Elemental Pacts', 'Born to one element. Pacts with the gods push it further, at a price.' },
        { 'Glass Cannon', 'Hits harder than anyone. Breaks just as easily.' },
        { 'Burn', 'Damage that lingers. What she touches keeps hurting.' },
      } },
    { id = 'strider', name = 'Strider',
      line = 'Walks into the fight and hits it with a mountain.',
      play = {
        { 'Heavy Weapons', 'Hammers, axes, big swords. Two hands, no apologies.' },
        { 'Earth Pact', 'Green fire in the steel. Tougher, slower, meaner.' },
        { 'Frontline', 'Takes the hits so the casters can work.' },
        { 'Crush', 'Breaks armor and puts enemies on the ground.' },
      } },
    { id = 'warden', name = 'Warden',
      line = 'Holds the haunted western border. What crawls out of the dark goes back in the ground.',
      play = {
        { 'Arrows & Spears', 'Bow at range, throwing spears when it gets close.' },
        { 'Ghoul Hunter', 'Trained against the dead. Hits undead harder.' },
        { 'Border Watch', 'Knows every path through the haunted west, and what waits on it.' },
        { 'Tracks & Traps', 'Reads the ground, sets snares, picks the fight.' },
      } },
}

AO_RACES = {
    { id = 'human', name = 'Human', line = 'Short lives, long grudges. Humans fill the cities and the graveyards.' },
    { id = 'elf', name = 'Elf', line = 'Old blood, long memory. An elf outlives the ones who wronged her, and waits.' },
    { id = 'darkelf', name = 'Dark Elf', line = 'Raised under stone. They see fine in the dark. It is the light they do not trust.' },
}

AO_BODIES = { { id = 'masculine', name = 'Masculine' }, { id = 'feminine', name = 'Feminine' } }
AO_HAIR = { 'Cropped', 'Long', 'Braided', 'Topknot', 'Shaved', 'Wild' }
AO_BEARDS = { 'None', 'Stubble', 'Short', 'Long' }
AO_SKIN = { '#f1d3bf', '#dfb193', '#c38f6c', '#9b6545', '#6a4230', '#5f6670' }
-- Outfit colour indexes (the protocol's 133-colour palette), with names for tooltips.
AO_PALETTE = {
    { 114, 'Soot' }, { 76, 'Iron' }, { 38, 'Ash' }, { 0, 'Bone' }, { 132, 'Blood' }, { 115, 'Rust' },
    { 59, 'Old Gold' }, { 117, 'Moss' }, { 120, 'Forest' }, { 123, 'Deep Teal' }, { 126, 'Night' }, { 129, 'Royal' },
}
AO_ZONES = { { 'head', 'Head' }, { 'main', 'Main' }, { 'trim', 'Trim' }, { 'detail', 'Detail' } }

local creator = nil
local cards = {}
local raceButtons = {}
local state = nil
local pulseEvent, pulseT = nil, 0
local busy = false
local selectorLabels = {}
local zoneSwatches = {}
local skinSwatches = {}

local function c(id) return creator:getChildById('content'):getChildById(id) end

local function freshState()
    return { class = 2, race = 1, body = 1, skin = 2, hair = 1, beard = 1,
             colors = { head = 4, main = 1, trim = 7, detail = 5 } }  -- indexes into AO_PALETTE
end

local function paletteColor(idx)
    local ok, color = pcall(getOutfitColor, AO_PALETTE[idx][1])
    if ok and color then return color end
    return '#808080'
end

-- Client-side name check (the server re-checks and enforces uniqueness).
function validateAoName(raw)
    local name = (raw or ''):gsub('^%s+', ''):gsub('%s+$', '')
    if #name < 3 or #name > 20 then return nil, 'Name: 3 to 20 letters.' end
    if not name:match('^[A-Za-z]+[A-Za-z ]*$') or name:find('  ') then return nil, 'Letters and single spaces only.' end
    return name, nil
end

local function updateNameHint()
    local edit = c('left'):getChildById('nameEdit')
    local hint = c('left'):getChildById('nameHint')
    local text = edit:getText()
    if text == '' then
        hint:setText('3 to 20 letters. Spaces allowed.')
        hint:setColor('#9d917d')
        return
    end
    local _, err = validateAoName(text)
    hint:setText(err or 'Looks good. The server checks it is free.')
    hint:setColor(err and '#e7a08a' or '#a8c98a')
end

local function updateSummary()
    local race = AO_RACES[state.race].name
    local body = AO_BODIES[state.body].name
    c('summary'):setText(race .. '  -  ' .. body .. '  -  ' .. AO_CLASSES[state.class].name)
end

local function applyClass()
    for i, cls in ipairs(AO_CLASSES) do
        local lit = (i == state.class)
        local card = cards[i]
        card:getChildById('portrait'):setImageSource('/images/ao/19-char-' .. cls.id .. (lit and '' or '-dim'))
        card:getChildById('glow'):setVisible(lit)
        card:getChildById('frame'):setVisible(not lit)
        card:getChildById('plate'):setColor(lit and '#ffe2a0' or '#7d756b')
        card.hoverLocked = lit
        if lit then card:getChildById('hoverGlow'):setOpacity(0) end
    end
    local cls = AO_CLASSES[state.class]
    c('className'):setText(cls.name:upper())
    c('classLine'):setText(cls.line)
    local rows = c('playstyle'):getChildById('rows')
    for i, row in ipairs(rows:getChildren()) do
        row:getChildById('label'):setText(cls.play[i][1])
        row:getChildById('text'):setText(cls.play[i][2])
    end
    local big = c('bigCard')
    big:getChildById('portrait'):setImageSource('/images/ao/19-char-' .. cls.id)
    -- quick cross-fade of the big portrait
    tween('big-portrait', 260, 0.25, 1, function(v) big:getChildById('portrait'):setOpacity(v) end)
    updateSummary()
end

local function applyRace()
    for i, btn in ipairs(raceButtons) do btn:setOn(i == state.race) end
    c('left'):getChildById('raceDesc'):setText(AO_RACES[state.race].line)
    updateSummary()
end

local function applyLooks()
    selectorLabels.body:setText(AO_BODIES[state.body].name)
    selectorLabels.hair:setText(AO_HAIR[state.hair])
    selectorLabels.beard:setText(AO_BEARDS[state.beard])
    for i, sw in ipairs(skinSwatches) do
        sw:setBorderWidth(i == state.skin and 2 or 1)
        sw:setBorderColor(i == state.skin and '#ffd27a' or '#3a332c')
    end
    for key, sw in pairs(zoneSwatches) do
        local idx = state.colors[key]
        sw:setBackgroundColor(paletteColor(idx))
        sw:setTooltip(AO_PALETTE[idx][2])
        sw.nameLabel:setText(AO_PALETTE[idx][2])
    end
    updateSummary()
end

function selectCreatorClass(index)
    local n = #AO_CLASSES
    state.class = ((index - 1) % n) + 1
    applyClass()
end

local function wrap(v, n) return ((v - 1) % n) + 1 end

-- one "label  <  value  >" row
local function addSelector(parent, key, title, onPrev, onNext)
    local row = g_ui.createWidget('UIWidget', parent)
    row:setHeight(28)
    row:setPhantom(true)
    local label = g_ui.createWidget('AoSectionLabel', row)
    label:setText(title)
    label:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    label:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
    local prev = g_ui.createWidget('AoArrowButton', row)
    prev:setText('<')
    prev:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    prev:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
    prev:setMarginLeft(84)
    prev.onClick = onPrev
    local nextBtn = g_ui.createWidget('AoArrowButton', row)
    nextBtn:setText('>')
    nextBtn:addAnchor(AnchorRight, 'parent', AnchorRight)
    nextBtn:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
    nextBtn.onClick = onNext
    local value = g_ui.createWidget('AoValueLabel', row)
    value:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    value:addAnchor(AnchorRight, 'parent', AnchorRight)
    value:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
    value:setMarginLeft(118)
    value:setMarginRight(34)
    selectorLabels[key] = value
    return row, value
end

local function buildLooks()
    local looks = c('left'):getChildById('looks')
    addSelector(looks, 'body', 'BODY',
        function() state.body = wrap(state.body - 1, #AO_BODIES) applyLooks() end,
        function() state.body = wrap(state.body + 1, #AO_BODIES) applyLooks() end)

    -- skin swatches
    local skinRow = g_ui.createWidget('UIWidget', looks)
    skinRow:setHeight(28)
    skinRow:setPhantom(true)
    local skinLabel = g_ui.createWidget('AoSectionLabel', skinRow)
    skinLabel:setText('SKIN')
    skinLabel:addAnchor(AnchorLeft, 'parent', AnchorLeft)
    skinLabel:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
    for i, hex in ipairs(AO_SKIN) do
        local sw = g_ui.createWidget('AoSwatch', skinRow)
        sw:setBackgroundColor(hex)
        sw:addAnchor(AnchorLeft, 'parent', AnchorLeft)
        sw:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
        sw:setMarginLeft(84 + (i - 1) * 35)
        sw.onClick = function() state.skin = i applyLooks() end
        skinSwatches[i] = sw
    end

    addSelector(looks, 'hair', 'HAIR',
        function() state.hair = wrap(state.hair - 1, #AO_HAIR) applyLooks() end,
        function() state.hair = wrap(state.hair + 1, #AO_HAIR) applyLooks() end)
    addSelector(looks, 'beard', 'BEARD',
        function() state.beard = wrap(state.beard - 1, #AO_BEARDS) applyLooks() end,
        function() state.beard = wrap(state.beard + 1, #AO_BEARDS) applyLooks() end)

    -- 4 outfit colour zones
    for _, z in ipairs(AO_ZONES) do
        local key = z[1]
        local row, value = addSelector(looks, 'zone_' .. key, z[2]:upper(),
            function() state.colors[key] = wrap(state.colors[key] - 1, #AO_PALETTE) applyLooks() end,
            function() state.colors[key] = wrap(state.colors[key] + 1, #AO_PALETTE) applyLooks() end)
        value:setMarginLeft(152)
        value:setTextAlign(AlignLeft)
        local sw = g_ui.createWidget('AoSwatch', row)
        sw:addAnchor(AnchorLeft, 'parent', AnchorLeft)
        sw:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
        sw:setMarginLeft(118)
        sw.nameLabel = value
        sw.onClick = function() state.colors[key] = wrap(state.colors[key] + 1, #AO_PALETTE) applyLooks() end
        zoneSwatches[key] = sw
    end
end

local function startPulse()
    if pulseEvent then return end
    pulseEvent = cycleEvent(function()
        pulseT = pulseT + 0.07
        local card = cards[state.class]
        local v = 0.72 + 0.28 * math.sin(pulseT)
        if card then card:getChildById('glow'):setOpacity(v) end
        if creator then c('bigCard'):getChildById('glow'):setOpacity(0.78 + 0.22 * math.sin(pulseT)) end
    end, 33)
end

local function stopPulse()
    if pulseEvent then removeEvent(pulseEvent) pulseEvent = nil end
end

local function onLeftKey()
    if creator and creator:isVisible() and not c('left'):getChildById('nameEdit'):isFocused() then
        selectCreatorClass(state.class - 1)
    end
end

local function onRightKey()
    if creator and creator:isVisible() and not c('left'):getChildById('nameEdit'):isFocused() then
        selectCreatorClass(state.class + 1)
    end
end

function initCreator()
    creator = g_ui.displayUI('creator')
    creator:hide()
    state = freshState()

    local cardPanel = c('cards')
    for i, cls in ipairs(AO_CLASSES) do
        local card = g_ui.createWidget('AoClassCardSmall', cardPanel)
        card:setId('card_' .. cls.id)
        card:getChildById('plate'):setText(cls.name)
        card.onClick = function() selectCreatorClass(i) end
        attachHoverGlow(card, 0.8)
        cards[i] = card
    end

    local rp = c('left'):getChildById('raceButtons')
    for i, race in ipairs(AO_RACES) do
        local btn = g_ui.createWidget('AoToggleButton', rp)
        btn:setText(race.name)
        btn.onClick = function() state.race = i applyRace() end
        raceButtons[i] = btn
    end

    local rows = c('playstyle'):getChildById('rows')
    for _ = 1, 4 do g_ui.createWidget('AoPlaystyleRow', rows) end

    buildLooks()
    attachHoverGlowsIn(creator)

    local edit = c('left'):getChildById('nameEdit')
    edit.onTextChange = function() updateNameHint() c('status'):setText('') end

    g_keyboard.bindKeyDown('Left', onLeftKey)
    g_keyboard.bindKeyDown('Right', onRightKey)
end

function terminateCreator()
    stopPulse()
    g_keyboard.unbindKeyDown('Left', onLeftKey)
    g_keyboard.unbindKeyDown('Right', onRightKey)
    if creator then creator:destroy() creator = nil end
    cards, raceButtons, selectorLabels, zoneSwatches, skinSwatches = {}, {}, {}, {}, {}
end

function showCreator(fromWidget)
    state = freshState()
    busy = false
    local edit = c('left'):getChildById('nameEdit')
    edit:setText('')
    c('status'):setText('')
    applyClass()
    applyRace()
    applyLooks()
    updateNameHint()
    switchScreen(fromWidget, creator, function() edit:focus() end)
    startPulse()
end

function hideCreator()
    if creator then creator:hide() end
    stopPulse()
end

function isCreatorVisible()
    return creator ~= nil and creator:isVisible()
end

function onCreatorBack()
    if busy then return end
    stopPulse()
    showCharList(creator)
end

local function shake(widget)
    local base = widget:getMarginRight()
    local t = 0
    local ev
    ev = cycleEvent(function()
        t = t + 1
        widget:setMarginRight(base + math.floor(math.sin(t * 1.6) * 6 * (1 - t / 14)))
        if t >= 14 then removeEvent(ev) widget:setMarginRight(base) end
    end, 16)
end

local function playCreatedAnimation(name, done)
    local flash = creator:getChildById('flash')
    local banner = creator:getChildById('banner')
    flash:setVisible(true)
    tween('create-flash', 110, 0, 0.55, function(v) flash:setOpacity(v) end, function()
        tween('create-flash', 420, 0.55, 0, function(v) flash:setOpacity(v) end, function() flash:setVisible(false) end)
    end)
    banner:setText(name .. ' rises.')
    banner:setVisible(true)
    tween('create-banner', 360, 0, 1, function(v) banner:setOpacity(v) end)
    scheduleEvent(function()
        tween('create-banner', 300, 1, 0, function(v) banner:setOpacity(v) end, function()
            banner:setVisible(false)
            done()
        end)
    end, 1100)
end

function onCreate()
    if busy then return end
    local edit = c('left'):getChildById('nameEdit')
    local name, err = validateAoName(edit:getText())
    local status = c('status')
    if err then
        status:setText(err)
        shake(status)
        return
    end
    busy = true
    status:setColor('#cdbf9f')
    status:setText('Saving...')
    local cls = AO_CLASSES[state.class]
    local payload = {
        name = name, class = cls.id, race = AO_RACES[state.race].id, body = AO_BODIES[state.body].id,
        skin = state.skin - 1, hair = state.hair - 1, beard = state.beard - 1,
        colors = { head = AO_PALETTE[state.colors.head][1], main = AO_PALETTE[state.colors.main][1],
                   trim = AO_PALETTE[state.colors.trim][1], detail = AO_PALETTE[state.colors.detail][1] },
    }
    HTTP.post(AO_ACCOUNT_SERVICE .. '/api/characters', payload, function(data, perr)
        if not creator then return end
        local ok, result = false, nil
        if not perr and data then
            local decoded, res = pcall(json.decode, data)
            if decoded then result = res ok = type(res) == 'table' and res.ok end
        end
        if not ok then
            busy = false
            status:setColor('#e7a08a')
            if result and result.error then
                status:setText(result.error)
            else
                status:setText("Couldn't reach the Ao account service. Nothing was saved.")
            end
            shake(status)
            return
        end
        local savedName = result.character and result.character.name or name
        status:setText('')
        g_logger.info('[ao_menu] character created on server: ' .. savedName .. ' (' .. cls.id .. ')')
        playCreatedAnimation(savedName, function()
            busy = false
            stopPulse()
            showCharList(creator, savedName)
        end)
    end)
end
