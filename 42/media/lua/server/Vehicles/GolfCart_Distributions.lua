-- GolfCart_Distributions.lua
-- Golf-themed loot tables for Base.GolfCart seats and rear cargo rack.

require "Vehicles/VehicleDistributions"

if type(VehicleDistributions) ~= "table" or type(VehicleDistributions[1]) ~= "table" then
    return
end

VehicleDistributions.GolfCartRack = {
    rolls = 3,
    items = {
        "Bag_GolfBag", 50,
        "Bag_GolfBag", 20,
        "Golfclub", 25,
        "Golfclub", 10,
        "GolfBall", 40,
        "GolfBall", 20,
        "GolfTee", 25,
        "GolfTee", 10,
        "Cooler_Beer", 10,
        "Cooler_Soda", 10,
        "WaterBottle", 12,
        "BeerCan", 10,
        "Pop", 10,
        "DishCloth", 10,
        "Hat_BaseballCap_WestMapleCountryClub", 8,
        "Hat_Visor_WhiteTINT", 6,
        "Hat_GolfHatTINT", 4,
        "Gloves_LeatherGloves", 6,
        "HandTorch", 4,
    },
}

VehicleDistributions.GolfCartSeatFront = {
    rolls = 2,
    items = {
        "GolfBall", 40,
        "GolfBall", 15,
        "GolfTee", 25,
        "GolfTee", 10,
        "Golfclub", 12,
        "Clipboard", 10,
        "Pencil", 12,
        "Pen", 8,
        "Hat_BaseballCap_WestMapleCountryClub", 10,
        "Hat_Visor_WhiteTINT", 10,
        "Hat_VisorBlack", 5,
        "Hat_VisorRed", 5,
        "Hat_GolfHat", 3,
        "Hat_GolfHatTINT", 5,
        "Glasses_Sun", 8,
        "Gloves_LeatherGloves", 8,
        "Magazine_Golf", 10,
        "Book_Golf", 4,
        "Paperback_Golf", 8,
        "WaterBottle", 10,
        "BeerCan", 8,
        "Pop", 8,
        "Flask", 2,
        "BottleOpener", 6,
        "Cigar", 3,
        "Lighter", 5,
        "Matches", 5,
        "HandTorch", 4,
    },
}

VehicleDistributions.GolfCartDriverSeat = {
    rolls = 1,
    items = {
        "GolfBall", 25,
        "GolfTee", 15,
        "Clipboard", 6,
        "Pencil", 8,
        "Glasses_Sun", 6,
        "Hat_BaseballCap_WestMapleCountryClub", 6,
        "Hat_Visor_WhiteTINT", 6,
        "WaterBottle", 6,
        "Magazine_Golf", 6,
        "Lighter", 4,
    },
}

VehicleDistributions.GolfCart = {
    TruckBed = VehicleDistributions.GolfCartRack,
    SeatFrontRight = VehicleDistributions.GolfCartSeatFront,
    SeatFrontLeft = VehicleDistributions.GolfCartDriverSeat,
}

if VehicleDistributions[1]["GolfCart"] == nil then
    VehicleDistributions[1]["GolfCart"] = {
        Normal = VehicleDistributions.GolfCart,
    }
end
