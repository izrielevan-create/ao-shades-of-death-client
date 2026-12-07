-- Ao: Shades of Death - character list.
-- Characters live in the REAL server database. Until the game login protocol
-- is wired, the client talks to the local dev account service
-- (ao-shades-of-death-server/tools/ao_account_service), which writes the
-- Canary `players` table under one local test account.

AO_ACCOUNT_SERVICE = 'http://127.0.0.1:8099'

AO_CLASS_NAMES = { wizard = 'Wizard', sorceress = 'Sorceress', strider = 'Strider', warden = 'Warden' }
AO_RACE_NAMES = { human = 'Human', elf = 'Elf', darkelf = 'Dark Elf' }

local listScreen = nil
local rowsPanel = nil
local characters = {}
local selectedRow = nil
local highlightName = nil
local requestId = 0

local function setStatus(text, color)
    local label = listScreen:getChildById('content'):getChildById('statusLabel')
    label:setText(text or '')
    label:setColor(color or '#8f857a')
end

local function child(id)
    return listScreen:getChildById('content'):getChildById(id)
end

local function selectRow(index)
    selectedRow = index
    for i, row in ipairs(rowsPanel:getChildren()) do
        row:setOn(i == index)
        row.hoverLocked = (i == index)
        local glow = row:getChildById('hoverGlow')
        if i == index then glow:setOpacity(0) end
    end
end

local function pulseRow(row)
    local glow = row:getChildById('hoverGlow')
    local t = 0
    local ev
    ev = cycleEvent(function()
        t = t + 1
        glow:setOpacity(0.9 * math.abs(math.sin(t * 0.12)) * math.max(0, 1 - t / 60))
        if t >= 60 then removeEvent(ev) glow:setOpacity(0) end
    end, 16)
end

local function rebuildRows()
    rowsPanel:destroyChildren()
    selectedRow = nil
    local hasChars = #characters > 0
    child('emptyLabel'):setVisible(not hasChars)
    child('createButton'):setVisible(not hasChars)
    child('newButton'):setVisible(hasChars)
    child('enterButton'):setVisible(hasChars)
    local highlightIndex = nil
    for i, c in ipairs(characters) do
        local row = g_ui.createWidget('AoCharRow', rowsPanel)
        row:getChildById('icon'):setImageSource('/images/ao/20-icon-' .. (AO_CLASS_NAMES[c.class] and c.class or 'wizard'))
        row:getChildById('name'):setText(c.name)
        row:getChildById('info'):setText(string.format('Level %d   %s %s', c.level or 1,
            AO_RACE_NAMES[c.race] or '?', AO_CLASS_NAMES[c.class] or '?'))
        row.onClick = function() selectRow(i) end
        row.onDoubleClick = function() selectRow(i) onEnterWorld() end
        attachHoverGlow(row, 0.45)
        if highlightName and c.name == highlightName then highlightIndex = i end
    end
    if hasChars then
        selectRow(highlightIndex or 1)
        if highlightIndex then
            pulseRow(rowsPanel:getChildren()[highlightIndex])
        end
    end
    highlightName = nil
end

function refreshCharacters()
    requestId = requestId + 1
    local myRequest = requestId
    setStatus('Loading characters...')
    HTTP.getJSON(AO_ACCOUNT_SERVICE .. '/api/characters', function(data, err)
        if myRequest ~= requestId or not listScreen then return end
        if err or type(data) ~= 'table' then
            g_logger.warning('[ao_menu] account service error: ' .. tostring(err))
            characters = {}
            rebuildRows()
            child('createButton'):setEnabled(false)
            child('newButton'):setEnabled(false)
            setStatus("Can't reach the Ao account service at " .. AO_ACCOUNT_SERVICE .. '. Characters are saved on the server, so start it first.', '#e7a08a')
            return
        end
        child('createButton'):setEnabled(true)
        child('newButton'):setEnabled(true)
        characters = data.characters or {}
        rebuildRows()
        child('accountLabel'):setText('Account: ' .. tostring(data.account or '?') .. '  (local dev server)')
        setStatus(#characters .. ' saved on the server')
        g_logger.info('[ao_menu] character list loaded: ' .. #characters)
    end)
end

function initCharList()
    listScreen = g_ui.displayUI('charlist')
    listScreen:hide()
    rowsPanel = child('rows')
    attachHoverGlowsIn(listScreen)
end

function terminateCharList()
    if listScreen then listScreen:destroy() listScreen = nil end
end

function showCharList(fromWidget, newName)
    highlightName = newName
    switchScreen(fromWidget, listScreen)
    refreshCharacters()
end

function hideCharList()
    if listScreen then listScreen:hide() end
end

function isCharListVisible()
    return listScreen ~= nil and listScreen:isVisible()
end

function getCharListScreen()
    return listScreen
end

function onCharListBack()
    switchScreen(listScreen, getStartScreen())
end

function openCreator()
    showCreator(listScreen)
end

function onEnterWorld()
    local c = characters[selectedRow or 0]
    if not c then return end
    if c.class == 'strider' then                      -- dev: the Strider is the only class with sprites so far
        showAoWorld(listScreen)                      -- v4: the engine street (v3 widget room stays as showTestRoom)
        return
    end
    local box = displayInfoBox('Ao: Shades of Death', 'Server not live yet.\n\n' .. c.name .. ' is saved and waiting.')
    if box then box:raise() box:focus() end
end
