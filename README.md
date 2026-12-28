# Golf Cart (`GolfCartB42`)

Project Zomboid Build 42 mod adding a quiet, open-air 2-seater electric golf cart (`Base.GolfCart`) with procedural 3D meshes, textures, and custom Ogg Vorbis electric motor audio.

## Problem & Purpose

Vanilla Project Zomboid offers only combustion vehicles that draw large hordes and cannot be topped up off a generator. `GolfCartB42` introduces a quiet, generator- and battery-rechargeable utility cart with non-destructive spawn integration and fully scripted Python asset generation.

## Architecture / Stack

- **Runtime:** Project Zomboid Build 42 (Lua / Kahlua2, XML AnimSets, FBX meshes, Ogg Vorbis SFX, PNG textures)
- **Asset Pipeline:** Python 3 scripts in `tools/` (`build_golfcart_assets.py`, `build_golfcart_sounds.py`)
- **Features:**
  - **Custom 3D Golf Cart**: Open sides with no doors or side windows (fast enter/exit, shooting out works, zombies can reach in), 4 paint colors, raised canopy, and custom electric motor sound.
  - **Tuning**: Lightweight (`mass = 420`), snappy electric acceleration (`engineForce = 2400`), low top speed (`maxSpeed = 8.0`), and good off-road grip (`offRoadEfficiency = 1.35`).
  - **Rear Cargo Rack**: 30 weight capacity, accessed from behind. Visually fills up in 4 stages (empty, light, medium, full) as you load items.
  - **Recharging**: Right-click the cart or press `V` near it to recharge at the hood area:
    - **Generator**: Uses fuel from a running generator within 10 tiles and tops up both the drive pack and 12V battery.
    - **Car Battery**: Drains charge from a car battery in your inventory (a full battery restores up to 40% of the cart's pack). In singleplayer, both meters update live while recharging.
  - **Spawns**: Dedicated cart-row spawns at both the Riverside (West Maple) and Louisville Country Clubs, plus occasional spawns across residential neighborhoods, parks/ranger stations, farms, trailer parks, airport service, junkyards, and general parking lots. Won't overwrite spawn edits made by other mods.
- **Compatibility:** All hooks (`ISEnterVehicle`, `ISExitVehicle`, `ISSwitchVehicleSeat`, `ISInventoryTransferAction`, `ISVehicleMenu`, `ISButtonPrompt`) are guarded against double-hooking, pass through original return values, and only affect `Base.GolfCart`. AnimSet nodes are gated on `GolfCart*` variables.

## Quickstart

### Install the Mod
1. Copy the repository folder into your Project Zomboid Build 42 mods directory (`~/Zomboid/mods/golfcartpz` on Linux/SteamOS or `%USERPROFILE%\Zomboid\mods\golfcartpz` on Windows).
2. Enable **Golf Cart** (`GolfCartB42`) in the **Mods** menu.

### Regenerate Assets (Optional)
```bash
python3 tools/build_golfcart_assets.py
python3 tools/build_golfcart_sounds.py
```
- `build_golfcart_assets.py` builds the body, wheel, cargo stage meshes, and textures.
- `build_golfcart_sounds.py` builds the Ogg Vorbis motor and ignition sounds.

## Usage / Output

Find carts spawned at the Riverside (West Maple) and Louisville Country Clubs or in residential/park/service lots, and recharge them at the hood using a nearby running generator or a car battery.

With `-debug` enabled:
- Right-click the ground → `[Debug] Spawn Golf Cart`
- Chat/admin command: `/addvehicle Base.GolfCart`
- Lua console: `GolfCart.debugSpawn()`
