-- ISRechargeGolfCart.lua
-- Timed action to recharge Base.GolfCart from a running generator or a car battery.

require "TimedActions/ISBaseTimedAction"
require "GolfCart/GolfCart_Shared"

ISRechargeGolfCart = ISBaseTimedAction:derive("ISRechargeGolfCart")

local function markContainerDirty(item)
    if not item then
        return
    end
    local cont = item.getContainer and item:getContainer() or nil
    if cont and type(cont.setDrawDirty) == "function" then
        cont:setDrawDirty(true)
    end
end

function ISRechargeGolfCart:isValid()
    if not self.vehicle or not GolfCart.isGolfCart(self.vehicle) then
        return false
    end
    if self.vehicle:isEngineRunning() then
        return false
    end

    local batPart, cartBatItem, currentCharge = GolfCart.getChargeInfo(self.vehicle)
    if not batPart or not cartBatItem then
        return false
    end
    if not self.started and (1.0 - currentCharge) <= 0.005 then
        return false
    end

    if self.mode == "generator" then
        if not self.generator or not self.generator:isActivated() then
            return false
        end
        if not self.started and (tonumber(self.generator:getFuel()) or 0.0) <= 0.05 then
            return false
        end
        return true
    elseif self.mode == "battery" then
        if not self.batteryItem then
            return false
        end
        local inv = self.character:getInventory()
        if not inv or not inv:containsRecursive(self.batteryItem) then
            return false
        end
        if not self.started and GolfCart.getItemUsesFloat(self.batteryItem) <= 0.01 then
            return false
        end
        return true
    end

    return false
end

function ISRechargeGolfCart:waitToStart()
    self.character:faceThisObject(self.vehicle)
    return self.character:shouldBeTurning()
end

function ISRechargeGolfCart:start()
    self.started = true
    self:setActionAnim("VehicleWorkOnMid")
    self:setOverrideHandModels(nil, nil)

    local emitter = self.character:getEmitter()
    if emitter and type(emitter.playSound) == "function" then
        self.sound = emitter:playSound("GeneratorConnect")
    end

    -- Compute transfer bounds in SP so update() drains the source and fills the cart live.
    if not (isClient and isClient()) then
        local batPart, cartBatItem, currentCharge = GolfCart.getChargeInfo(self.vehicle)
        if batPart and cartBatItem then
            local missing = math.max(0.0, 1.0 - currentCharge)
            self.cartBatPart = batPart
            self.cartBatItem = cartBatItem
            self.startCharge = currentCharge
            self.targetCharge = currentCharge

            if self.mode == "battery" and self.batteryItem then
                local startUses = GolfCart.getItemUsesFloat(self.batteryItem)
                local added = math.min(missing, startUses * GolfCart.DONOR_BATTERY_EFFICIENCY)
                local usedFromDonor = added / GolfCart.DONOR_BATTERY_EFFICIENCY

                self.startBatUses = startUses
                self.targetBatUses = math.max(0.0, startUses - usedFromDonor)
                self.targetCharge = math.min(1.0, currentCharge + added)
            elseif self.mode == "generator" and self.generator then
                local startFuel = tonumber(self.generator:getFuel()) or 0.0
                local fuelUsed = math.min(startFuel, missing * GolfCart.GENERATOR_FUEL_FOR_FULL_CHARGE)
                local added = fuelUsed / GolfCart.GENERATOR_FUEL_FOR_FULL_CHARGE

                self.startGenFuel = startFuel
                self.targetGenFuel = math.max(0.0, startFuel - fuelUsed)
                self.targetCharge = math.min(1.0, currentCharge + added)
            end
        end
    end
end

function ISRechargeGolfCart:update()
    self.character:faceThisObject(self.vehicle)
    if Metabolics and Metabolics.LightWork then
        self.character:setMetabolicTarget(Metabolics.LightWork)
    end

    if self.targetCharge and self.startCharge then
        local p = math.max(0.0, math.min(1.0, self:getJobDelta()))
        if self.cartBatItem and self.targetCharge > self.startCharge then
            local val = self.startCharge + (self.targetCharge - self.startCharge) * p
            GolfCart.setItemUsesFloat(self.cartBatItem, val)
            GolfCart.syncBatteryToGasTank(self.vehicle)
        end
        if self.mode == "battery" and self.batteryItem and self.startBatUses and self.targetBatUses then
            local uses = self.startBatUses + (self.targetBatUses - self.startBatUses) * p
            GolfCart.setItemUsesFloat(self.batteryItem, uses)
            markContainerDirty(self.batteryItem)
        elseif self.mode == "generator" and self.generator and self.startGenFuel and self.targetGenFuel then
            local fuel = self.startGenFuel + (self.targetGenFuel - self.startGenFuel) * p
            self.generator:setFuel(math.max(0.0, fuel))
        end
    end
end

function ISRechargeGolfCart:stopSound()
    if self.sound and self.sound ~= 0 then
        local emitter = self.character:getEmitter()
        if emitter and type(emitter.stopOrTriggerSound) == "function" then
            emitter:stopOrTriggerSound(self.sound)
        end
        self.sound = nil
    end
end

function ISRechargeGolfCart:stop()
    self:stopSound()
    ISBaseTimedAction.stop(self)
end

function ISRechargeGolfCart:perform()
    self:stopSound()

    local payload = {
        vehicleId = self.vehicle:getId(),
        mode = self.mode,
    }

    if self.mode == "generator" and self.generator then
        local sq = self.generator:getSquare()
        if sq then
            payload.genX = sq:getX()
            payload.genY = sq:getY()
            payload.genZ = sq:getZ()
        end
    elseif self.mode == "battery" and self.batteryItem then
        payload.itemId = self.batteryItem:getID()
    end

    if isClient and isClient() then
        sendClientCommand(self.character, GolfCart.COMMAND_MODULE, "recharge", payload)
        ISBaseTimedAction.perform(self)
        return
    end

    local newPercent = nil

    if self.cartBatItem and self.targetCharge then
        GolfCart.setItemUsesFloat(self.cartBatItem, self.targetCharge)
        if self.cartBatPart and self.vehicle.transmitPartUsedDelta then
            self.vehicle:transmitPartUsedDelta(self.cartBatPart)
        end
        GolfCart.syncBatteryToGasTank(self.vehicle)

        if self.mode == "battery" and self.batteryItem and self.targetBatUses then
            GolfCart.setItemUsesFloat(self.batteryItem, self.targetBatUses)
            markContainerDirty(self.batteryItem)
            if type(sendItemStats) == "function" then
                sendItemStats(self.batteryItem)
            end
        elseif self.mode == "generator" and self.generator and self.targetGenFuel then
            self.generator:setFuel(math.max(0.0, self.targetGenFuel))
            if self.generator.sync then
                self.generator:sync()
            end
        end

        newPercent = math.floor(self.targetCharge * 100 + 0.5)
    end

    if newPercent then
        local msg = getText("IGUI_GolfCart_RechargedSay", tostring(newPercent))
        if HaloTextHelper and HaloTextHelper.addTextWithArrow then
            HaloTextHelper.addTextWithArrow(self.character, msg, true, HaloTextHelper.getColorGreen())
        elseif self.character.Say then
            self.character:Say(msg)
        end
    end

    ISBaseTimedAction.perform(self)
end

function ISRechargeGolfCart:new(character, vehicle, part, mode, sourceObj)
    local o = ISBaseTimedAction.new(self, character)
    o.vehicle = vehicle
    o.part = part
    o.mode = mode
    o.started = false
    o.stopOnWalk = true
    o.stopOnRun = true
    o.sound = nil

    if mode == "generator" then
        o.generator = sourceObj
    elseif mode == "battery" then
        o.batteryItem = sourceObj
    end

    local _, _, currentCharge = GolfCart.getChargeInfo(vehicle)
    local missingRatio = math.max(0.15, math.min(1.0, 1.0 - currentCharge))

    o.maxTime = math.floor(120 + (240 * missingRatio))
    if character:isTimedActionInstant() then
        o.maxTime = 1
    end

    return o
end

return ISRechargeGolfCart
