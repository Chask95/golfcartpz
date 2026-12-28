-- GolfCart_Menu.lua
-- Adds recharge options to the vehicle context/radial menus and debug spawn helper.

require "Vehicles/ISUI/ISVehicleMenu"
pcall(require, "Vehicles/ISUI/ISVehicleDashboard")
pcall(require, "ISUI/ISButtonPrompt")
require "GolfCart/GolfCart_Shared"
require "GolfCart/ISRechargeGolfCart"

local function queueRechargeAction(playerObj, vehicle, mode, sourceObj)
    if not playerObj or not GolfCart.isGolfCart(vehicle) then
        return
    end
    local batPart = vehicle:getPartById("Battery")
    if not batPart or not batPart:getInventoryItem() then
        return
    end

    if ISPathFindAction and ISPathFindAction.pathToVehicleArea then
        ISTimedActionQueue.add(ISPathFindAction:pathToVehicleArea(playerObj, vehicle, "Engine"))
    end
    ISTimedActionQueue.add(ISRechargeGolfCart:new(playerObj, vehicle, batPart, mode, sourceObj))
end

local function makeTooltip(text)
    local tooltip = ISWorldObjectContextMenu.addToolTip()
    tooltip.description = text
    return tooltip
end

if ISVehicleMenu and ISVehicleMenu.FillMenuOutsideVehicle and not ISVehicleMenu._golfCartFillMenuHooked then
    ISVehicleMenu._golfCartFillMenuHooked = true
    local originalFillMenuOutsideVehicle = ISVehicleMenu.FillMenuOutsideVehicle

    function ISVehicleMenu.FillMenuOutsideVehicle(player, context, vehicle, test)
        local result = originalFillMenuOutsideVehicle(player, context, vehicle, test)
        if test or not context or not GolfCart.isGolfCart(vehicle) then
            return result
        end

        local playerObj = getSpecificPlayer(player)
        if not playerObj then
            return result
        end

        local _, cartBatItem, ratio = GolfCart.getChargeInfo(vehicle)
        local chargePct = math.floor(ratio * 100 + 0.5)
        local isMissingBattery = (cartBatItem == nil)
        local isFull = (not isMissingBattery) and ((1.0 - ratio) <= 0.005)
        local isRunning = vehicle:isEngineRunning()

        local parentOption = context:addOption(getText("IGUI_GolfCart_ChargeMenu", tostring(chargePct)), vehicle, nil)
        local subMenu = ISContextMenu:getNew(context)
        context:addSubMenu(parentOption, subMenu)

        local nearbyGen = GolfCart.findNearbyActiveGenerator(vehicle)
        local genOpt = subMenu:addOption(
            getText("IGUI_GolfCart_RechargeGenerator"),
            playerObj,
            queueRechargeAction,
            vehicle,
            "generator",
            nearbyGen
        )

        if isMissingBattery then
            genOpt.notAvailable = true
            genOpt.toolTip = makeTooltip(getText("IGUI_GolfCart_NoInstalledBattery"))
        elseif isFull then
            genOpt.notAvailable = true
            genOpt.toolTip = makeTooltip(getText("IGUI_GolfCart_AlreadyFull"))
        elseif isRunning then
            genOpt.notAvailable = true
            genOpt.toolTip = makeTooltip(getText("IGUI_GolfCart_TurnOffFirst"))
        elseif not nearbyGen then
            genOpt.notAvailable = true
            genOpt.toolTip = makeTooltip(getText("IGUI_GolfCart_NoGenerator", tostring(GolfCart.GENERATOR_SEARCH_RADIUS)))
        else
            genOpt.toolTip = makeTooltip(getText("IGUI_GolfCart_GeneratorTooltip"))
        end

        local carBattery = GolfCart.findUsableCarBattery(playerObj)
        local batOpt = subMenu:addOption(
            getText("IGUI_GolfCart_RechargeBattery"),
            playerObj,
            queueRechargeAction,
            vehicle,
            "battery",
            carBattery
        )

        if isMissingBattery then
            batOpt.notAvailable = true
            batOpt.toolTip = makeTooltip(getText("IGUI_GolfCart_NoInstalledBattery"))
        elseif isFull then
            batOpt.notAvailable = true
            batOpt.toolTip = makeTooltip(getText("IGUI_GolfCart_AlreadyFull"))
        elseif isRunning then
            batOpt.notAvailable = true
            batOpt.toolTip = makeTooltip(getText("IGUI_GolfCart_TurnOffFirst"))
        elseif not carBattery then
            batOpt.notAvailable = true
            batOpt.toolTip = makeTooltip(getText("IGUI_GolfCart_NoCarBattery"))
        else
            local batPct = math.floor(GolfCart.getItemUsesFloat(carBattery) * 100 + 0.5)
            batOpt.toolTip = makeTooltip(getText("IGUI_GolfCart_BatteryTooltip", carBattery:getDisplayName(), tostring(batPct)))
        end

        return result
    end
end

if ISVehicleMenu and ISVehicleMenu.showRadialMenuOutside and not ISVehicleMenu._golfCartRadialHooked then
    ISVehicleMenu._golfCartRadialHooked = true
    local originalShowRadialMenuOutside = ISVehicleMenu.showRadialMenuOutside

    function ISVehicleMenu.showRadialMenuOutside(playerObj)
        local result = originalShowRadialMenuOutside(playerObj)
        if not playerObj or playerObj:getVehicle() then
            return result
        end

        local vehicle = ISVehicleMenu.getVehicleToInteractWith(playerObj)
        if not GolfCart.isGolfCart(vehicle) then
            return result
        end

        local menu = getPlayerRadialMenu(playerObj:getPlayerNum())
        if not menu or not menu:isReallyVisible() then
            return result
        end

        local needsCharge, _, ratio = GolfCart.needsCharge(vehicle)
        if not needsCharge or vehicle:isEngineRunning() then
            return result
        end

        local chargePct = math.floor(ratio * 100 + 0.5)
        local icon = getTexture("media/ui/vehicles/vehicle_battery.png") or getTexture("Item_CarBattery")

        local nearbyGen = GolfCart.findNearbyActiveGenerator(vehicle)
        if nearbyGen then
            menu:addSlice(
                getText("IGUI_GolfCart_RadialRecharge", tostring(chargePct)),
                icon,
                queueRechargeAction,
                playerObj,
                vehicle,
                "generator",
                nearbyGen
            )
            return result
        end

        local carBattery = GolfCart.findUsableCarBattery(playerObj)
        if carBattery then
            menu:addSlice(
                getText("IGUI_GolfCart_RadialRecharge", tostring(chargePct)),
                icon,
                queueRechargeAction,
                playerObj,
                vehicle,
                "battery",
                carBattery
            )
        end

        return result
    end
end

local function teleportToNearestGolfCart(playerObj)
    if not playerObj then
        return
    end
    local cell = getCell and getCell() or nil
    local vehicles = (cell and type(cell.getVehicles) == "function") and cell:getVehicles() or nil
    if not vehicles then
        return
    end

    local px, py = playerObj:getX(), playerObj:getY()
    local curVeh = playerObj:getVehicle()
    local bestVeh = nil
    local bestDistSq = math.huge
    local totalVehicles = 0
    local cartCount = 0

    local function considerVehicle(v)
        totalVehicles = totalVehicles + 1
        if GolfCart.isGolfCart(v) then
            cartCount = cartCount + 1
            if v ~= curVeh then
                local dx = v:getX() - px
                local dy = v:getY() - py
                local d2 = dx * dx + dy * dy
                if d2 < bestDistSq then
                    bestDistSq = d2
                    bestVeh = v
                end
            end
        end
    end

    -- IsoCell:getVehicles() returns a java.util.Set (use iterator, not :get(i)).
    if type(vehicles.iterator) == "function" then
        local it = vehicles:iterator()
        while it and it:hasNext() do
            considerVehicle(it:next())
        end
    elseif type(vehicles.size) == "function" and type(vehicles.get) == "function" then
        for i = 0, vehicles:size() - 1 do
            considerVehicle(vehicles:get(i))
        end
    end

    if not bestVeh then
        local msg = "No Golf Cart in loaded area (" .. tostring(totalVehicles) .. " vehicles loaded)."
        if HaloTextHelper and HaloTextHelper.addBadText then
            HaloTextHelper.addBadText(playerObj, msg)
        elseif playerObj.Say then
            playerObj:Say(msg)
        end
        return
    end

    if curVeh and type(curVeh.exit) == "function" then
        curVeh:exit(playerObj)
    end

    local areaCenter = type(bestVeh.getAreaCenter) == "function" and bestVeh:getAreaCenter("SeatFrontLeft") or nil
    local tx = bestVeh:getX() + 1.5
    local ty = bestVeh:getY()
    if areaCenter then
        tx = (type(areaCenter.getX) == "function" and areaCenter:getX()) or areaCenter.x or tx
        ty = (type(areaCenter.getY) == "function" and areaCenter:getY()) or areaCenter.y or ty
    end
    local tz = bestVeh:getZ() or 0
    playerObj:teleportTo(tx, ty, tz)

    local dist = math.floor(math.sqrt(bestDistSq) + 0.5)
    local msg = "Teleported to Golf Cart (" .. tostring(dist) .. " tiles; " .. tostring(cartCount) .. " loaded)."
    if HaloTextHelper and HaloTextHelper.addTextWithArrow then
        HaloTextHelper.addTextWithArrow(playerObj, msg, true, HaloTextHelper.getColorGreen())
    elseif playerObj.Say then
        playerObj:Say(msg)
    end
end

local function onFillWorldObjectContextMenu(player, context, worldobjects, test)
    if test or not context then
        return
    end
    local canDebugSpawn = (isDebugEnabled and isDebugEnabled()) or (isAdmin and isAdmin())
    if not canDebugSpawn then
        return
    end

    local square = nil
    if worldobjects and worldobjects[1] and worldobjects[1].getSquare then
        square = worldobjects[1]:getSquare()
    end
    if not square then
        local playerObj = getSpecificPlayer(player)
        square = playerObj and playerObj:getSquare() or nil
    end
    if not square then
        return
    end

    context:addOption(getText("IGUI_GolfCart_DebugSpawn"), square, function(targetSquare)
        if type(addVehicleDebug) == "function" then
            local vehicle = addVehicleDebug(GolfCart.SCRIPT_NAME, IsoDirections.S, nil, targetSquare)
            if vehicle then
                local playerObj = getSpecificPlayer(player)
                GolfCart.prepareReadyToDrive(vehicle, playerObj)
            end
        end
    end)

    context:addOption(getText("IGUI_GolfCart_DebugFindNearest"), getSpecificPlayer(player), teleportToNearestGolfCart)
end

if Events and Events.OnFillWorldObjectContextMenu then
    Events.OnFillWorldObjectContextMenu.Add(onFillWorldObjectContextMenu)
end

-- Prevent clicking the dashboard heater icon or keybind from crashing ISVehicleACUI
-- on heaterless open-air golf carts.
if ISVehicleMenu and ISVehicleMenu.onToggleHeater and not ISVehicleMenu._golfCartHeaterHooked then
    ISVehicleMenu._golfCartHeaterHooked = true
    local originalOnToggleHeater = ISVehicleMenu.onToggleHeater

    function ISVehicleMenu.onToggleHeater(playerObj)
        local vehicle = playerObj and playerObj:getVehicle() or nil
        if GolfCart.isGolfCart(vehicle) and not (type(vehicle.getHeater) == "function" and vehicle:getHeater()) then
            return
        end
        return originalOnToggleHeater(playerObj)
    end
end

if ISVehicleDashboard and ISVehicleDashboard.prerender and not ISVehicleDashboard._golfCartHooked then
    ISVehicleDashboard._golfCartHooked = true
    local originalDashPrerender = ISVehicleDashboard.prerender

    function ISVehicleDashboard:prerender()
        local result = originalDashPrerender(self)
        if self.heaterTex and self.vehicle then
            if GolfCart.isGolfCart(self.vehicle) and not self.vehicle:getPartById("Heater") then
                self.heaterTex:setVisible(false)
                self._golfCartHidHeater = true
            elseif self._golfCartHidHeater then
                self.heaterTex:setVisible(true)
                self._golfCartHidHeater = false
            end
        end
        return result
    end
end

-- Gamepad/Steam Deck interact prompt for doorless seats and hood.
if ISButtonPrompt and ISButtonPrompt.testInteractButtonAction and not ISButtonPrompt._golfCartHooked then
    ISButtonPrompt._golfCartHooked = true
    local originalTestInteractButtonAction = ISButtonPrompt.testInteractButtonAction

    function ISButtonPrompt:testInteractButtonAction(dir)
        local result = originalTestInteractButtonAction(self, dir)
        if self.aPrompt ~= nil then
            return result
        end

        local playerObj = getSpecificPlayer(self.player)
        local vehicle = playerObj and playerObj:getUseableVehicle() or nil
        if not GolfCart.isGolfCart(vehicle) then
            return result
        end

        local part = vehicle:getUseablePart(playerObj)
        if not part then
            return result
        end

        if part:getId() == "EngineDoor" and not part:getInventoryItem() then
            self:setButtonBindingPrompt(
                CharacterJoypadButtonBinding.Interact,
                getText("IGUI_OpenHood"),
                self.cmdOpenVehicleDoor,
                playerObj,
                part
            )
            return result
        end

        if not part:getDoor() then
            return result
        end

        local seatForDoor = -1
        for seat = 0, vehicle:getMaxPassengers() - 1 do
            if vehicle:getPassengerDoor(seat) == part then
                seatForDoor = seat
                break
            end
            if vehicle.getPassengerDoor2 and vehicle:getPassengerDoor2(seat) == part then
                seatForDoor = seat
                break
            end
        end

        if seatForDoor ~= -1 then
            self:setButtonBindingPrompt(
                CharacterJoypadButtonBinding.Interact,
                getText("IGUI_EnterVehicle"),
                self.cmdEnterVehicle,
                vehicle,
                seatForDoor
            )
        end

        return result
    end
end
