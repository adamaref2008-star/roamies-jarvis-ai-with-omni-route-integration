"""Skyforge's own jar + our classes, item models, icons and names = one mod."""
import io, json, os, re, sys, zipfile
from PIL import Image

stock, ours, out, version = sys.argv[1:]
SLOTS = 40
PIECES = {"helmet": "Helmet", "chestplate": "Chestplate", "leggings": "Leggings", "boots": "Boots"}
LAYERS = ("primary", "secondary", "dark", "glow")
A = "assets/skyforge/"


def png(img):
    b = io.BytesIO(); img.save(b, "PNG"); return b.getvalue()


def masks(img):
    """Split a stock icon into its four paints, each in grey, so the game can tint them."""
    img = img.convert("RGBA")
    seen = {}
    for p in img.getdata():
        if p[3]:
            seen[p[:3]] = seen.get(p[:3], 0) + 1
    dark = min(seen, key=sum); glow = max(seen, key=sum)
    rest = sorted((c for c in seen if c not in (dark, glow)), key=lambda c: -seen[c])
    paint = {dark: "dark", glow: "glow", rest[0]: "primary", **{c: "secondary" for c in rest[1:]}}
    layers = {k: Image.new("RGBA", img.size) for k in LAYERS}
    for i, p in enumerate(img.getdata()):
        if p[3]:
            x, y = i % img.width, i // img.width
            light = 255 - (14 if (x + y) % 2 else 0) - y * 3          # a little shading, so big areas aren't flat
            layers[paint[p[:3]]].putpixel((x, y), (light, light, light, 255))
    return layers


with zipfile.ZipFile(stock) as a, zipfile.ZipFile(ours) as b:
    files = {n: a.read(n) for n in a.namelist() if not n.endswith("/")}
    files.update({n: b.read(n) for n in b.namelist() if not n.endswith("/") and not n.startswith("META-INF/")})

for piece in PIECES:
    for k, img in masks(Image.open(io.BytesIO(files[A + f"textures/item/vanguard_{piece}.png"]))).items():
        files[A + f"textures/item/forge_{piece}_{k}.png"] = png(img)
core = Image.open(io.BytesIO(files[A + "textures/item/prism_core.png"])).convert("RGBA")
metal, light = Image.new("RGBA", core.size), Image.new("RGBA", core.size)
for i, (r, g, b_, al) in enumerate(core.getdata()):
    x, y = i % core.width, i // core.width
    mid = ((x - core.width / 2 + .5) ** 2 + (y - core.height / 2 + .5) ** 2) ** .5
    grey = round(r * .3 + g * .59 + b_ * .11)
    if al and mid < core.width * .3:
        k = min(255, grey + 40); light.putpixel((x, y), (k, k, k, al))
    elif al:
        metal.putpixel((x, y), (grey, grey, min(255, grey + 8), al))
files[A + "textures/item/forged_core_metal.png"], files[A + "textures/item/forged_core_light.png"] = png(metal), png(light)

lang = json.loads(files[A + "lang/en_us.json"])
for i in range(1, SLOTS + 1):
    for piece, label in PIECES.items():
        files[A + f"models/item/forge{i:02d}_{piece}.json"] = json.dumps({"parent": "minecraft:item/generated", "textures": {
            f"layer{n}": f"skyforge:item/forge_{piece}_{k}" for n, k in enumerate(LAYERS)}}).encode()
        lang[f"item.skyforge.forge{i:02d}_{piece}"] = "Blank " + label
for t in range(1, 5):
    files[A + f"models/item/forged_core_{t}.json"] = json.dumps({"parent": "minecraft:item/generated", "textures": {
        "layer0": "skyforge:item/forged_core_metal", "layer1": "skyforge:item/forged_core_light"}}).encode()
    lang[f"item.skyforge.forged_core_{t}"] = "Blank Core"
lang.update({"block.skyforge.suit_printer": "Suit Printer", "key.skyforge.suit_power1": "Designed power 1", "key.skyforge.suit_power2": "Designed power 2",
             "key.skyforge.suit_power3": "Designed power 3", "key.skyforge.forge": "Open the Forge", "key.skyforge.nano_pilot": "Nano suit autopilot", "item.skyforge.nano_core": "Nano Core"})
files[A + "lang/en_us.json"] = json.dumps(lang, indent=1).encode()

# the Nano Core: a graphite six-sided case with a spiral of blue light in it
import math
icon = Image.new("RGBA", (32, 32))
for y in range(32):
    for x in range(32):
        dx, dy = x - 15.5, y - 15.5
        hexed = max(abs(dy), abs(dx) * .866 + abs(dy) * .5); r = math.hypot(dx, dy); a = math.atan2(dy, dx)
        if hexed <= 14:
            if hexed > 10.2:
                k = 40 + int(26 * (14 - hexed)) // 2 + (22 if dx + dy < -6 else 0)
                corner = min(abs((a - i * math.pi / 3 + math.pi) % (2 * math.pi) - math.pi) for i in range(6))
                c = (120, 190, 255) if corner < .12 else (k, k + 4, k + 12)
                c = (22, 25, 33) if hexed > 13.1 else c
            elif hexed > 9.2:
                c = (90, 165, 255)
            else:
                arm = math.cos(2 * a - r * .85); k = max(0, 1 - r / 9.5)
                v = max(0, arm) * (.35 + k) + k * k * 1.4
                c = (int(min(255, 10 + 190 * v * v)), int(min(255, 18 + 200 * v)), int(min(255, 60 + 230 * v)))
            icon.putpixel((x, y), c + (255,))
files[A + "textures/item/nano_core.png"] = png(icon)
files[A + "models/item/nano_core.json"] = json.dumps({"parent": "minecraft:item/generated", "textures": {"layer0": "skyforge:item/nano_core"}}).encode()
files["data/skyforge/recipe/nano_core.json"] = json.dumps({"type": "minecraft:crafting_shaped", "category": "misc", "pattern": [" W ", "WSW", " W "], "key": {
    "W": {"item": "skyforge:nanoweave"}, "S": {"item": "skyforge:star_core"}}, "result": {"id": "skyforge:nano_core", "count": 1}}).encode()

# a crafting-table recipe for everything that had none: every suit piece, missiles, the case, the half-built core
def craft(out, rows, key, count=1):
    files["data/skyforge/recipe/%s.json" % (out if "data/skyforge/recipe/%s.json" % out not in files else out + "_from_half")] = json.dumps({
        "type": "minecraft:crafting_shaped", "category": "equipment", "pattern": rows,
        "key": {k: {"item": v if ":" in v else "skyforge:" + v} for k, v in key.items()}, "result": {"id": "skyforge:" + out, "count": count}}).encode()
for suit, mark in {"anvil": "iron_block", "kestrel": "diamond", "vanguard": "gold_ingot", "courier": "leather", "swarm": "gunpowder", "colossus": "netherite_ingot",
                   "warden": "tnt", "manta": "prismarine_shard", "wraith": "phantom_membrane", "courser": "rabbit_foot", "cinder": "magma_cream",
                   "quarry": "iron_pickaxe", "lifeline": "golden_apple", "tempest": "wind_charge", "umbra": "echo_shard", "nova": "netherite_ingot"}.items():
    base = {"P": "nanoweave" if suit in ("tempest", "umbra", "nova") else "alloy_plate", "X": "minecraft:" + mark}
    craft(suit + "_helmet", ["PPP", "PXP"], base)
    craft(suit + "_chestplate", ["PXP", "PEP", "PPP"], {**base, "E": "pulse_emitter"})
    craft(suit + "_leggings", ["PPP", "PXP", "PSP"], {**base, "S": "servo_motor"})
    craft(suit + "_boots", ["PXP", "T T"], {**base, "T": "thruster_unit"})
craft("micro_missile", [" I ", "PGP", " R "], {"I": "minecraft:iron_ingot", "P": "alloy_plate", "G": "minecraft:gunpowder", "R": "minecraft:redstone"}, 4)
craft("courier_case", ["LSL", "PBP", "LPL"], {"L": "minecraft:leather", "S": "servo_motor", "P": "alloy_plate", "B": "minecraft:chest"})
craft("incomplete_flux_core", ["GSG"], {"G": "minecraft:gold_block", "S": "scrap_core"})
craft("flux_core", ["D", "H", "D"], {"D": "minecraft:diamond", "H": "incomplete_flux_core"})

# modules, discs, metals, chips and tools: drawn here, 16x16, one shape per family
def gear(name, label, base, mark, glow, recipe=None, cook=None):
    img = Image.new("RGBA", (16, 16)); put = lambda x, y, c: img.putpixel((x, y), tuple(max(0, min(255, int(v))) for v in c) + (255,))
    for y in range(16):
        for x in range(16):
            dx, dy = x - 7.5, y - 7.5; r = math.hypot(dx, dy); lit = 1.25 - (x + y) / 40
            if base == "module" and 2 <= x <= 13 and 1 <= y <= 14 and not (x in (2, 13) and y in (1, 14)):
                edge = x in (2, 13) or y in (1, 14)
                c = (24, 28, 36) if edge else (62 * lit, 70 * lit, 84 * lit)
                if y == 13 and not edge: c = (214, 176, 92) if x % 2 else (40, 44, 54)     # contacts
                if 4 <= x <= 11 and 3 <= y <= 11: c = (14, 18, 26) if x in (4, 11) or y in (3, 11) else (22, 28, 40)
                put(x, y, c)
            elif base == "disc" and r <= 7:
                c = (24, 28, 36) if r > 6.2 else tuple(v * lit for v in glow) if 4.6 < r <= 5.6 else (78 * lit, 86 * lit, 100 * lit)
                put(x, y, (14, 18, 26) if r < 1.3 else c)
            elif base == "chip" and 3 <= x <= 12 and 3 <= y <= 12:
                put(x, y, (18, 40, 38) if x in (3, 12) or y in (3, 12) else tuple(v * .35 * lit for v in glow))
            elif base == "chip" and (x in (1, 2, 13, 14) and 4 <= y <= 11 and y % 2 or y in (1, 2, 13, 14) and 4 <= x <= 11 and x % 2):
                put(x, y, (206, 172, 96))
            elif base == "ingot" and 4 <= y <= 11 and 1 + (11 - y) // 2 <= x <= 14 - (0 if y > 6 else 7 - y):
                put(x, y, tuple(v * (1.25 if y < 6 else .95 if y < 11 else .55) * lit for v in glow))
            elif base == "blend" and r < 5.8 - ((x * 5 + y * 3) % 4) * .35 and y > 4:
                put(x, y, tuple(v * (.6 + ((x * 7 + y * 11) % 5) * .13) for v in glow))
            elif base == "weave" and 2 <= x <= 13 and 2 <= y <= 13:
                over = (x // 2 + y // 2) % 2; put(x, y, tuple(v * (1.1 if over else .6) * lit for v in glow))
            elif base == "cell" and 4 <= x <= 11 and 2 <= y <= 14:
                c = (24, 28, 36) if x in (4, 11) or y in (2, 14) else (92 * lit, 100 * lit, 112 * lit) if y in (3, 4, 12, 13) else tuple(v * (1.15 - abs(dx) * .14) for v in glow)
                put(x, y, c)
            elif base == "cuff" and 4.2 < r < 7.2:
                put(x, y, (24, 28, 36) if r > 6.4 or r < 4.8 else (96 * lit, 104 * lit, 118 * lit))
            elif base == "cuff" and r < 2.6:
                put(x, y, glow if r > 1.2 else (240, 252, 255))
            elif base == "key" and (abs(x - y) <= 1 and 5 <= x <= 13 or 1.6 < math.hypot(x - 4, y - 4) < 3.6 or (x, y) in ((13, 10), (14, 11), (11, 8), (12, 9))):
                put(x, y, tuple(v * lit for v in glow))
    for y, row in enumerate(mark):
        for x, ch in enumerate(row):
            if ch != ".": put(5 + x, 4 + y, glow if ch == "#" else tuple(v * .55 for v in glow))
    files[A + f"textures/item/{name}.png"] = png(img)
    files[A + f"models/item/{name}.json"] = json.dumps({"parent": "minecraft:item/generated", "textures": {"layer0": "skyforge:item/" + name}}).encode()
    lang["item.skyforge." + name] = label
    if recipe: craft(name, *recipe)
    if cook:
        for kind, time in (("smelting", 200), ("blasting", 100)):
            files[f"data/skyforge/recipe/{name}_{kind}.json"] = json.dumps({"type": "minecraft:" + kind, "category": "misc", "ingredient": {"item": "skyforge:" + cook},
                "result": {"id": "skyforge:" + name}, "experience": .7, "cookingtime": time}).encode()


M = "minecraft:"
gear("hardsteel_blend", "Hardsteel Blend", "blend", [], (150, 156, 170), (["ICI", "CPC", "ICI"], {"I": M + "iron_ingot", "C": M + "coal", "P": "alloy_plate"}, 4))
gear("hardsteel_ingot", "Hardsteel Ingot", "ingot", [], (150, 164, 186), cook="hardsteel_blend")
gear("carbon_weave", "Carbon Weave", "weave", [], (74, 82, 98), (["CSC", "SCS", "CSC"], {"C": M + "charcoal", "S": M + "string"}, 4))
gear("control_chip", "Control Chip", "chip", [], (70, 220, 190), (["GRG", "CIC", "GRG"], {"G": M + "gold_nugget", "R": M + "redstone", "C": M + "copper_ingot", "I": M + "iron_ingot"}, 2))
gear("advanced_chip", "Advanced Chip", "chip", [], (170, 130, 255), (["QAQ", "CDC", "QAQ"], {"Q": M + "quartz", "A": M + "amethyst_shard", "C": "control_chip", "D": M + "diamond"}, 2))
for name, label, colour, art, heart, chip in (
    ("tether", "Tether", (200, 214, 226), ["#..#..", ".##...", ".##...", "...#..", "....#.", ".....#"], "tripwire_hook", "control_chip"),
    ("blackout", "Blackout", (120, 235, 255), ["...##.", "..##..", ".####.", "..##..", ".##...", ".#...."], "lightning_rod", "advanced_chip"),
    ("rime", "Rime Charge", (170, 232, 255), ["#.##.#", ".#..#.", "#.##.#", "#.##.#", ".#..#.", "#.##.#"], "blue_ice", "control_chip"),
    ("torch", "Torch", (255, 150, 60), ["..#...", "..##..", ".####.", "######", "##oo##", ".#oo#."], "blaze_rod", "control_chip"),
    ("hush", "Hush", (200, 160, 255), ["#..#..", "#.#..#", "#.#.#.", "#.#.#.", "#.#..#", "#..#.."], "note_block", "control_chip"),
    ("shade", "Shade", (140, 130, 220), [".####.", "######", "#o##o#", "######", "#.##.#", "......"], "phantom_membrane", "advanced_chip"),
    ("lodestone", "Lodestone", (255, 96, 110), ["##..##", "##..##", "oo..oo", "##..##", "######", ".####."], "lodestone", "control_chip"),
    ("cutter", "Cutter", (255, 70, 50), ["....##", "...##.", "o.##..", ".##...", "##o...", "#..o.."], "diamond_pickaxe", "advanced_chip"),
    ("dazzle", "Dazzle", (255, 236, 150), ["#.#..#", ".#.##.", "#.##..", "..##.#", ".##.#.", "#..#.#"], "firework_star", "control_chip"),
    ("hornet", "Hornet Rack", (255, 200, 70), ["#.#.#.", "#.#.#.", "o.o.o.", ".#.#.#", ".#.#.#", ".o.o.o"], None, "advanced_chip")):
    gear(name + "_module", label + " Module", "module", art, colour, (["HWH", "XCX", "HEH"], {"H": "hardsteel_ingot", "W": "carbon_weave", "X": M + heart if heart else "micro_missile", "C": chip, "E": "pulse_emitter"}))
for name, colour, heart in (("force", (255, 110, 80), "blaze_powder"), ("swift", (110, 230, 255), "sugar"), ("guard", (130, 230, 140), "shield")):
    gear(name + "_disc", name.title() + " Disc", "disc", [], colour, ([" H ", "XCX", " H "], {"H": "hardsteel_ingot", "X": M + heart, "C": "advanced_chip"}))
gear("field_cell", "Field Cell", "cell", [], (110, 236, 255), (["HGH", "RCR", "HGH"], {"H": "alloy_plate", "G": M + "glowstone_dust", "R": M + "redstone_block", "C": "control_chip"}, 2))
gear("wrist_emitter", "Wrist Emitter", "cuff", [], (110, 230, 255), (["PEP", "LCL"], {"P": "hardsteel_ingot", "E": "pulse_emitter", "L": M + "leather", "C": "control_chip"}))
gear("guard_core", "Guard Core", "disc", ["..##..", ".####.", ".#oo#.", ".####.", "..##..", ".#..#."], (255, 190, 90), (["HAH", "CEC", "HSH"], {"H": "hardsteel_ingot", "A": "advanced_chip", "C": "carbon_weave", "E": "pulse_emitter", "S": "servo_motor"}))
lang["entity.skyforge.guard"] = "Suit Guard"
skin = Image.new("RGBA", (64, 64))
for y in range(64):
    for x in range(64):
        v = 30 + ((x * 7 + y * 13) % 5) * 2 + (10 if x % 4 == 0 or y % 4 == 0 else 0); skin.putpixel((x, y), (v, v + 3, v + 9, 255 if y >= 16 and (y < 32 or 16 <= x < 48 and y >= 48) or y < 16 and x < 32 else 0))
for x in (10, 13): skin.putpixel((x, 12), (255, 214, 140, 255))
files[A + "textures/entity/guard.png"] = png(skin)
gear("service_key", "Service Key", "key", [], (214, 190, 120), (["H ", "SH"], {"H": "hardsteel_ingot", "S": "servo_motor"}))
for name, label, heart, chip in (("scale", "Scale", "slime_block", "advanced_chip"), ("mirage", "Mirage", "armor_stand", "advanced_chip"), ("grip", "Grip", "ender_eye", "advanced_chip"),
                                 ("edge", "Edge", "diamond_sword", "advanced_chip"), ("blink", "Blink", "ender_pearl", "control_chip"), ("strider", "Strider Arms", "piston", "advanced_chip"), ("goliath", "Goliath Frame", "iron_block", "advanced_chip")):
    gear(name + "_module", label + (" Module" if name not in ("strider", "goliath") else ""), "", [], (0, 0, 0), (["HWH", "XCX", "HEH"], {"H": "hardsteel_ingot", "W": "carbon_weave", "X": M + heart, "C": chip, "E": "pulse_emitter"}))
gear("autopilot_module", "Autopilot Module", "", [], (0, 0, 0), (["HAH", "XCX", "HEH"], {"H": "hardsteel_ingot", "A": "advanced_chip", "X": M + "observer", "C": M + "compass", "E": "pulse_emitter"}))
gear("remote_module", "Remote Module", "", [], (0, 0, 0), (["HAH", "XCX", "HEH"], {"H": "hardsteel_ingot", "A": "advanced_chip", "X": M + "ender_pearl", "C": M + "redstone_block", "E": "pulse_emitter"}))
files.pop("data/skyforge/recipe/remote_module.json", None)          # every normal suit answers the remote key now; old modules stay as they are
gear("mender_disc", "Mender Disc", "", [], (0, 0, 0), ([" H ", "XCX", " H "], {"H": "hardsteel_ingot", "X": "nanoweave", "C": "advanced_chip"}))
gear("upgrade_kit", "Upgrade Kit", "", [], (0, 0, 0), (["HDH", "WCW", "HSH"], {"H": "hardsteel_ingot", "D": M + "diamond", "W": "carbon_weave", "C": "advanced_chip", "S": "servo_motor"}))
gear("core_flush", "Core Flush", "", [], (0, 0, 0), ([" K ", "CBC", " Q "], {"K": M + "dried_kelp", "C": M + "charcoal", "B": M + "glass_bottle", "Q": M + "quartz"}, 2))
gear("ember_serum", "Ember Serum", "", [], (0, 0, 0), ([" M ", "PBP", " T "], {"M": M + "magma_cream", "P": M + "blaze_powder", "B": M + "glass_bottle", "T": M + "ghast_tear"}))
gear("glazed_doughnut", "Glazed Doughnut", "", [], (0, 0, 0), ([" S ", "W W", " H "], {"S": M + "sugar", "W": M + "wheat", "H": M + "honey_bottle"}, 3))
gear("breaker_hammer", "Breaker Hammer", "", [], (0, 0, 0), (["HBH", "HRH", " R "], {"H": "hardsteel_ingot", "B": M + "iron_block", "R": M + "blaze_rod"}))
for name, rows in (("sword", ["H", "H", "R"]), ("pickaxe", ["HHH", " R ", " R "]), ("axe", ["HH", "HR", " R"]), ("shovel", ["H", "R", "R"]), ("hoe", ["HH", " R", " R"])):
    gear("hardsteel_" + name, "Hardsteel " + name.title(), "", [], (0, 0, 0), (rows, {"H": "hardsteel_ingot", "R": M + "stick"}))
    files[f"data/minecraft/tags/item/{name}s.json"] = json.dumps({"values": ["skyforge:hardsteel_" + name]}).encode()
for name in ("hardsteel_sword", "hardsteel_pickaxe", "hardsteel_axe", "hardsteel_shovel", "hardsteel_hoe", "breaker_hammer"):
    files[A + f"models/item/{name}.json"] = json.dumps({"parent": "minecraft:item/handheld", "textures": {"layer0": "skyforge:item/" + name}}).encode()
for kind in ("sharp_weapon", "weapon", "durability"):       # what the hammer can be enchanted with
    files[f"data/minecraft/tags/item/enchantable/{kind}.json"] = json.dumps({"values": ["skyforge:breaker_hammer"]}).encode()
lang.update({"entity.skyforge.decoy": "Decoy", "effect.skyforge.core_sickness": "Core Sickness", "effect.skyforge.ember": "Ember", "gamerule.skyforgeCorePoison": "Cheap suit cores make you ill"})
lang.update({f"key.skyforge.suit_power{i}": f"Module {i}" for i in range(1, 4)})
files[A + "lang/en_us.json"] = json.dumps(lang, indent=1).encode()

# the suits that come with the mod: names on their pieces, and a crafting-table recipe for each
presets = json.loads(files["skyforge_suits/builtin.json"])
for i, (suit, mark) in enumerate(zip(presets, ("clock", "copper_block", "cauldron", "leather", "amethyst_shard", "iron_sword", "tripwire_hook", "glow_ink_sac", "echo_shard", "blast_furnace", "feather", "ender_eye", "amethyst_block", "crying_obsidian", "blackstone", "netherite_scrap", "ghast_tear", "polished_blackstone", "redstone_block", "gold_block", "nether_wart_block", "nether_star"))):
    slot = f"forge{SLOTS - len(presets) + i + 1:02d}"
    base = {"P": "hardsteel_ingot", "X": M + mark}
    for piece, rows, more, times in (("helmet", ["PXP", "P P"], {}, 11), ("chestplate", ["P P", "CXC", "PEP"], {"C": "advanced_chip", "E": "pulse_emitter"}, 16),
                                     ("leggings", ["PXP", "S S", "P P"], {"S": "servo_motor"}, 15), ("boots", ["PXP", "T T"], {"T": "thruster_unit"}, 13)):
        craft(f"{slot}_{piece}", rows, {**base, **more})
        path = f"data/skyforge/recipe/{slot}_{piece}.json"; r = json.loads(files[path])
        r["result"]["components"] = {"minecraft:max_damage": times * int(15 + suit["armour"] * 8)}
        files[path] = json.dumps(r).encode()

# a smith sometimes keeps a whole suit in the chest: worn, with a small core still in it
def find(pools): return json.dumps({"type": "minecraft:chest", "pools": pools}).encode()
def pool(chance, entries): return {"rolls": 1, "conditions": [{"condition": "minecraft:random_chance", "chance": chance}], "entries": entries}
found = [(s, w) for s, w in (("anvil", 10), ("kestrel", 8), ("vanguard", 6), ("courier", 9), ("swarm", 6), ("warden", 6), ("manta", 7), ("wraith", 5), ("cinder", 7), ("quarry", 9), ("lifeline", 7), ("courser", 8), ("colossus", 2))]
found += [(f"forge{SLOTS - len(presets) + i + 1:02d}", 2 if s["name"] in ("Vesper", "Harrow", "Halcyon", "Requiem", "Cardinal", "Vermeil", "Sunder") else 3) for i, s in enumerate(presets) if not s.get("flagship") and s["name"] != "Apogee" and s.get("art") != "aurelian"]
for suit, _ in found:
    pools = []
    for piece in PIECES:
        does = [{"function": "minecraft:set_damage", "damage": {"type": "minecraft:uniform", "min": .35, "max": .85}}]
        made = files.get(f"data/skyforge/recipe/{suit}_{piece}.json")
        parts = dict(json.loads(made)["result"].get("components", {})) if made else {}
        if piece == "chestplate": parts["skyforge:core"] = 1
        if parts: does.insert(0, {"function": "minecraft:set_components", "components": parts})
        pools.append({"rolls": 1, "entries": [{"type": "minecraft:item", "name": f"skyforge:{suit}_{piece}", "functions": does}]})
    files[f"data/skyforge/loot_table/chests/suit_{suit}.json"] = find(pools)
spare = [{"type": "minecraft:item", "name": "skyforge:" + n, "weight": w} for n, w in (("autopilot_module", 1), ("control_chip", 5), ("hardsteel_ingot", 6), ("scrap_core", 4), ("upgrade_kit", 2))]
fixes = []
for where, chance in (("weaponsmith", .12), ("armorer", .08), ("toolsmith", .06)):
    files[f"data/skyforge/loot_table/chests/{where}.json"] = find([pool(chance, [{"type": "minecraft:loot_table", "value": f"skyforge:chests/suit_{s}", "weight": w} for s, w in found]), pool(.15, spare)])
    files[f"data/skyforge/loot_modifiers/{where}.json"] = json.dumps({"type": "neoforge:add_table", "table": f"skyforge:chests/{where}",
        "conditions": [{"condition": "neoforge:loot_table_id", "loot_table_id": f"minecraft:chests/village/village_{where}"}]}).encode()
    fixes.append("skyforge:" + where)
files["data/neoforge/loot_modifiers/global_loot_modifiers.json"] = json.dumps({"replace": False, "entries": fixes}).encode()

# the two round cores that are made on a table: one calls a whole house of suits, one has a suit asleep in it
NS = "skyforge:"
def made(name, rows, key, result):
    files[f"data/skyforge/recipe/{name}.json"] = json.dumps({"type": "minecraft:crafting_shaped", "category": "equipment", "pattern": rows, "key": {k: {"item": v if ":" in v else NS + v} for k, v in key.items()}, "result": result}).encode()
made("legion_core", ["GAG", "PNP", "GSG"], {"G": M + "gold_block", "A": "advanced_chip", "P": "prism_core", "N": M + "nether_star", "S": "star_core"}, {"id": NS + "forged_core_4", "count": 1, "components": {NS + "forged_core": "ready_legion"}})
last = f"forge{SLOTS:02d}"; assert presets[-1]["name"] == "Aurelian"
inside = []
for n_, (piece, times) in enumerate((("helmet", 11), ("chestplate", 16), ("leggings", 15), ("boots", 13))):
    parts = {"minecraft:max_damage": times * int(15 + presets[-1]["armour"] * 8)}
    if piece == "chestplate": parts |= {NS + "core": 4, NS + "forged_core": "ready_aurelian"}
    inside.append({"slot": n_, "item": {"id": f"{NS}{last}_{piece}", "count": 1, "components": parts}})
made("aurelian_reactor", ["GWG", "WCW", "RWR"], {"G": M + "gold_ingot", "R": M + "redstone_block", "W": "nanoweave", "C": "prism_core"}, {"id": NS + "nova_seed", "count": 1, "components": {"minecraft:container": inside, NS + "forged_core": "ready_aurelian"}})

# the Suit Stand, and the box with a whole hall in it
gear("suit_hall", "Suit Hall Kit", "", [], (0, 0, 0), (["TCT", "DLD", "DDD"], {"T": "suit_stand", "C": "advanced_chip", "L": M + "sea_lantern", "D": M + "deepslate_tiles"}))
craft("suit_stand", [" C ", "HGH", "DDD"], {"C": "control_chip", "H": "hardsteel_ingot", "G": M + "glowstone", "D": M + "polished_deepslate"}, 2)
files["data/skyforge/loot_table/blocks/suit_stand.json"] = files["data/skyforge/loot_table/blocks/assembly_cradle.json"].replace(b"assembly_cradle", b"suit_stand")
top, side_, under = (Image.new("RGBA", (64, 64)) for _ in range(3))
for y in range(64):
    for x in range(64):
        r = math.hypot(x - 31.5, y - 31.5); a_ = math.degrees(math.atan2(y - 31.5, x - 31.5)) % 360; noise = (x * 7 + y * 13) % 5
        k = 50 + noise + (8 if r < 24 else 0) - (16 if a_ % 60 < 1.8 and 13 < r < 24 else 0)
        c = (k, k + 3, k + 9)
        if 24 < r < 30.5: c = (14, 17, 22)
        if r > 30.5: c = (34 + noise, 37 + noise, 43 + noise)
        if 11.5 < r < 12.8: c = (150, 118, 58)
        if min(x, y, 63 - x, 63 - y) < 2: c = (150, 118, 58)
        top.putpixel((x, y), c + (255,))
        k = 40 + noise - (12 if y % 16 > 13 else 0) + (14 if y % 16 < 2 else 0); side_.putpixel((x, y), (k, k + 3, k + 9, 255))
        under.putpixel((x, y), (18, 21, 27, 255) if 6 < x < 57 else (150, 118, 58, 255))
files[A + "textures/block/suit_stand_top.png"], files[A + "textures/block/suit_stand_side.png"], files[A + "textures/block/suit_stand_front.png"] = png(top), png(side_), png(under)
def block_(x0, y0, z0, x1, y1, z1, **own):
    face = lambda n_: {"texture": "#" + own.get(n_, "top" if n_ in ("up", "down") else "side")} | ({"uv": [0, 0, 16, 16]} if own.get(n_) == "front" else {})
    return {"from": [x0, y0, z0], "to": [x1, y1, z1], "faces": {n_: face(n_) for n_ in ("up", "down", "north", "south", "east", "west")}}
files[A + "models/block/suit_stand.json"] = json.dumps({"parent": "minecraft:block/block", "textures": {"top": "skyforge:block/suit_stand_top", "side": "skyforge:block/suit_stand_side", "front": "skyforge:block/suit_stand_front", "particle": "skyforge:block/suit_stand_side"},
    "elements": [block_(0, 0, 0, 16, 1, 16), block_(0.5, 1, 0.5, 15.5, 3, 15.5), block_(1, 0.9, 15.4, 15, 2.9, 16, south="front"), block_(0, 3, 0, 16, 4, 16)]}).encode()
files[A + "blockstates/suit_stand.json"] = json.dumps({"variants": {f"facing={d_}": {"model": "skyforge:block/suit_stand", **({"y": turn_} if turn_ else {})} for d_, turn_ in (("south", 0), ("west", 90), ("north", 180), ("east", 270))}}).encode()
files[A + "models/item/suit_stand.json"] = json.dumps({"parent": "skyforge:block/suit_stand"}).encode()
for n in [n for n in files if n.startswith("data/") and "/tags/block/" in n]:
    if b"assembly_cradle" in files[n]:
        t = json.loads(files[n]); t["values"].append("skyforge:suit_stand"); files[n] = json.dumps(t, indent=1).encode()
lang.update({"block.skyforge.suit_stand": "Suit Stand", "key.skyforge.house_party": "House Party Protocol", "key.skyforge.remote": "Remote control: pick a suit", "key.skyforge.second_fire": "Secondary fire (hold)",
    "advancements.skyforge.first_suit.title": "It Starts With One", "advancements.skyforge.first_suit.description": "Make your first suit",
    "advancements.skyforge.ten_suits.title": "House Party Protocol", "advancements.skyforge.ten_suits.description": "Make ten suits. They come when a Legion Core calls"})
# making suits: the first, and ten of them, which opens the House Party Protocol (see Made)
for name, icon, n, more in (("first_suit", "suit_printer", 1, {"background": "minecraft:textures/block/polished_deepslate.png"}), ("ten_suits", "suit_stand", 10, {"frame": "challenge"})):
    files[f"data/skyforge/advancement/{name}.json"] = json.dumps({**({"parent": "skyforge:first_suit"} if n > 1 else {}), "display": {"icon": {"id": "skyforge:" + icon}, "title": {"translate": f"advancements.skyforge.{name}.title"},
        "description": {"translate": f"advancements.skyforge.{name}.description"}, **more}, "criteria": {f"made_{i + 1}": {"trigger": "minecraft:impossible"} for i in range(n)}}).encode()
files[A + "lang/en_us.json"] = json.dumps(lang, indent=1).encode()

# the nano suits: new paint, and pictures of them being woven
import nano_paint
nano_paint.paint(files, A)
import item_icons
for name, data in item_icons.everything().items():
    assert A + f"textures/item/{name}.png" in files, name
    files[A + f"textures/item/{name}.png"] = data
for name, data in item_icons.effects().items():
    files[A + f"textures/mob_effect/{name}.png"] = data
for name, (a_, b2) in (("round_reactor", item_icons.round_reactor()), ("core_legion", item_icons.legion())):
    files[A + f"textures/item/{name}_metal.png"], files[A + f"textures/item/{name}_light.png"] = a_, b2
    files[A + f"models/item/{name}.json"] = json.dumps({"parent": "minecraft:item/generated", "textures": {"layer0": f"skyforge:item/{name}_metal", "layer1": f"skyforge:item/{name}_light"}}).encode()
import suit_detail
files["skyforge_suits/detail.json"] = json.dumps(suit_detail.everything(json.loads(files["skyforge_suits/builtin.json"])), separators=(",", ":")).encode()

# the Suit Printer
for n in ("assets/skyforge/blockstates/%s.json", "assets/skyforge/models/block/%s.json", "assets/skyforge/models/item/%s.json", "data/skyforge/loot_table/blocks/%s.json"):
    files[n % "suit_printer"] = files[n % "assembly_cradle"].replace(b"assembly_cradle", b"suit_printer")
pad = Image.new("RGBA", (64, 64)); wall = Image.new("RGBA", (64, 64))
for y in range(64):
    for x in range(64):
        ex, ey = abs(x - 31.5), abs(y - 31.5); r = max(ex, ey, (ex + ey) * 0.72)                  # a square with its corners cut
        k = 40 + (x * 7 + y * 13) % 5 + (9 if r < 20 else 0) - (15 if (x % 16 == 0 or y % 16 == 0) and r < 26 else 0)
        c = (k, k + 4, k + 10)
        if 26 < r < 27.6: c = (70, 205, 235)
        if 27.6 <= r < 28.6 or r > 31: c = (16, 18, 24)
        if r > 33: c = (214, 150, 60) if (x + y) % 8 < 4 and (x < 32) == (y < 32) or (x - y) % 8 < 4 and (x < 32) != (y < 32) else (26, 28, 34)
        pad.putpixel((x, y), c + (255,))
        k = 46 + (x * 5 + y * 3) % 6 - (16 if x % 16 == 0 else 0)
        wall.putpixel((x, y), ((70, 205, 235) if y % 16 in (12, 13) and x % 16 > 3 else (k, k + 4, k + 10)) + (255,))
files[A + "textures/block/suit_printer_top.png"], files[A + "textures/block/suit_printer_side.png"] = png(pad), png(wall)


def slab(x0, z0, x1, z1, y0, y1):
    top = {"uv": [x0, z0, x1, z1], "texture": "#top"}; side = {"uv": [0, 16 - y1, 16, 16 - y0], "texture": "#side"}
    return {"from": [x0, y0, z0], "to": [x1, y1, z1], "faces": {"up": top, "down": {**top, "cullface": "down"}, "north": side, "south": side, "east": side, "west": side}}


files[A + "models/block/suit_printer.json"] = json.dumps({"parent": "minecraft:block/block", "textures": {
    "top": "skyforge:block/suit_printer_top", "side": "skyforge:block/suit_printer_side", "particle": "skyforge:block/suit_printer_side"},
    "elements": [slab(0, 0, 16, 16, 0, 2), slab(2, 2, 14, 14, 2, 3)]}).encode()


def bar(x0, y0, z0, x1, y1, z1, tex="#side", lit=0):
    f = {"uv": [2, 3, 2 + min(12, max(x1 - x0, z1 - z0)), 3 + min(12, y1 - y0)] if tex == "#side" else [0, 0, 16, 16], "texture": tex}
    return {"from": [x0, y0, z0], "to": [x1, y1, z1], **({"light_emission": lit} if lit else {}), "faces": {s: f for s in ("up", "down", "north", "south", "east", "west")}}


# in the hand and the inventory it shows the whole gate, with a suit standing in it
lamp = Image.new("RGBA", (16, 16), (120, 235, 255, 255)); coat = Image.new("RGBA", (16, 16), (150, 34, 30, 255)); trim = Image.new("RGBA", (16, 16), (226, 168, 72, 255))
for i in range(16):
    for im, c in ((coat, (182, 52, 42)), (trim, (250, 206, 110))): im.putpixel((i, 0), c + (255,)); im.putpixel((0, i), c + (255,))
for n, im in (("lamp", lamp), ("coat", coat), ("trim", trim)): files[A + f"textures/block/suit_printer_{n}.png"] = png(im)
files[A + "models/item/suit_printer.json"] = json.dumps({"parent": "minecraft:block/block", "textures": {"side": "skyforge:block/suit_printer_side", "top": "skyforge:block/suit_printer_top",
    "lamp": "skyforge:block/suit_printer_lamp", "coat": "skyforge:block/suit_printer_coat", "trim": "skyforge:block/suit_printer_trim"}, "elements": [
    slab(1, 1, 15, 15, 0, 1.5), bar(1, 1.5, 10, 3.4, 17, 13), bar(12.6, 1.5, 10, 15, 17, 13), bar(3.4, 1.5, 12, 12.6, 17, 12.6), bar(1, 17, 8.6, 15, 19.4, 13.4),
    bar(1.9, 3, 9.8, 2.5, 16, 10, "#lamp", 15), bar(13.5, 3, 9.8, 14.1, 16, 10, "#lamp", 15), bar(7, 17.4, 8.4, 9, 19, 8.6, "#lamp", 15),
    bar(3, 9, 4, 4, 10, 11, "#trim"), bar(12, 9, 4, 13, 10, 11, "#trim"),
    bar(6.1, 1.5, 7, 7.7, 6.6, 9, "#coat"), bar(8.3, 1.5, 7, 9.9, 6.6, 9, "#coat"), bar(6, 6.6, 6.9, 10, 11.8, 9.1, "#coat"), bar(4.5, 6.8, 7, 5.9, 11.8, 9, "#trim"), bar(10.1, 6.8, 7, 11.5, 11.8, 9, "#trim"),
    bar(6.5, 12, 6.6, 9.5, 15, 9.4, "#coat"), bar(7.5, 9.4, 6.7, 8.5, 10.4, 6.9, "#lamp", 15), bar(7, 13.3, 6.4, 9, 13.8, 6.6, "#lamp", 15)],
    "display": {"gui": {"rotation": [18, 205, 0], "translation": [0, -1.4, 0], "scale": [0.72, 0.72, 0.72]}}}).encode()
recipe = json.loads(files["data/skyforge/recipe/assembly_cradle.json"])
# late in the game on purpose: a cradle, four netherite ingots, a diamond block and two advanced chips go into it
recipe["pattern"] = ["NEN", "CKC", "NDN"]
recipe["key"] = {"N": {"item": "minecraft:netherite_ingot"}, "E": {"item": "skyforge:pulse_emitter"}, "C": {"item": "skyforge:advanced_chip"}, "K": {"item": "skyforge:assembly_cradle"}, "D": {"item": "minecraft:diamond_block"}}
recipe["result"]["id"] = "skyforge:suit_printer"
files["data/skyforge/recipe/suit_printer.json"] = json.dumps(recipe, indent=1).encode()
for n in [n for n in files if n.startswith("data/") and "/tags/block/" in n]:
    if b"assembly_cradle" in files[n]:
        t = json.loads(files[n]); t["values"].append("skyforge:suit_printer"); files[n] = json.dumps(t, indent=1).encode()

# plain machined metal, tinted in the game: brushed, with a panel seam and a bolt in each corner
mech = Image.new("RGBA", (32, 32))
for y in range(32):
    for x in range(32):
        k = 214 + (x * 3 + y * 11) % 9 - (y % 3) * 4
        if x % 16 in (0, 15) or y % 16 in (0, 15): k = 150
        elif x % 16 == 1 or y % 16 == 1: k = 248
        if x % 16 in (3, 12) and y % 16 in (3, 12): k = 120
        mech.putpixel((x, y), (k, k, min(255, k + 4), 255))
files[A + "textures/entity/mech.png"] = png(mech)
# the Repair Bay: a low pad with two arms' worth of rails across it, amber where the printer is blue
for n in ("assets/skyforge/blockstates/%s.json", "assets/skyforge/models/item/%s.json", "data/skyforge/loot_table/blocks/%s.json"):
    files[n % "repair_bay"] = files[n % "assembly_cradle"].replace(b"assembly_cradle", b"repair_bay")
pad = Image.new("RGBA", (64, 64)); wall = Image.new("RGBA", (64, 64))
for y in range(64):
    for x in range(64):
        k = 44 + (x * 7 + y * 13) % 5 + (9 if (x // 8 + y // 8) % 2 else 0); c = (k, k + 3, k + 8)
        edge = min(x, y, 63 - x, 63 - y)
        if edge < 5: c = (235, 160, 40) if (x + y) // 5 % 2 else (28, 28, 32)
        if 12 < x < 16 or 47 < x < 51: c = (120, 128, 140) if x % 2 else (84, 90, 100)
        dx, dy = abs(x - 31.5), abs(y - 31.5)
        if max(dx, dy) < 12 and (dx < 3.6 or dy < 3.6): c = (255, 176, 66) if min(dx, dy) < 2.4 and max(dx, dy) < 10.8 else (60, 40, 16)
        pad.putpixel((x, y), c + (255,))
        k = 52 + (x * 5 + y * 3) % 6 - (16 if x % 16 == 0 else 0)
        wall.putpixel((x, y), ((255, 170, 60) if y % 16 in (13, 14) and x % 16 > 3 else (k, k + 3, k + 9)) + (255,))
files[A + "textures/block/repair_bay_top.png"], files[A + "textures/block/repair_bay_side.png"] = png(pad), png(wall)
files[A + "models/block/repair_bay.json"] = json.dumps({"parent": "minecraft:block/block", "textures": {
    "top": "skyforge:block/repair_bay_top", "side": "skyforge:block/repair_bay_side", "particle": "skyforge:block/repair_bay_side"},
    "elements": [slab(0, 0, 16, 16, 0, 2), slab(1, 1, 15, 15, 2, 3)]}).encode()
files[A + "models/item/repair_bay.json"] = json.dumps({"parent": "skyforge:block/repair_bay"}).encode()
recipe = json.loads(files["data/skyforge/recipe/assembly_cradle.json"])
recipe["pattern"] = ["S S", "ABA", "AAA"]
recipe["key"] = {"S": recipe["key"]["S"], "A": recipe["key"]["A"], "B": {"item": "minecraft:iron_block"}}
recipe["result"]["id"] = "skyforge:repair_bay"
files["data/skyforge/recipe/repair_bay.json"] = json.dumps(recipe, indent=1).encode()
for n in [n for n in files if n.startswith("data/") and "/tags/block/" in n]:
    if b"suit_printer" in files[n]:
        t = json.loads(files[n]); t["values"].append("skyforge:repair_bay"); files[n] = json.dumps(t, indent=1).encode()
lang = json.loads(files[A + "lang/en_us.json"])
lang.update({"key.skyforge.suit_shape": "Change suit shape", "block.skyforge.repair_bay": "Repair Bay", "key.skyforge.display_settings": "Helmet display settings", "key.skyforge.flight_style": "Suit menu: flight, wings, arms and shape"})
files[A + "lang/en_us.json"] = json.dumps(lang, indent=1).encode()

# armour the game treats as armour: the stock suits' tags decide which ones ours belong in
for n in [n for n in files if n.startswith("data/") and "/tags/item/" in n]:
    t = json.loads(files[n]); more = []
    for v in t.get("values", []):
        m = re.fullmatch(r"skyforge:vanguard_(\w+)", v if isinstance(v, str) else "")
        if m:
            more += [f"skyforge:forge{i:02d}_{m[1]}" for i in range(1, SLOTS + 1)]
    if more:
        t["values"] += more; files[n] = json.dumps(t, indent=1).encode()

# no connection to Create any more
files = {n: d for n, d in files.items() if not n.startswith("data/skyforge/recipe/create/") and not n.endswith("compat/CreateCompat.class")}

# the fire sheet, the flight moves, and the Curios API (LGPL-3.0) packed inside
import fire_paint, flight_pack, glob
files[A + "textures/effect/fire.png"] = fire_paint.sheet()
files.update(flight_pack.files())
nested = []
for look, group, name, low, version_ in (("curios-neoforge-*", "top.theillusivec4.curios", "curios-neoforge", "[9.5.1,10)", "9.5.1"),):
    jar, = glob.glob("libs/%s.jar" % look); path = f"META-INF/jarjar/{name}-{version_}.jar"
    files[path] = open(jar, "rb").read()
    nested.append({"identifier": {"group": group, "artifact": name}, "version": {"range": low, "artifactVersion": version_}, "path": path, "isObfuscated": False})
files["META-INF/jarjar/metadata.json"] = json.dumps({"jars": nested}).encode()

# a reactor grown round a designed core shines in that core's colour
seed = Image.open(io.BytesIO(files[A + "textures/item/nova_seed.png"])).convert("RGBA")
shine = Image.new("RGBA", seed.size)
for i, (r, g, b_, al) in enumerate(seed.getdata()):
    if al and max(r, g, b_) > 70 and max(r, g, b_) - min(r, g, b_) > 40:
        k = min(255, max(r, g, b_) + 25); shine.putpixel((i % seed.width, i // seed.width), (k, k, k, al))
files[A + "textures/item/nova_seed_light.png"] = png(shine)
files[A + "textures/item/nova_seed_light.png.mcmeta"] = files[A + "textures/item/nova_seed.png.mcmeta"]
files[A + "models/item/nova_seed.json"] = json.dumps({"parent": "minecraft:item/generated", "textures": {
    "layer0": "skyforge:item/nova_seed", "layer1": "skyforge:item/nova_seed_light"}, "overrides": [{"predicate": {"skyforge:shape": 1}, "model": "skyforge:item/round_reactor"}]}).encode()

# no metal maps: shader packs that read them take all colour off a metal, and a suit with the sun behind it turned black
for n in [n for n in files if re.match(r"assets/skyforge/textures/suit/\w+_s\.png$", n)]:
    del files[n]

# the shapes a designed core can have, as icons: a metal frame and the light in it
def shaped(name):
    n = {"triangle": 3, "hexagon": 6, "diamond": 4, "square": 4, "star": 10}.get(name, 40)
    turn = {"triangle": -math.pi / 2, "square": math.pi / 4}.get(name, math.pi / 2)
    size, up = 32, 8
    pts = lambda r: [(size * up / 2 + math.cos(i * 2 * math.pi / n + turn) * r * up * (.55 if name == "star" and i % 2 else 1.16 if n == 3 else 1) * (.76 if name == "diamond" else 1),
                      size * up / 2 - math.sin(i * 2 * math.pi / n + turn) * r * up * (.55 if name == "star" and i % 2 else 1.16 if n == 3 else 1) - (3 * up if n == 3 else 0)) for i in range(n)]
    from PIL import ImageDraw
    def draw(steps):
        im = Image.new("RGBA", (size * up, size * up)); d = ImageDraw.Draw(im)
        for r, c in steps: d.polygon(pts(r), fill=c)
        return im.resize((size, size), Image.BOX)
    g = lambda v, a=255: (v, v, v, a)
    none = (0, 0, 0, 0)
    return draw([(14.5, (28, 31, 38, 255)), (13.6, (150, 158, 170, 255)), (12.2, (96, 104, 118, 255)), (11.2, (20, 23, 30, 255))]), draw([(10.6, g(225)), (9, g(120)), (7.6, g(200)), (6.2, g(90)), (4.6, g(255))])
SHAPES = ["classic", "circle", "triangle", "hexagon", "diamond", "star", "square"]
for s_ in SHAPES[1:]:
    a_, b2 = shaped(s_)
    files[A + f"textures/item/core_{s_}_metal.png"], files[A + f"textures/item/core_{s_}_light.png"] = png(a_), png(b2)
    files[A + f"models/item/core_{s_}.json"] = json.dumps({"parent": "minecraft:item/generated", "textures": {"layer0": f"skyforge:item/core_{s_}_metal", "layer1": f"skyforge:item/core_{s_}_light"}}).encode()
for t in range(1, 5):
    o = json.loads(files[A + f"models/item/forged_core_{t}.json"])
    o["overrides"] = [{"predicate": {"skyforge:shape": i / 10 - .01}, "model": f"skyforge:item/core_{s_}"} for i, s_ in enumerate(SHAPES) if i] + [{"predicate": {"skyforge:shape": .89}, "model": "skyforge:item/core_legion"}]
    files[A + f"models/item/forged_core_{t}.json"] = json.dumps(o).encode()

# the heart slot: every core fits
CORES = ["scrap_core", "flux_core", "star_core", "prism_core", "nano_core", "guard_core", "nova_seed"] + ["forged_core_%d" % t for t in (1, 2, 3, 4)]
files["data/skyforge/curios/slots/heart.json"] = json.dumps({"order": 20, "size": 1, "icon": "skyforge:slot/heart", "validators": ["curios:tag"]}).encode()
files["data/skyforge/curios/entities/heart.json"] = json.dumps({"entities": ["player"], "slots": ["heart", "jet_gloves", "jet_boots"]}).encode()
for i, (slot_, kind) in enumerate({"jet_gloves": "palm_thruster", "jet_boots": "jet_boot"}.items()):
    files[f"data/skyforge/curios/slots/{slot_}.json"] = json.dumps({"order": 21 + i, "size": 2, "icon": f"skyforge:slot/{slot_}", "validators": ["curios:tag"]}).encode()
    files[f"data/curios/tags/item/{slot_}.json"] = json.dumps({"values": [f"skyforge:{side}_{kind}" for side in ("left", "right")]}).encode()
    shade = Image.open(io.BytesIO(files[A + f"textures/item/left_{kind}.png"])).convert("RGBA").resize((16, 16), Image.BOX)
    files[A + f"textures/slot/{slot_}.png"] = png(Image.merge("RGBA", [Image.new("L", (16, 16), 85)] * 3 + [shade.getchannel("A").point(lambda v: 255 if v > 110 else 0)]))
files["data/curios/tags/item/heart.json"] = json.dumps({"values": ["skyforge:" + c for c in CORES]}).encode()
slot = Image.new("RGBA", (16, 16))
for y, row in enumerate(["", "", "", "...##..##.......", "..#..##..#......", "..#......#......", "..#..##..#......", "...#.##.#.......", "....#..#........", ".....##.........", "", "", ""]):
    for x, c in enumerate(row):
        if c == "#": slot.putpixel((x + 2, y + 1), (85, 85, 85, 255))
files[A + "textures/slot/heart.png"] = png(slot)
lang = json.loads(files[A + "lang/en_us.json"])
lang.update({"curios.identifier.jet_gloves": "Jet gloves", "curios.identifier.jet_boots": "Jet boots", "curios.modifiers.jet_gloves": "On your hands:", "curios.modifiers.jet_boots": "On your feet:", "curios.identifier.heart": "Heart", "curios.modifiers.heart": "In your heart:", "key.skyforge.take_off": "Take the suit off", "key.skyforge.form": "Call suit / nano weapon",
             "entity.skyforge.parked_suit": "Parked Suit"})
lang.update({"key.skyforge.next_blaster": "Next blaster", "key.skyforge.look_blaster": "Look over blaster", "entity.skyforge.plasma_ball": "Plasma"})
files[A + "lang/en_us.json"] = json.dumps(lang, indent=1).encode()

toml = files["META-INF/neoforge.mods.toml"].decode()
toml = re.sub(r'(modId="skyforge"\s+version=)"[^"]+"', rf'\1"{version}"', toml, count=1)
toml = toml.replace('config="skyforge.mixins.json"', 'config="skyforge.mixins.json"\n\n[[mixins]]\nconfig="skyforge_ai.mixins.json"', 1)
toml = re.sub(r'\[\[dependencies\.skyforge\]\]\s*modId="create".*?(?=\n\[\[|\Z)', "", toml, flags=re.S)
toml += '\n[[dependencies.skyforge]]\nmodId="curios"\ntype="required"\nversionRange="[9,)"\nordering="AFTER"\nside="BOTH"\n'
assert '"create"' not in toml and "ad_astra" in toml
assert version in toml and "skyforge_ai" in toml
files["META-INF/neoforge.mods.toml"] = toml.encode()

# the updater never replaces a picture of the original mod, so the jets' new ones go by names of their own
for n in ("left_jet_boot", "right_jet_boot", "left_palm_thruster", "right_palm_thruster"):
    files[A + f"textures/item/kit_{n}.png"] = files.pop(A + f"textures/item/{n}.png")
    files[A + f"models/item/{n}.json"] = json.dumps({"parent": "minecraft:item/generated", "textures": {"layer0": f"skyforge:item/kit_{n}"}}).encode()

os.makedirs(os.path.dirname(out), exist_ok=True)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for n in sorted(files, key=lambda n: (n != "META-INF/MANIFEST.MF", n)):
        z.writestr(n, files[n])
print(out, len(files), "files", os.path.getsize(out) // 1024, "KB")
