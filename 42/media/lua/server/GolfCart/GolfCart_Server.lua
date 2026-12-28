-- GolfCart_Server.lua
-- Server-side vehicle callbacks and multiplayer recharge handling for Base.GolfCart.

require "GolfCart/GolfCart_Shared"

GolfCartServer = GolfCartServer or {}

function GolfCart.Create.NoDoorPart(vehicle, part)
    if not part then
        return
    end
    part:setInventoryItem(nil)
    local door = part:getDoor()
    if door then
        door:setOpen(false)
        door:setLocked(false)
        door:setLockBroken(false)
    end
    local window = part:getWindow()
    if window then
        window:setOpen(true)
    end
end

GolfCart.Init.NoDoorPart = GolfCart.Create.NoDoorPart

function GolfCart.Init.Hood(vehicle, part)
    if Vehicles and Vehicles.Init and Vehicles.Init.Door then
        Vehicles.Init.Door(vehicle, part)
    end
    if part and part:getDoor() then
        part:getDoor():setLocked(false)
    end
end

function GolfCart.Init.CargoRack(vehicle, part)
    if not part then
        return
    end
    local item = part:getInventoryItem()
    if not item and VehicleUtils and VehicleUtils.createPartInventoryItem then
        item = VehicleUtils.createPartInventoryItem(part)
    end
    if item and type(item.setMaxCapacity) == "function" then
        item:setMaxCapacity(GolfCart.CARGO_CAPACITY)
    end
    local container = part:getItemContainer()
    if container and type(container.setCapacity) == "function" then
        container:setCapacity(GolfCart.CARGO_CAPACITY)
    end
    GolfCart.updateCargoVisuals(vehicle, true)
end

function GolfCart.Create.CargoRack(vehicle, part)
    if Vehicles and Vehicles.Create and Vehicles.Create.Default then
        Vehicles.Create.Default(vehicle, part)
    end
    GolfCart.Init.CargoRack(vehicle, part)
end

local function shutOffVehicle(vehicle)
    if not vehicle then
        return
    end
    if type(vehicle.shutOff) == "function" then
        vehicle:shutOff()
        return
    end
    local eng = type(vehicle.getVehicleEngine) == "function" and vehicle:getVehicleEngine() or nil
    if eng and type(eng.shutOff) == "function" then
        eng:shutOff()
    end
end

function GolfCart.Create.Battery(vehicle, part)
    if Vehicles and Vehicles.Create and Vehicles.Create.Battery then
        Vehicles.Create.Battery(vehicle, part)
    elseif part and not part:getInventoryItem() and VehicleUtils and VehicleUtils.createPartInventoryItem then
        VehicleUtils.createPartInventoryItem(part)
    end

    local batItem = part and part:getInventoryItem() or nil
    if batItem then
        local charge = 0.0
        if SandboxVars and SandboxVars.VehicleEasyUse then
            charge = 1.0
        elseif vehicle and type(vehicle.isGoodCar) == "function" and vehicle:isGoodCar() then
            charge = ZombRandFloat(0.55, 1.0)
        else
            local initialChance = 45
            local chanceOpt = SandboxVars and SandboxVars.ChanceHasGas or nil
            if chanceOpt == 1 then
                initialChance = 20
            elseif chanceOpt == 3 then
                initialChance = 95
            end

            if ZombRand(100) <= initialChance then
                local initOpt = SandboxVars and SandboxVars.InitialGas or 3
                if initOpt == 1 then
                    charge = ZombRandFloat(0.05, 0.20)
                elseif initOpt == 2 then
                    charge = ZombRandFloat(0.05, 0.30)
                elseif initOpt == 4 then
                    charge = ZombRandFloat(0.25, 0.85)
                elseif initOpt == 5 then
                    charge = ZombRandFloat(0.45, 1.0)
                elseif initOpt and initOpt >= 6 then
                    charge = 1.0
                else
                    charge = ZombRandFloat(0.12, 0.55)
                end
            else
                charge = 0.0
            end
        end
        GolfCart.setItemUsesFloat(batItem, charge)
    end

    if vehicle then
        GolfCart.syncBatteryToGasTank(vehicle)
    end
end

-- Replaces vanilla Vehicles.Update.Battery so the cart drains its battery while driving
-- instead of recharging it like a gas-car alternator.
function GolfCart.Update.Battery(vehicle, part, elapsedMinutes)
    if not vehicle or not part then
        return
    end

    local dt = tonumber(elapsedMinutes) or 0.0
    local batItem = part:getInventoryItem()
    if not batItem then
        if vehicle:isEngineRunning() then
            shutOffVehicle(vehicle)
        end
        GolfCart.syncBatteryToGasTank(vehicle)
        return
    end

    local charge = GolfCart.getItemUsesFloat(batItem)
    if dt > 0.0 and vehicle:isEngineRunning() then
        if charge <= 0.0001 then
            GolfCart.setItemUsesFloat(batItem, 0.0)
            shutOffVehicle(vehicle)
            GolfCart.syncBatteryToGasTank(vehicle)
            return
        end

        local rawSpeed = (type(vehicle.getCurrentSpeedKmHour) == "function" and vehicle:getCurrentSpeedKmHour()) or 0.0
        local speedKmH = math.abs(tonumber(rawSpeed) or 0.0)
        local gasMult = 1.0
        if SandboxVars and SandboxVars.CarGasConsumption then
            gasMult = tonumber(SandboxVars.CarGasConsumption) or 1.0
        end

        local drain
        if speedKmH < 1.5 then
            local headlightsOn = type(vehicle.getHeadlightsOn) == "function" and vehicle:getHeadlightsOn()
            drain = headlightsOn and 0.00048 or 0.00012
            GolfCart.syncElectricEngine(vehicle, GolfCart.IDLE_LOUDNESS)
        else
            drain = 0.00088 + (speedKmH * 0.000168)
            GolfCart.syncElectricEngine(vehicle, GolfCart.DRIVE_LOUDNESS)
        end

        local newCharge = math.max(0.0, charge - (drain * dt * gasMult))
        GolfCart.setItemUsesFloat(batItem, newCharge)

        if type(vehicle.transmitPartUsedDelta) == "function" and VehicleUtils and VehicleUtils.compareFloats and VehicleUtils.compareFloats(charge, newCharge, 2) then
            vehicle:transmitPartUsedDelta(part)
        end

        if newCharge <= 0.0001 then
            shutOffVehicle(vehicle)
        end
    end

    GolfCart.syncBatteryToGasTank(vehicle)
end

function GolfCart.Create.BatteryPack(vehicle, part)
    if part then
        if not part:getInventoryItem() and VehicleUtils and VehicleUtils.createPartInventoryItem then
            VehicleUtils.createPartInventoryItem(part)
        end
        part:setCondition(100)
    end
    if vehicle then
        GolfCart.syncBatteryToGasTank(vehicle)
        GolfCart.syncElectricEngine(vehicle, GolfCart.DRIVE_LOUDNESS)
    end
end

function GolfCart.Update.BatteryPack(vehicle, part, elapsedMinutes)
    GolfCart.syncBatteryToGasTank(vehicle)
end

function GolfCartServer.applyRecharge(playerObj, vehicle, mode, args)
    if not playerObj or not GolfCart.isGolfCart(vehicle) then
        return false, 0
    end

    local batPart, cartBatItem, currentCharge = GolfCart.getChargeInfo(vehicle)
    if vehicle:isEngineRunning() then
        return false, math.floor(currentCharge * 100 + 0.5)
    end
    if not batPart or not cartBatItem then
        return false, 0
    end

    local missing = math.max(0.0, 1.0 - currentCharge)
    if missing <= 0.005 then
        return false, 100
    end

    local playerSq = playerObj:getSquare()
    local vehSq = vehicle:getSquare()
    if not playerSq or not vehSq or playerSq:getZ() ~= vehSq:getZ() then
        return false, math.floor(currentCharge * 100 + 0.5)
    end
    local dx = playerSq:getX() - vehSq:getX()
    local dy = playerSq:getY() - vehSq:getY()
    if (dx * dx + dy * dy) > 25 then
        return false, math.floor(currentCharge * 100 + 0.5)
    end

    local addedCharge = 0.0

    if mode == "generator" then
        local gen = nil
        local cell = getCell and getCell() or nil
        if cell and args and tonumber(args.genX) and tonumber(args.genY) and tonumber(args.genZ) then
            local genX = tonumber(args.genX)
            local genY = tonumber(args.genY)
            local genZ = tonumber(args.genZ)
            local gx = genX - vehSq:getX()
            local gy = genY - vehSq:getY()
            local maxR = GolfCart.GENERATOR_SEARCH_RADIUS
            if genZ == vehSq:getZ() and (gx * gx + gy * gy) <= (maxR * maxR) then
                local sq = cell:getGridSquare(genX, genY, genZ)
                if sq and type(sq.getGenerator) == "function" then
                    gen = sq:getGenerator()
                end
            end
        end
        if not gen then
            gen = GolfCart.findNearbyActiveGenerator(vehicle)
        end
        if not gen or not gen:isActivated() then
            return false, math.floor(currentCharge * 100 + 0.5)
        end

        local genFuel = tonumber(gen:getFuel()) or 0.0
        if genFuel <= 0.05 then
            return false, math.floor(currentCharge * 100 + 0.5)
        end

        local fuelUsed = math.min(genFuel, missing * GolfCart.GENERATOR_FUEL_FOR_FULL_CHARGE)
        addedCharge = fuelUsed / GolfCart.GENERATOR_FUEL_FOR_FULL_CHARGE

        gen:setFuel(math.max(0.0, genFuel - fuelUsed))
        if gen.sync then
            gen:sync()
        end

    elseif mode == "battery" then
        local inv = playerObj:getInventory()
        local donorItem = inv and GolfCart.findItemByIdRecursive(inv, args and args.itemId or nil) or nil
        if not donorItem or not GolfCart.isCarBatteryItem(donorItem) then
            donorItem = GolfCart.findUsableCarBattery(playerObj)
        end
        if not donorItem then
            return false, math.floor(currentCharge * 100 + 0.5)
        end

        local availableUses = GolfCart.getItemUsesFloat(donorItem)
        if availableUses <= 0.01 then
            return false, math.floor(currentCharge * 100 + 0.5)
        end

        local maxAdded = availableUses * GolfCart.DONOR_BATTERY_EFFICIENCY
        addedCharge = math.min(missing, maxAdded)
        local usedFromDonor = addedCharge / GolfCart.DONOR_BATTERY_EFFICIENCY
        local remainingUses = math.max(0.0, availableUses - usedFromDonor)

        GolfCart.setItemUsesFloat(donorItem, remainingUses)
        local cont = donorItem.getContainer and donorItem:getContainer() or nil
        if cont and type(cont.setDrawDirty) == "function" then
            cont:setDrawDirty(true)
        end
        if type(sendItemStats) == "function" then
            sendItemStats(donorItem)
        end
    else
        return false, math.floor(currentCharge * 100 + 0.5)
    end

    if addedCharge <= 0.001 then
        return false, math.floor(currentCharge * 100 + 0.5)
    end

    local newCharge = math.min(1.0, currentCharge + addedCharge)
    GolfCart.setItemUsesFloat(cartBatItem, newCharge)
    if vehicle.transmitPartUsedDelta then
        vehicle:transmitPartUsedDelta(batPart)
    end
    GolfCart.syncBatteryToGasTank(vehicle)
    local gasPart = vehicle:getPartById("GasTank")
    if gasPart and vehicle.transmitPartModData then
        vehicle:transmitPartModData(gasPart)
    end

    return true, math.floor(newCharge * 100 + 0.5)
end

local function onClientCommand(module, command, playerObj, args)
    if module ~= GolfCart.COMMAND_MODULE then
        return
    end
    if command == "recharge" and type(args) == "table" and args.vehicleId then
        local vehicle = getVehicleById and getVehicleById(args.vehicleId) or nil
        if vehicle then
            GolfCartServer.applyRecharge(playerObj, vehicle, args.mode, args)
        end
    end
end

if Events and Events.OnClientCommand then
    Events.OnClientCommand.Add(onClientCommand)
end

return GolfCartServer
