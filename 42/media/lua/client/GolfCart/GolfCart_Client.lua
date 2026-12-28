-- GolfCart_Client.lua
-- Client logic for Base.GolfCart: electric motor hum, seat anim hooks, and cargo visual sync.

require "Vehicles/TimedActions/ISEnterVehicle"
require "Vehicles/TimedActions/ISExitVehicle"
require "Vehicles/TimedActions/ISSwitchVehicleSeat"
pcall(require, "TimedActions/ISInventoryTransferAction")
require "GolfCart/GolfCart_Shared"

GolfCartClient = GolfCartClient or {}
GolfCartClient.activeWhines = GolfCartClient.activeWhines or {}
local hasActiveWhines = false

local WHINE_MIN_SPEED_KMH = 0.35
local WHINE_MAX_SPEED_KMH = 24.0

local function stopSoundHandle(emitter, soundId)
    if not emitter or not soundId or soundId == 0 then
        return
    end
    if type(emitter.stopSound) == "function" then
        emitter:stopSound(soundId)
    elseif type(emitter.stopOrTriggerSound) == "function" then
        emitter:stopOrTriggerSound(soundId)
    end
end

local function stopWhine(entry)
    if not entry then
        return
    end
    if entry.vehicle then
        local emitter = entry.vehicle:getEmitter()
        if emitter then
            stopSoundHandle(emitter, entry.lowId)
            stopSoundHandle(emitter, entry.highId)
        end
    end
    entry.lowId = nil
    entry.highId = nil
end

-- Volume crossfade only; FMODSoundEmitter.setPitch logs to console every frame in B42.
local function syncLoopBand(emitter, currentId, soundName, targetVol)
    if targetVol <= 0.005 then
        stopSoundHandle(emitter, currentId)
        return nil
    end

    local soundId = currentId
    local isPlaying = false
    if soundId and soundId ~= 0 and type(emitter.isPlaying) == "function" then
        isPlaying = emitter:isPlaying(soundId)
    end

    if not isPlaying and type(emitter.playSound) == "function" then
        soundId = emitter:playSound(soundName)
    end

    if soundId and soundId ~= 0 and type(emitter.setVolume) == "function" then
        emitter:setVolume(soundId, targetVol)
    end

    return soundId
end

local function updateWhineForEntry(entry)
    local vehicle = entry and entry.vehicle or nil
    if not vehicle or not GolfCart.isGolfCart(vehicle) or not vehicle:getSquare() then
        stopWhine(entry)
        return false
    end

    if not vehicle:isEngineRunning() then
        stopWhine(entry)
        return false
    end

    local speedKmH = math.abs(tonumber(vehicle:getCurrentSpeedKmHour()) or 0.0)
    if speedKmH <= WHINE_MIN_SPEED_KMH then
        stopWhine(entry)
        return true
    end

    local emitter = vehicle:getEmitter()
    if not emitter then
        return false
    end

    local t = math.min(1.0, speedKmH / WHINE_MAX_SPEED_KMH)
    local lowVol
    if t <= 0.45 then
        lowVol = 0.08 + (t / 0.45) * 0.32
    else
        lowVol = 0.40 - ((t - 0.45) / 0.55) * 0.25
    end
    local highVol = 0.0
    if t > 0.20 then
        highVol = ((t - 0.20) / 0.80) * 0.42
    end

    entry.lowId = syncLoopBand(emitter, entry.lowId, "GolfCartMotorLow", lowVol)
    entry.highId = syncLoopBand(emitter, entry.highId, "GolfCartMotorHigh", highVol)

    return true
end

local function onTick()
    if not hasActiveWhines then
        return
    end
    local anyRemaining = false
    for vehicleId, entry in pairs(GolfCartClient.activeWhines) do
        if updateWhineForEntry(entry) then
            anyRemaining = true
        else
            GolfCartClient.activeWhines[vehicleId] = nil
        end
    end
    hasActiveWhines = anyRemaining
end

local function setSeatAnimVars(character, seat)
    if not character or type(character.setVariable) ~= "function" then
        return
    end
    local isDriver = (seat == 0)
    character:setVariable("GolfCartSeated", true)
    character:setVariable("GolfCartDriver", isDriver)
    character:setVariable("GolfCartPassenger", not isDriver)
    character:setVariable("GolfCartSeatSide", isDriver and "Left" or "Right")
end

local function clearSeatAnimVars(character)
    if not character or type(character.clearVariable) ~= "function" then
        return
    end
    if type(character.getVariableBoolean) == "function" then
        if character:getVariableBoolean("GolfCartSeated") then
            character:clearVariable("GolfCartSeated")
        end
        if character:getVariableBoolean("GolfCartDriver") then
            character:clearVariable("GolfCartDriver")
        end
        if character:getVariableBoolean("GolfCartPassenger") then
            character:clearVariable("GolfCartPassenger")
        end
    end
    if type(character.getVariableString) == "function" then
        local side = character:getVariableString("GolfCartSeatSide")
        if side and side ~= "" then
            character:clearVariable("GolfCartSeatSide")
        end
    end
end

local function setVehicleSeatPos(vehicle, character, seat, posId)
    if not vehicle or not character or not seat or seat < 0 then
        return
    end
    vehicle:setCharacterPosition(character, seat, posId)
    if type(vehicle.transmitCharacterPosition) == "function" then
        vehicle:transmitCharacterPosition(seat, posId)
    end
end

-- Enter/exit/switch hooks only run for Base.GolfCart and chain through the original methods.
if ISEnterVehicle and not ISEnterVehicle._golfCartHooked then
    ISEnterVehicle._golfCartHooked = true
    local originalEnterStart = ISEnterVehicle.start
    local originalEnterStop = ISEnterVehicle.stop
    local originalEnterPerform = ISEnterVehicle.perform

    function ISEnterVehicle:start()
        local result = originalEnterStart(self)
        if GolfCart.isGolfCart(self.vehicle) then
            setSeatAnimVars(self.character, self.seat)
            setVehicleSeatPos(self.vehicle, self.character, self.seat, "seatstep")
        end
        return result
    end

    function ISEnterVehicle:stop()
        local result = originalEnterStop(self)
        if GolfCart.isGolfCart(self.vehicle) then
            clearSeatAnimVars(self.character)
        end
        return result
    end

    function ISEnterVehicle:perform()
        if GolfCart.isGolfCart(self.vehicle) then
            setSeatAnimVars(self.character, self.seat)
        end
        return originalEnterPerform(self)
    end
end

if ISExitVehicle and not ISExitVehicle._golfCartHooked then
    ISExitVehicle._golfCartHooked = true
    local originalExitStart = ISExitVehicle.start
    local originalExitStop = ISExitVehicle.stop
    local originalExitPerform = ISExitVehicle.perform

    function ISExitVehicle:start()
        local result = originalExitStart(self)
        local vehicle = self.character and self.character:getVehicle() or nil
        if GolfCart.isGolfCart(vehicle) then
            local seat = vehicle:getSeat(self.character)
            if seat and seat >= 0 then
                setSeatAnimVars(self.character, seat)
                setVehicleSeatPos(vehicle, self.character, seat, "seatstep")
            end
        end
        return result
    end

    function ISExitVehicle:stop()
        local vehicle = self.character and self.character:getVehicle() or nil
        local seat = (vehicle and vehicle.getSeat and self.character) and vehicle:getSeat(self.character) or -1
        local result = originalExitStop(self)
        if GolfCart.isGolfCart(vehicle) and seat and seat >= 0 and self.character and self.character:getVehicle() == vehicle then
            setVehicleSeatPos(vehicle, self.character, seat, "inside")
        end
        return result
    end

    function ISExitVehicle:perform()
        local vehicle = self.character and self.character:getVehicle() or nil
        local wasGolfCart = GolfCart.isGolfCart(vehicle)
        local result = originalExitPerform(self)
        if wasGolfCart then
            clearSeatAnimVars(self.character)
        end
        return result
    end
end

if ISSwitchVehicleSeat and not ISSwitchVehicleSeat._golfCartHooked then
    ISSwitchVehicleSeat._golfCartHooked = true
    local originalSwitchStart = ISSwitchVehicleSeat.start
    local originalSwitchStop = ISSwitchVehicleSeat.stop
    local originalSwitchPerform = ISSwitchVehicleSeat.perform

    function ISSwitchVehicleSeat:start()
        local result = originalSwitchStart(self)
        local vehicle = self.character and self.character:getVehicle() or nil
        if GolfCart.isGolfCart(vehicle) then
            local seat = vehicle:getSeat(self.character)
            if seat and seat >= 0 then
                setSeatAnimVars(self.character, seat)
                setVehicleSeatPos(vehicle, self.character, seat, "seatbase")
            end
        end
        return result
    end

    function ISSwitchVehicleSeat:stop()
        local vehicle = self.character and self.character:getVehicle() or nil
        local seat = (vehicle and vehicle.getSeat and self.character) and vehicle:getSeat(self.character) or -1
        local result = originalSwitchStop(self)
        if GolfCart.isGolfCart(vehicle) and seat and seat >= 0 and self.character and self.character:getVehicle() == vehicle then
            setVehicleSeatPos(vehicle, self.character, seat, "inside")
        end
        return result
    end

    function ISSwitchVehicleSeat:perform()
        local vehicle = self.character and self.character:getVehicle() or nil
        if GolfCart.isGolfCart(vehicle) then
            setSeatAnimVars(self.character, self.seatTo)
        end
        return originalSwitchPerform(self)
    end
end

local function registerMechanicsOverlay()
    if ISCarMechanicsOverlay and ISCarMechanicsOverlay.CarList then
        if not ISCarMechanicsOverlay.CarList[GolfCart.SCRIPT_NAME] then
            ISCarMechanicsOverlay.CarList[GolfCart.SCRIPT_NAME] = {
                imgPrefix = "smallcar_",
                x = 10,
                y = 0,
            }
        end
    end
end

if ISInventoryTransferAction and ISInventoryTransferAction.perform and not ISInventoryTransferAction._golfCartHooked then
    ISInventoryTransferAction._golfCartHooked = true
    local originalTransferPerform = ISInventoryTransferAction.perform

    function ISInventoryTransferAction:perform()
        local result = originalTransferPerform(self)
        local srcParent = self.srcContainer and type(self.srcContainer.getParent) == "function" and self.srcContainer:getParent() or nil
        if GolfCart.isGolfCart(srcParent) then
            GolfCart.updateCargoVisuals(srcParent, false)
        end
        local destParent = self.destContainer and type(self.destContainer.getParent) == "function" and self.destContainer:getParent() or nil
        if destParent ~= srcParent and GolfCart.isGolfCart(destParent) then
            GolfCart.updateCargoVisuals(destParent, false)
        end
        return result
    end
end

local cargoSyncCounter = {}

local function syncLoadedCart(vehicle, playerObj)
    if not GolfCart.isGolfCart(vehicle) then
        return
    end
    local part = type(vehicle.getPartById) == "function" and vehicle:getPartById("TruckBed") or nil
    local container = part and part:getItemContainer() or nil
    if container and type(container.isExplored) == "function" and not container:isExplored() then
        if isClient and isClient() then
            if type(container.requestServerItemsForContainer) == "function" then
                container:requestServerItemsForContainer()
            end
        elseif ItemPicker and type(ItemPicker.fillContainer) == "function" then
            ItemPicker.fillContainer(container, playerObj)
        end
        if type(container.setExplored) == "function" then
            container:setExplored(true)
        end
    end
    GolfCart.updateCargoVisuals(vehicle, false)
    GolfCart.syncBatteryToGasTank(vehicle)
end

local function onPlayerUpdate(playerObj)
    if not playerObj then
        return
    end

    local pkey = (type(playerObj.getPlayerNum) == "function" and playerObj:getPlayerNum()) or 0
    local cnt = (cargoSyncCounter[pkey] or 0) + 1
    if cnt >= 20 then
        cnt = 0
        local cell = getCell and getCell() or nil
        local vehicles = (cell and type(cell.getVehicles) == "function") and cell:getVehicles() or nil
        if vehicles then
            if type(vehicles.iterator) == "function" then
                local it = vehicles:iterator()
                while it and it:hasNext() do
                    syncLoadedCart(it:next(), playerObj)
                end
            elseif type(vehicles.size) == "function" and type(vehicles.get) == "function" then
                for i = 0, vehicles:size() - 1 do
                    syncLoadedCart(vehicles:get(i), playerObj)
                end
            end
        end
    end
    cargoSyncCounter[pkey] = cnt

    local vehicle = playerObj:getVehicle()
    if not GolfCart.isGolfCart(vehicle) then
        clearSeatAnimVars(playerObj)
        return
    end

    local seat = type(vehicle.getSeat) == "function" and vehicle:getSeat(playerObj) or 0
    setSeatAnimVars(playerObj, seat)

    if cnt == 0 then
        GolfCart.updateCargoVisuals(vehicle, false)
    end
    GolfCart.syncBatteryToGasTank(vehicle)

    if type(vehicle.setExhaustEnabled) == "function" then
        vehicle:setExhaustEnabled(false)
    end

    -- Keep side doors/windows absent and open so zombies can reach in
    for _, doorId in ipairs({ "DoorFrontLeft", "DoorFrontRight" }) do
        local doorPart = vehicle:getPartById(doorId)
        if doorPart then
            if doorPart:getInventoryItem() then
                doorPart:setInventoryItem(nil)
            end
            if doorPart:getDoor() and doorPart:getDoor():isLocked() then
                doorPart:getDoor():setLocked(false)
            end
        end
    end
    for _, winId in ipairs({ "WindowFrontLeft", "WindowFrontRight" }) do
        local winPart = vehicle:getPartById(winId)
        if winPart then
            if winPart:getInventoryItem() then
                winPart:setInventoryItem(nil)
            end
            if winPart:getWindow() and not winPart:getWindow():isOpen() then
                winPart:getWindow():setOpen(true)
            end
        end
    end

    if vehicle:isEngineRunning() and type(vehicle.getId) == "function" then
        local vid = vehicle:getId()
        if vid then
            local entry = GolfCartClient.activeWhines[vid]
            if not entry or entry.vehicle ~= vehicle then
                if entry then
                    stopWhine(entry)
                end
                GolfCartClient.activeWhines[vid] = { vehicle = vehicle, lowId = nil, highId = nil }
                hasActiveWhines = true
            end
        end
    end

    if not (isClient and isClient()) and vehicle:isEngineRunning() then
        local speedKmH = math.abs(tonumber(vehicle:getCurrentSpeedKmHour()) or 0.0)
        local desiredLoudness = (speedKmH < 1.5) and GolfCart.IDLE_LOUDNESS or GolfCart.DRIVE_LOUDNESS
        GolfCart.syncElectricEngine(vehicle, desiredLoudness)
    end
end

function GolfCart.debugSpawn()
    local playerObj = getPlayer and getPlayer() or nil
    if not playerObj then
        return nil
    end

    local sq = playerObj:getSquare()
    if not sq then
        return nil
    end

    local cell = getCell and getCell() or nil
    local spawnSq = (cell and cell:getGridSquare(sq:getX() + 2, sq:getY(), sq:getZ())) or sq

    if type(addVehicleDebug) == "function" then
        local vehicle = addVehicleDebug(GolfCart.SCRIPT_NAME, IsoDirections.S, nil, spawnSq)
        if vehicle then
            GolfCart.prepareReadyToDrive(vehicle, playerObj)
            return vehicle
        end
    end

    return nil
end

if Events and Events.OnGameBoot then
    Events.OnGameBoot.Add(registerMechanicsOverlay)
end
if Events and Events.OnGameStart then
    Events.OnGameStart.Add(registerMechanicsOverlay)
end
if Events and Events.OnPlayerUpdate then
    Events.OnPlayerUpdate.Add(onPlayerUpdate)
end
if Events and Events.OnTick then
    Events.OnTick.Add(onTick)
end

return GolfCartClient
