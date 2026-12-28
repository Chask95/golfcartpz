-- GolfCart_Shared.lua
-- Shared constants and helpers for Base.GolfCart (Build 42).

GolfCart = GolfCart or {}
GolfCart.Create = GolfCart.Create or {}
GolfCart.Init = GolfCart.Init or {}
GolfCart.Update = GolfCart.Update or {}
GolfCart.Use = GolfCart.Use or {}

GolfCart.MOD_ID = "GolfCartB42"
GolfCart.SCRIPT_NAME = "Base.GolfCart"
GolfCart.COMMAND_MODULE = "GolfCartB42"

-- VehicleEngine.setFeatures() stores loudness as floor(arg * 0.37037036).
GolfCart.LOUDNESS_SCALE = 0.37037036
GolfCart.IDLE_LOUDNESS = 4
GolfCart.DRIVE_LOUDNESS = 12
GolfCart.GENERATOR_SEARCH_RADIUS = 10
GolfCart.GENERATOR_FUEL_FOR_FULL_CHARGE = 15.0 -- 15% generator fuel for a full 0% -> 100% recharge
GolfCart.DONOR_BATTERY_EFFICIENCY = 0.80       -- full donor car battery restores up to 80% charge
GolfCart.CARGO_CAPACITY = 30
GolfCart.CARGO_MODELS = { "CargoStage1", "CargoStage2", "CargoStage3" }
GolfCart._cargoStageCache = GolfCart._cargoStageCache or {}

function GolfCart.updateCargoVisuals(vehicle, force)
    if not vehicle or not GolfCart.isGolfCart(vehicle) or type(vehicle.getPartById) ~= "function" then
        return
    end
    local part = vehicle:getPartById("TruckBed")
    if not part or type(part.setModelVisible) ~= "function" then
        return
    end

    local container = part:getItemContainer()
    local weight = container and (tonumber(container:getContentsWeight()) or 0.0) or 0.0
    local cap = container and (tonumber(container:getCapacity()) or GolfCart.CARGO_CAPACITY) or GolfCart.CARGO_CAPACITY
    if cap <= 0 then
        cap = GolfCart.CARGO_CAPACITY
    end

    local stage = 0
    if weight > 0.001 then
        local ratio = weight / cap
        if ratio <= 0.35 then
            stage = 1
        elseif ratio <= 0.70 then
            stage = 2
        else
            stage = 3
        end
    end

    local vid = (type(vehicle.getId) == "function" and vehicle:getId()) or vehicle
    if not force and GolfCart._cargoStageCache[vid] == stage then
        return
    end
    GolfCart._cargoStageCache[vid] = stage

    for i, modelName in ipairs(GolfCart.CARGO_MODELS) do
        part:setModelVisible(modelName, i == stage)
    end
end

function GolfCart.toStoredLoudness(rawLoudness)
    return math.floor((tonumber(rawLoudness) or 0) * GolfCart.LOUDNESS_SCALE)
end

function GolfCart.syncElectricEngine(vehicle, targetRawLoudness)
    if not vehicle or not GolfCart.isGolfCart(vehicle) then
        return
    end
    -- Skip offscreen VirtualVehicle instances.
    if type(vehicle.getEnginePower) ~= "function"
        or type(vehicle.getEngineQuality) ~= "function"
        or type(vehicle.getEngineLoudness) ~= "function"
        or type(vehicle.setEngineFeature) ~= "function" then
        return
    end
    local script = vehicle:getScript()
    local scriptForce = (script and script.getEngineForce and tonumber(script:getEngineForce())) or 2400
    local currentPower = tonumber(vehicle:getEnginePower()) or 0
    local currentQuality = tonumber(vehicle:getEngineQuality()) or 0
    local currentLoudness = tonumber(vehicle:getEngineLoudness()) or 0
    local desiredStoredLoudness = GolfCart.toStoredLoudness(targetRawLoudness)

    local safePower = scriptForce
    local safeQuality = currentQuality > 0 and currentQuality or 70

    if currentPower ~= safePower or currentQuality <= 0 or currentLoudness ~= desiredStoredLoudness then
        vehicle:setEngineFeature(safeQuality, targetRawLoudness, safePower)
        if isServer and isServer() and vehicle.transmitEngine then
            vehicle:transmitEngine()
        end
    end
end

function GolfCart.prepareReadyToDrive(vehicle, playerObj)
    if not vehicle or not GolfCart.isGolfCart(vehicle) then
        return
    end

    local enginePart = vehicle:getPartById("Engine")
    if enginePart then
        enginePart:setCondition(100)
    end
    GolfCart.syncElectricEngine(vehicle, GolfCart.DRIVE_LOUDNESS)

    local auxBattery = vehicle:getPartById("Battery")
    if auxBattery then
        if not auxBattery:getInventoryItem() and VehicleUtils and VehicleUtils.createPartInventoryItem then
            VehicleUtils.createPartInventoryItem(auxBattery)
        end
        auxBattery:setCondition(100)
        local batItem = auxBattery:getInventoryItem()
        if batItem then
            GolfCart.setItemUsesFloat(batItem, 1.0)
        end
    end

    GolfCart.syncBatteryToGasTank(vehicle)

    local hoodPart = vehicle:getPartById("EngineDoor")
    if hoodPart then
        if not hoodPart:getInventoryItem() and VehicleUtils and VehicleUtils.createPartInventoryItem then
            VehicleUtils.createPartInventoryItem(hoodPart)
        end
        hoodPart:setCondition(100)
        if hoodPart:getDoor() then
            hoodPart:getDoor():setLocked(false)
        end
    end

    local cargoPart = vehicle:getPartById("TruckBed")
    if cargoPart then
        if not cargoPart:getInventoryItem() and VehicleUtils and VehicleUtils.createPartInventoryItem then
            VehicleUtils.createPartInventoryItem(cargoPart)
        end
        cargoPart:setCondition(100)
        local cargoItem = cargoPart:getInventoryItem()
        if cargoItem and type(cargoItem.setMaxCapacity) == "function" then
            cargoItem:setMaxCapacity(GolfCart.CARGO_CAPACITY)
        end
        local cargoContainer = cargoPart:getItemContainer()
        if cargoContainer and type(cargoContainer.setCapacity) == "function" then
            cargoContainer:setCapacity(GolfCart.CARGO_CAPACITY)
        end
    end
    GolfCart.updateCargoVisuals(vehicle, true)

    for _, tireId in ipairs({ "TireFrontLeft", "TireFrontRight", "TireRearLeft", "TireRearRight" }) do
        local tirePart = vehicle:getPartById(tireId)
        if tirePart then
            if not tirePart:getInventoryItem() and VehicleUtils and VehicleUtils.createPartInventoryItem then
                VehicleUtils.createPartInventoryItem(tirePart)
            end
            tirePart:setCondition(100)
            tirePart:setContainerContentAmount(tirePart:getContainerCapacity(), false, true)
            if tirePart.getWheelIndex and vehicle.setTireRemoved then
                vehicle:setTireRemoved(tirePart:getWheelIndex(), false)
            end
        end
    end

    if playerObj and vehicle.createVehicleKey then
        local key = vehicle:createVehicleKey()
        if key then
            playerObj:getInventory():AddItem(key)
        end
    end
end

function GolfCart.isGolfCart(vehicle)
    if not vehicle or type(vehicle.getScriptName) ~= "function" then
        return false
    end
    return vehicle:getScriptName() == GolfCart.SCRIPT_NAME
end

function GolfCart.getItemUsesFloat(item)
    if not item then
        return 0.0
    end
    if type(item.getCurrentUsesFloat) == "function" then
        return tonumber(item:getCurrentUsesFloat()) or 0.0
    end
    if type(item.getUsedDelta) == "function" then
        return tonumber(item:getUsedDelta()) or 0.0
    end
    return 0.0
end

function GolfCart.setItemUsesFloat(item, value)
    if not item then
        return
    end
    local clamped = math.max(0.0, math.min(1.0, tonumber(value) or 0.0))
    if type(item.setCurrentUsesFloat) == "function" then
        item:setCurrentUsesFloat(clamped)
    elseif type(item.setUsedDelta) == "function" then
        item:setUsedDelta(clamped)
    end
end

function GolfCart.syncBatteryToGasTank(vehicle)
    if not vehicle or not GolfCart.isGolfCart(vehicle) or type(vehicle.getPartById) ~= "function" then
        return
    end
    local batPart = vehicle:getPartById("Battery")
    local batItem = batPart and batPart:getInventoryItem() or nil
    local charge = batItem and GolfCart.getItemUsesFloat(batItem) or 0.0
    local gasPart = vehicle:getPartById("GasTank")
    if gasPart then
        local cap = tonumber(gasPart:getContainerCapacity()) or 25.0
        local targetAmt = math.max(0.0, math.min(cap, charge * cap))
        local curAmt = tonumber(gasPart:getContainerContentAmount()) or 0.0
        if math.abs(curAmt - targetAmt) > 0.001 then
            gasPart:setContainerContentAmount(targetAmt, false, true)
        end
    end
end

-- Battery is the single source of truth; mirrors charge 1:1 to the dashboard GasTank gauge.
function GolfCart.getChargeInfo(vehicle)
    if not GolfCart.isGolfCart(vehicle) or type(vehicle.getPartById) ~= "function" then
        return nil, nil, 0.0
    end
    GolfCart.syncBatteryToGasTank(vehicle)
    local batPart = vehicle:getPartById("Battery")
    local batItem = batPart and batPart:getInventoryItem() or nil
    if not batItem then
        return batPart, nil, 0.0
    end
    return batPart, batItem, GolfCart.getItemUsesFloat(batItem)
end

function GolfCart.needsCharge(vehicle)
    local _, batItem, ratio = GolfCart.getChargeInfo(vehicle)
    return (batItem ~= nil) and (ratio < 0.995), batItem, ratio
end

function GolfCart.findNearbyActiveGenerator(vehicle, radius)
    if not vehicle then
        return nil
    end
    local sq = vehicle:getSquare()
    local cell = getCell and getCell() or nil
    if not sq or not cell then
        return nil
    end

    local searchRadius = radius or GolfCart.GENERATOR_SEARCH_RADIUS
    local vx, vy, vz = sq:getX(), sq:getY(), sq:getZ()
    local bestGen = nil
    local bestDistSq = (searchRadius + 1) * (searchRadius + 1)

    for dx = -searchRadius, searchRadius do
        for dy = -searchRadius, searchRadius do
            local distSq = dx * dx + dy * dy
            if distSq <= searchRadius * searchRadius and distSq < bestDistSq then
                local checkSq = cell:getGridSquare(vx + dx, vy + dy, vz)
                if checkSq and type(checkSq.getGenerator) == "function" then
                    local gen = checkSq:getGenerator()
                    if gen and gen:isActivated() and (tonumber(gen:getFuel()) or 0) > 0.05 then
                        bestGen = gen
                        bestDistSq = distSq
                    end
                end
            end
        end
    end

    return bestGen
end

function GolfCart.isCarBatteryItem(item)
    if not item then
        return false
    end
    local fullType = item.getFullType and item:getFullType() or ""
    if fullType == "Base.CarBattery1" or fullType == "Base.CarBattery2" or fullType == "Base.CarBattery3" then
        return true
    end
    if type(item.hasTag) == "function" and ItemTag and ItemTag.CAR_BATTERY then
        local ok, tagged = pcall(item.hasTag, item, ItemTag.CAR_BATTERY)
        if ok and tagged then
            return true
        end
    end
    local itemType = item.getType and item:getType() or ""
    return string.sub(itemType, 1, 10) == "CarBattery"
end

function GolfCart.findItemByIdRecursive(container, itemId)
    if not container or not itemId then
        return nil
    end
    local items = container:getItems()
    if not items then
        return nil
    end
    for i = 0, items:size() - 1 do
        local item = items:get(i)
        if item then
            if type(item.getID) == "function" and item:getID() == itemId then
                return item
            end
            if item.getInventory and instanceof and instanceof(item, "InventoryContainer") then
                local found = GolfCart.findItemByIdRecursive(item:getInventory(), itemId)
                if found then
                    return found
                end
            end
        end
    end
    return nil
end

function GolfCart.findUsableCarBattery(playerObj)
    if not playerObj then
        return nil
    end
    local inv = playerObj:getInventory()
    if not inv then
        return nil
    end

    local bestItem = nil
    local bestCharge = 0.02

    local function checkContainer(container)
        if not container then
            return
        end
        local items = container:getItems()
        if not items then
            return
        end
        for i = 0, items:size() - 1 do
            local item = items:get(i)
            if item then
                if GolfCart.isCarBatteryItem(item) then
                    local charge = GolfCart.getItemUsesFloat(item)
                    if charge > bestCharge then
                        bestCharge = charge
                        bestItem = item
                    end
                elseif item.getInventory and instanceof and instanceof(item, "InventoryContainer") then
                    checkContainer(item:getInventory())
                end
            end
        end
    end

    checkContainer(inv)
    return bestItem
end

return GolfCart
