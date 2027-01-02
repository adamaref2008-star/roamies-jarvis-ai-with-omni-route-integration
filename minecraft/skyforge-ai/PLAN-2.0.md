# Skyforge 2.0: audit and plan

## How the mod is put together
- **Base (0.9.0)**: suits, cores, power, weapons, hangar, workshop, drone/sentinel/walker enemies, Ad Astra. About 9,400 lines. Never edited; the add-on hooks into it.
- **Add-on (this folder)**: about 19,000 lines and 48 hooks. `merge.py` joins both into one jar.
- **Server decides, clients draw.** `PowerSystem.tick` runs each suited player. `StatusPayload` tells the wearer, `PosePayload` tells everyone nearby. Our own messages go through `Note`.
- **Saved data**: energy and hangar on the player; paint, modules, level and core on the item. New fields only get added, so old worlds keep loading.
- **Animation**: one Player Animator layer (`Clips`), driven by `Flight`, plus `Motion` for arms. New moves go in there, never in a second controller.

## Already there, so extended and not rebuilt
Visor display with radar, lock-on, heat, ice and warnings. Worn textures at 30% and 65% damage. Overheating. Core poisoning. Suit levels from upgrade kits. Ground slam, wrist blades, grapple cable, dash power. Guard. Hostile drone, sentinel and walker. Plate-by-plate and nano suit-up. Hover, cruise, boost, turn, brake, reverse and two landings. Picture-made suits.

## Clashes, and how they are settled
| Asked now | Asked or true before | Decision |
|---|---|---|
| Articulated fingers | "Make the suits not have fingers" | No fingers. Wrists and forearm housings move instead. |
| Suits like a film character | Original designs only | Original shapes and names. |
| Many new effects | Mid-range laptop, Photon shaders | A quality setting; every effect drawn through `Flames`/`Fade` so packs show it right. |
| New keys | Most letters are taken | New actions share existing keys, or can be rebound. |

## Stages (each one is a finished, tested release)
1. **1.16 Damage and display**: sparks, smoke, flicker, cracked glass, display interference, thruster cut-outs, field repair, repair bay, incoming-shot warning, per-piece condition, display colours per suit, display settings, effect quality.
2. **1.17 Shapes, arms and the sound barrier** (first half of the "Visual Evolution" list): four suit shapes with their own plates and strengths, adaptive shape, Strider Arms, supersonic flight with cone and boom, dive pose.
3. **1.18 Goliath Frame and liquid metal**: a giant frame with its own skeleton that builds itself round the suit, heavy blows, ground slam, lifting and throwing; liquid-metal suit-up, folding, weapon changes, self-repair and emergency plating.
3b. **1.18.x World and machinery**: scan readout for blocks, machines and creatures, holographic building preview, portable workbench, opening doors and using machines with the arms; stealth and overdrive shapes; arm stances (guard, build, flight); more adaptive reasons (heat, water, space, shots on their way); rolls and flips; reactor rings, vents and staged helmets on every suit; speed and damage in flight.
4. **1.19 Wings, shapes, arms, nanites and the sky menu** (done): four kinds of wing, stealth and overdrive, 2 to 8 back arms with behaviours, one Suit menu for all of it, new blaster and nano building, the planet screen at the top of the sky.
5. **1.20 Blasters** (done): stages 1 to 4 of the "Weapon Engineering" document. Six arm blasters that unfold from the forearm (`arms/Guns`, `motion/Arsenal`, `motion/Guts`, `motion/Volley`), one state for each player's gun, charge, heat, vents, recoil, looking it over, damage flicker.
6. **1.21 Transforming weapons** (done): blaster to cannon and to energy blade, dual and floating blasters, missile and shoulder launchers that unfold (weapon stages 5 and 6).
7. **Blades and combat** (done in 1.23): sword, dual blades, sword and shield, combos, spin and jump strikes, counter (weapon stage 7; `arms/Combo`, `arms/Blades`).
8. **1.23 Weapon workshop** (done): swappable barrel, chamber, cooling, muzzle, core and aiming with a preview, core moods, marker and guided shots, arc, graviton and split shots, energy bow (weapon stages 8 and 9; `arms/Parts`, `arms/Aim`, `view/Sight`). Left out so far: energy disc, nano swarm, dodge.
9. **1.24 Reading the world**: scan readout for blocks, machines and creatures, hologram of a building before it is built, portable workbench.
10. **1.25 Living machinery**: staged helmets, reactor rings, floating plates, reactive shields, adaptive reasons (heat, water, space, shots), rolls and flips, experience per suit.
11. **1.26 Drones, reactor and customising**: companion drones, overload, emergency power, colours, lights, trails, saved loadouts.
12. **1.27 Titan, vehicle, enemies, bosses and missions**.
13. **2.0 Headquarters**, then a balance and multiplayer pass over everything.

The "Ultimate Armour Evolution" document stops at the heading of phase 21, so phases after 20 are not planned here.

## What the "Advanced Armour Evolution" document builds on

| System asked for | Already there and reused | New |
| --- | --- | --- |
| 1 Spider arms | `gear/Stance`, `motion/Strider` (1.17) | arm stances, holding things |
| 2 Shapes | `gear/Stance`, `motion/Kit` (1.17) | stealth, overdrive |
| 3 Nanotechnology | `motion/Loom`, `care/Care` | `motion/Liquid`, faster repair, plating (1.18) |
| 4 Supersonic flight | `motion/Flight`, `motion/Sonic` (1.17), `motion/Crash`, `Care.fault` | rolls, flips |
| 5 Exoskeleton | `motion/Mech` | `gear/Goliath`, `motion/GoliathLook` (1.18) |
| 6 Adaptive armour | `gear/Stance` (1.17) | heat, water, space, shots |
| 7 World interaction | `motion/Scan`, `house/Schematic`, `house/Drafts` | lifting (1.18), readout, workbench |
| 8 Moving details | `motion/Mech`, `motion/Hurt` | rings, vents, helmet stages |
| 9 One animation system | Player Animator clips, then `mixin/LatePose` has the last word | nothing replaced |
| 10-11 Look, settings, network | `view/Look` (LOW to CINEMATIC), data components, `Forge.show` | new parts use the same |

Everything that changes the game is decided on the server. Suit shape, arms, frame and the block it holds are written on the chest piece, so they are saved and everyone sees them. No outside models are needed: the parts are drawn from code in each suit's own colours.
Fingers are left out on purpose; the frame has two-jawed grabs instead.

## Sending out a new version

From 1.18.1 the mod updates itself when the game starts (`Updater.java`). After building and testing a version:
`python3 publish.py patch build/full/skyforge-<version>.jar "what's new" "..."`, then commit and push `update/`.
It ships only our own files; the player's own copy supplies the rest. It stops if a file of the original Skyforge or another mod's jar would have to go out.
Keep the 1.18.1 jar's `update/base.json`: every later version is built on it.
