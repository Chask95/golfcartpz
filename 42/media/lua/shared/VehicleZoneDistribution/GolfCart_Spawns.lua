-- GolfCart_Spawns.lua
-- Adds Base.GolfCart to VehicleZoneDistribution and tags country club cart rows
-- without modifying map files or overwriting other mods.

pcall(require, "VehicleZoneDefinition")

local SPAWN_CHANCES = {
    -- Real Build 42 map zones (fun starter-vehicle odds)
    parkingstall   = 3,
    medium         = 3,
    middleClass    = 3,
    professional   = 3,
    junkyard       = 3,
    good           = 6,
    farm           = 6,
    trailerpark    = 10,
    ranger         = 12,
    airportservice = 12,
    -- Optional zones defined by some modded maps
    countryclub    = 25,
    golf           = 25,
    park           = 15,
}

-- Exact vanilla unnamed ParkingStall coordinates along the clubhouse cart rows
local COUNTRY_CLUB_CART_STALLS = {
    -- Riverside (West Maple) Country Club
    { 5720, 6424 },
    { 5734, 6395 },
    { 5735, 6582 },
    { 5738, 6582 },
    { 5741, 6582 },
    { 5744, 6582 },
    { 5747, 6582 },
    { 5750, 6582 },
    { 5753, 6582 },
    { 5756, 6582 },
    { 5957, 6525 },
    -- Louisville Country Club
    { 13046, 2185 },
    { 13053, 2185 },
    { 13060, 2185 },
    { 13067, 2185 },
    { 13074, 2185 },
    { 13081, 2185 },
    { 13002, 2265 },
}

local function registerGolfCartSpawns()
    if type(VehicleZoneDistribution) ~= "table" then
        return
    end

    if VehicleZoneDistribution.golfcart == nil then
        VehicleZoneDistribution.golfcart = {
            vehicles = {
                ["Base.GolfCart"] = { index = -1, spawnChance = 100 },
            },
            spawnRate = 25,
            chanceToSpawnNormal = 0,
            chanceToSpawnSpecial = 0,
            chanceToPartDamage = 20,
            baseVehicleQuality = 0.70,
        }
    end

    for zoneName, chance in pairs(SPAWN_CHANCES) do
        local zone = VehicleZoneDistribution[zoneName]
        if type(zone) == "table" and type(zone.vehicles) == "table" then
            if zone.vehicles["Base.GolfCart"] == nil then
                zone.vehicles["Base.GolfCart"] = {
                    index = -1,
                    spawnChance = chance,
                }
            end
        end
    end
end

local function tagCountryClubCartRows()
    local world = getWorld and getWorld() or nil
    local metaGrid = (world and type(world.getMetaGrid) == "function") and world:getMetaGrid() or nil
    if not metaGrid or type(metaGrid.getVehicleZoneAt) ~= "function" then
        return
    end

    for _, pos in ipairs(COUNTRY_CLUB_CART_STALLS) do
        local vz = metaGrid:getVehicleZoneAt(pos[1], pos[2], 0)
        if vz and vz:getType() == "ParkingStall" and vz:getName() == "" then
            vz:setName("golfcart")
            if type(vz.setOriginalName) == "function" then
                vz:setOriginalName("golfcart")
            end
        end
    end
end

registerGolfCartSpawns()

if Events and Events.OnGameBoot then
    Events.OnGameBoot.Add(registerGolfCartSpawns)
end
if Events and Events.OnInitGlobalModData then
    Events.OnInitGlobalModData.Add(registerGolfCartSpawns)
end
if Events and Events.OnLoadedMapZones then
    Events.OnLoadedMapZones.Add(tagCountryClubCartRows)
end
