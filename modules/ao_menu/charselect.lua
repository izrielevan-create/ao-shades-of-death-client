-- Ao: Shades of Death - character (class) select.
-- Selected class: full brightness + gold glow frame + lit ring icon.
-- Others: dimmed, desaturated copy of the render (built by tools/ao/build_menu_art.py).

AO_CLASSES = {
    { id = 'wizard',    name = 'Wizard',    desc = 'Old knowledge, older spells. The book remembers everything.' },
    { id = 'sorceress', name = 'Sorceress', desc = 'Bends raw power through the orb. Burns bright, burns fast.' },
    { id = 'strider',   name = 'Strider',   desc = 'Walks into the fight and hits it with a mountain.' },
    { id = 'warden',    name = 'Warden',    desc = 'Holds the haunted western border. What crawls out of the dark, a Warden puts back in the ground.' },
}

local charScreen = nil
local cards = {}
local icons = {}
local selected = 1
local pulseEvent = nil
local pulseT = 0

local function img(id, dim)
    return '/images/ao/19-char-' .. id .. (dim and '-dim' or '')
end

local function icon(id, dim)
    return '/images/ao/20-icon-' .. id .. (dim and '-dim' or '')
end

local function applySelection()
    for i, cls in ipairs(AO_CLASSES) do
        local lit = (i == selected)
        local card = cards[i]
        card:getChildById('portrait'):setImageSource(img(cls.id, not lit))
        card:getChildById('glow'):setVisible(lit)
        card:getChildById('frame'):setVisible(not lit)
        card:getChildById('plate'):setColor(lit and '#ffe2a0' or '#7d756b')
        local ic = icons[i]
        ic:getChildById('face'):setImageSource(icon(cls.id, not lit))
        ic:getChildById('ring'):setImageSource(lit and '/images/ao/ui/ring-lit' or '/images/ao/ui/ring-dim')
    end
    local cls = AO_CLASSES[selected]
    charScreen:getChildById('className'):setText(cls.name:upper())
    charScreen:getChildById('classDesc'):setText(cls.desc)
end

function selectClass(index)
    local n = #AO_CLASSES
    selected = ((index - 1) % n) + 1
    g_settings.set('ao.class', AO_CLASSES[selected].id)
    if charScreen then applySelection() end
end

local function onLeft()
    if isCharSelectVisible() then selectClass(selected - 1) end
end

local function onRight()
    if isCharSelectVisible() then selectClass(selected + 1) end
end

local function onEnter()
    if isCharSelectVisible() then onCharConfirm() end
end

local function startPulse()
    if pulseEvent then return end
    pulseEvent = cycleEvent(function()
        pulseT = pulseT + 0.08
        local card = cards[selected]
        if card then
            card:getChildById('glow'):setOpacity(0.78 + 0.22 * math.sin(pulseT))
        end
    end, 40)
end

local function stopPulse()
    if pulseEvent then removeEvent(pulseEvent) pulseEvent = nil end
end

function initCharSelect()
    charScreen = g_ui.displayUI('charselect')
    charScreen:hide()
    local cardPanel = charScreen:getChildById('cards')
    local iconPanel = charScreen:getChildById('icons')
    for i, cls in ipairs(AO_CLASSES) do
        local card = g_ui.createWidget('AoClassCard', cardPanel)
        card:setId('card_' .. cls.id)
        card:getChildById('plate'):setText(cls.name)
        card.onClick = function() selectClass(i) end
        cards[i] = card

        local ic = g_ui.createWidget('AoClassIcon', iconPanel)
        ic:setId('icon_' .. cls.id)
        ic:setTooltip(cls.name)
        ic.onClick = function() selectClass(i) end
        icons[i] = ic
    end
    local saved = g_settings.getString('ao.class')
    for i, cls in ipairs(AO_CLASSES) do
        if cls.id == saved then selected = i end
    end
    applySelection()

    g_keyboard.bindKeyDown('Left', onLeft)
    g_keyboard.bindKeyDown('Right', onRight)
    g_keyboard.bindKeyDown('Enter', onEnter)
end

function terminateCharSelect()
    stopPulse()
    g_keyboard.unbindKeyDown('Left', onLeft)
    g_keyboard.unbindKeyDown('Right', onRight)
    g_keyboard.unbindKeyDown('Enter', onEnter)
    if charScreen then charScreen:destroy() charScreen = nil end
    cards, icons = {}, {}
end

function showCharSelect()
    charScreen:show()
    charScreen:raise()
    charScreen:focus()
    applySelection()
    startPulse()
end

function hideCharSelect()
    if charScreen then charScreen:hide() end
    stopPulse()
end

function isCharSelectVisible()
    return charScreen ~= nil and charScreen:isVisible()
end

function onCharBack()
    hideCharSelect()
    showStart()
end

function onCharConfirm()
    local cls = AO_CLASSES[selected]
    local server = AO_SERVERS[g_settings.getNumber('ao.server', 1)] or AO_SERVERS[1]
    if not server.live then
        local box = displayInfoBox('Ao: Shades of Death', 'Server not live yet.\n\nYour pick is saved: ' .. cls.name .. '.')
        if box then
            box:raise()
            box:focus()
        end
        g_logger.info('[ao_menu] confirm pressed: ' .. cls.id .. ' (server not live)')
        return
    end
    -- TODO when NA is live: hand off to the stock login flow
    -- (EnterGame / CharacterList) with the chosen class.
end
