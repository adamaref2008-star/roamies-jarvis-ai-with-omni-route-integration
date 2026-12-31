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
3. **1.18 Exoskeleton, liquid metal, world**: a giant frame that builds itself round the suit, liquid-metal suit-up and repair for nano suits, lifting and carrying blocks and creatures, block scan readout, building preview, reactor rings and vents, helmet that opens in stages.
4. **1.19 Suit experience and combat**: experience per suit, roles, charged and aerial punches, counter, blade combos, throws, ultimates.
5. **1.20 Assistant drone and reactor**: companion drone working alongside the Guard, its upgrades, overload, emergency power, stabilisers.
6. **1.21 Customising**: colours, lights, visor, trail and thruster effects, materials, mixed pieces, saved loadouts.
7. **1.22 Enemies and bosses**: factions built on the drone, sentinel and walker; bosses with phases and weaknesses.
8. **1.23 Missions and events**: optional events, mission screen, space missions through Ad Astra when it is installed.
9. **2.0 Headquarters**: suit bays, repair, core making, hologram displays, drone docks, teleport pads, control computer; then a balance and multiplayer pass over everything.
