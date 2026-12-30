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
             "key.skyforge.suit_power3": "Designed power 3", "key.skyforge.forge": "Open the Forge"})
files[A + "lang/en_us.json"] = json.dumps(lang, indent=1).encode()

# the Suit Printer
for part in ("side", "top"):
    img = Image.open(io.BytesIO(files[A + f"textures/block/assembly_cradle_{part}.png"])).convert("RGBA")
    r, g, b_, al = img.split()
    files[A + f"textures/block/suit_printer_{part}.png"] = png(Image.merge("RGBA", (r.point(lambda v: v * 6 // 10), g.point(lambda v: min(255, v * 11 // 10)), b_.point(lambda v: min(255, v * 13 // 10)), al)))
for n in ("assets/skyforge/blockstates/%s.json", "assets/skyforge/models/block/%s.json", "assets/skyforge/models/item/%s.json", "data/skyforge/loot_table/blocks/%s.json"):
    files[n % "suit_printer"] = files[n % "assembly_cradle"].replace(b"assembly_cradle", b"suit_printer")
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

toml = files["META-INF/neoforge.mods.toml"].decode()
toml = re.sub(r'(modId="skyforge"\s+version=)"[^"]+"', rf'\1"{version}"', toml, count=1)
toml = toml.replace('config="skyforge.mixins.json"', 'config="skyforge.mixins.json"\n\n[[mixins]]\nconfig="skyforge_ai.mixins.json"', 1)
assert version in toml and "skyforge_ai" in toml
files["META-INF/neoforge.mods.toml"] = toml.encode()

os.makedirs(os.path.dirname(out), exist_ok=True)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for n in sorted(files, key=lambda n: (n != "META-INF/MANIFEST.MF", n)):
        z.writestr(n, files[n])
print(out, len(files), "files", os.path.getsize(out) // 1024, "KB")
