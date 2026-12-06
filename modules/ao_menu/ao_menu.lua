-- Ao: Shades of Death - front menu (start screen + server select)
-- Replaces the stock OTClient login/entergame screen at startup.
-- The stock client_entergame module stays loaded (hidden) so real
-- account login can be wired to START GAME once the NA server is live.

AO_VERSION = 'pre-alpha 0.0.3'

-- One entry for now. Fill host/port when the NA server is live.
AO_SERVERS = {
    { name = 'NA - Ao (coming soon)', host = '', port = 7171, live = false },
}

local startScreen = nil
local serverWindow = nil

local function hideStockUi()
    if EnterGame and EnterGame.hide then EnterGame.hide() end
    if ServerList and ServerList.hide then pcall(ServerList.hide) end
    for _, name in ipairs({ 'client_topmenu', 'client_bottommenu', 'client_background' }) do
        local m = modules[name]
        if m and m.hide then pcall(m.hide) end
    end
end

local function selectedServer()
    local idx = g_settings.getNumber('ao.server', 1)
    return AO_SERVERS[idx] or AO_SERVERS[1], idx
end

local function refreshServerLabel()
    if not startScreen then return end
    local server = selectedServer()
    startScreen:getChildById('serverLabel'):setText('Server: ' .. server.name)
end

function init()
    g_ui.importStyle('styles')
    startScreen = g_ui.displayUI('startscreen')
    startScreen:hide()
    startScreen:getChildById('versionLabel'):setText(AO_VERSION)
    attachHoverGlowsIn(startScreen)
    refreshServerLabel()

    initCharList()
    initCreator()
    initTestRoom()

    connect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    g_keyboard.bindKeyDown('Escape', onEscape)
end

function terminate()
    disconnect(g_game, { onGameStart = onGameStart, onGameEnd = onGameEnd })
    g_keyboard.unbindKeyDown('Escape', onEscape)
    terminateTestRoom()
    terminateCreator()
    terminateCharList()
    cancelAllTweens()
    if serverWindow then serverWindow:destroy() serverWindow = nil end
    if startScreen then startScreen:destroy() startScreen = nil end
end

-- Called by modules/client at startup instead of EnterGame.firstShow().
function showStart()
    hideStockUi()
    hideCharList()
    hideCreator()
    hideTestRoom()
    startScreen:setOpacity(1)
    startScreen:show()
    startScreen:raise()
    startScreen:focus()
end

function hideStart()
    if startScreen then startScreen:hide() end
end

function getStartScreen()
    return startScreen
end

function isStartVisible()
    return startScreen and startScreen:isVisible()
end

function onGameStart()
    hideStart()
    hideCharList()
    hideCreator()
    hideTestRoom()
    closeServerSelect()
end

function onGameEnd()
    showStart()
end

function onEscape()
    if serverWindow then closeServerSelect() return end
    if isTestRoomVisible() then onTestRoomBack() return end
    if isCreatorVisible() then onCreatorBack() return end
    if isCharListVisible() then onCharListBack() end
end

-- START GAME -> character list (saved on the server)
function onStartGame()
    closeServerSelect()
    showCharList(startScreen)
end

-- SERVER SELECT -> small list window
function onServerSelect()
    if serverWindow then closeServerSelect() return end
    serverWindow = g_ui.displayUI('serverselect')
    local list = serverWindow:getChildById('serverList')
    local _, current = selectedServer()
    for i, server in ipairs(AO_SERVERS) do
        local item = g_ui.createWidget('Label', list)
        item:setText(server.name)
        item:setPhantom(false)
        item:setFocusable(true)
        item:setHeight(22)
        item:setTextAlign(AlignLeft)
        item.serverIndex = i
        if i == current then list:focusChild(item, KeyboardFocusReason) end
    end
    list.onChildFocusChange = function(_, focused)
        if focused and focused.serverIndex then
            g_settings.set('ao.server', focused.serverIndex)
            refreshServerLabel()
        end
    end
    serverWindow:raise()
    serverWindow:focus()
end

function closeServerSelect()
    if serverWindow then
        serverWindow:destroy()
        serverWindow = nil
    end
end

-- OPTIONS -> stock options window
function onOptions()
    if modules.client_options and modules.client_options.show then
        modules.client_options.show()
    end
end

-- QUIT
function onQuit()
    g_app.exit()
end
