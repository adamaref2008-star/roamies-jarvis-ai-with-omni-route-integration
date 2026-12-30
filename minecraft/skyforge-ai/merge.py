"""Skyforge's own jar + our classes, item models, icons and names = one mod."""
import io, json, os, re, sys, zipfile
from PIL import Image

stock, ours, out, version = sys.argv[1:]
SLOTS = 32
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

# the Suit Printer
for n in ("assets/skyforge/blockstates/%s.json", "assets/skyforge/models/block/%s.json", "assets/skyforge/models/item/%s.json", "data/skyforge/loot_table/blocks/%s.json"):
    files[n % "suit_printer"] = files[n % "assembly_cradle"].replace(b"assembly_cradle", b"suit_printer")
pad = Image.new("RGBA", (64, 64)); wall = Image.new("RGBA", (64, 64))
for y in range(64):
    for x in range(64):
        r = math.hypot(x - 31.5, y - 31.5); a = math.degrees(math.atan2(y - 31.5, x - 31.5)) % 360
        k = 38 + (x * 7 + y * 13) % 5 + (8 if r < 24 else 0) - (14 if a % 45 < 1.6 and r > 12 else 0)
        c = (k, k + 4, k + 10)
        if 25 < r < 26.6 or 11 < r < 12: c = (70, 205, 235)
        if 27 < r < 28 or r > 31: c = (16, 18, 24)
        pad.putpixel((x, y), c + (255,))
        k = 46 + (x * 5 + y * 3) % 6 - (16 if x % 16 == 0 else 0)
        wall.putpixel((x, y), ((70, 205, 235) if y % 16 in (12, 13) and x % 16 > 3 else (k, k + 4, k + 10)) + (255,))
files[A + "textures/block/suit_printer_top.png"], files[A + "textures/block/suit_printer_side.png"] = png(pad), png(wall)


def slab(x0, z0, x1, z1, y0, y1):
    top = {"uv": [x0, z0, x1, z1], "texture": "#top"}; side = {"uv": [0, 16 - y1, 16, 16 - y0], "texture": "#side"}
    return {"from": [x0, y0, z0], "to": [x1, y1, z1], "faces": {"up": top, "down": {**top, "cullface": "down"}, "north": side, "south": side, "east": side, "west": side}}


# three slabs across each other read as a round pad
files[A + "models/block/suit_printer.json"] = json.dumps({"parent": "minecraft:block/block", "textures": {
    "top": "skyforge:block/suit_printer_top", "side": "skyforge:block/suit_printer_side", "particle": "skyforge:block/suit_printer_side"},
    "elements": [slab(4, 0, 12, 16, 0, 2), slab(0, 4, 16, 12, 0, 2), slab(2, 2, 14, 14, 0, 2), slab(3, 3, 13, 13, 2, 3)]}).encode()
files[A + "models/item/suit_printer.json"] = json.dumps({"parent": "skyforge:block/suit_printer"}).encode()
recipe = json.loads(files["data/skyforge/recipe/assembly_cradle.json"])
recipe["pattern"] = ["SES", "A A", "APA"]
recipe["key"]["E"] = {"item": "skyforge:pulse_emitter"}
recipe["result"]["id"] = "skyforge:suit_printer"
files["data/skyforge/recipe/suit_printer.json"] = json.dumps(recipe, indent=1).encode()
for n in [n for n in files if n.startswith("data/") and "/tags/block/" in n]:
    if b"assembly_cradle" in files[n]:
        t = json.loads(files[n]); t["values"].append("skyforge:suit_printer"); files[n] = json.dumps(t, indent=1).encode()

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

toml = files["META-INF/neoforge.mods.toml"].decode()
toml = re.sub(r'(modId="skyforge"\s+version=)"[^"]+"', rf'\1"{version}"', toml, count=1)
toml = toml.replace('config="skyforge.mixins.json"', 'config="skyforge.mixins.json"\n\n[[mixins]]\nconfig="skyforge_ai.mixins.json"', 1)
toml = re.sub(r'\[\[dependencies\.skyforge\]\]\s*modId="create".*?(?=\n\[\[|\Z)', "", toml, flags=re.S)
assert '"create"' not in toml and "ad_astra" in toml
assert version in toml and "skyforge_ai" in toml
files["META-INF/neoforge.mods.toml"] = toml.encode()

os.makedirs(os.path.dirname(out), exist_ok=True)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for n in sorted(files, key=lambda n: (n != "META-INF/MANIFEST.MF", n)):
        z.writestr(n, files[n])
print(out, len(files), "files", os.path.getsize(out) // 1024, "KB")
