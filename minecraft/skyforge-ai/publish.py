"""Puts a new version where every installed Skyforge finds it when the game starts.

    python3 publish.py base  <full jar>                      once: remember the fingerprints of the version people downloaded by hand
    python3 publish.py patch <full jar> "what's new" "..."   every later version: only what differs from that one

update/ is public. It holds our own files, and for anything that belongs to the original Skyforge only fingerprints:
a file from there that would have to be shipped stops this script.
"""
import difflib, hashlib, io, json, os, re, sys, zipfile
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE / "update"
sha = lambda b: hashlib.sha256(b).hexdigest()
version = lambda jar: re.search(r"skyforge-([\d.]+)\.jar", str(jar)).group(1)
read = lambda jar: {n: z.read(n) for z in [zipfile.ZipFile(jar)] for n in z.namelist() if not n.endswith("/")}
TEXT = (".json", ".toml", ".mcmeta", ".MF")
lines = lambda b: b.decode().splitlines(keepends=True) if b"\r" not in b else re.split(r"(?<=\n)", b.decode())


def base(jar):
    files = read(jar)
    OUT.mkdir(exist_ok=True)
    (OUT / "base.json").write_text(json.dumps({"version": version(jar), "files": {n: [sha(b)] + ([[sha(l.encode())[:16] for l in lines(b)]] if n.endswith(TEXT) else []) for n, b in sorted(files.items())}}, separators=(",", ":")))
    (OUT / "latest.json").write_text(json.dumps({"version": version(jar), "base": version(jar), "file": "none.zip", "sha256": "", "news": []}, indent=1))


def patch(jar, news):
    old = json.loads((OUT / "base.json").read_text())
    [stock] = (HERE / "libs").glob("skyforge-0*.jar")
    stock = read(stock)
    plan, ship = [], {}
    for n, b in read(jar).items():
        e = {"n": n, "h": sha(b)}
        was = old["files"].get(n)
        if was and was[0] == e["h"]:
            pass
        elif was and n in stock:
            if len(was) < 2:
                sys.exit(f"{n} belongs to the original Skyforge and changed: this one needs a full download")
            now = lines(b)
            e["b"], e["t"] = was[0], []
            for tag, a0, a1, b0, b1 in difflib.SequenceMatcher(None, was[1], [sha(l.encode())[:16] for l in now], False).get_opcodes():
                if tag == "equal": e["t"].append([a0, a1])
                elif b1 > b0: e["t"].append("".join(now[b0:b1]))
        elif n in stock:
            sys.exit(f"{n} is from the original Skyforge and not in the base")
        elif n.endswith(".jar"):
            sys.exit(f"{n} is somebody else's mod: this one needs a full download")
        else:
            ship[n] = b
        plan.append(e)
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr("plan.json", json.dumps(plan, separators=(",", ":")))
        for n, b in ship.items(): z.writestr("f/" + n, b)
    for f in OUT.glob("skyforge-*.zip"): f.unlink()
    v = version(jar); name = f"skyforge-{v}-changes.zip"
    (OUT / name).write_bytes(raw.getvalue())
    (OUT / "latest.json").write_text(json.dumps({"version": v, "base": old["version"], "file": name, "sha256": sha(raw.getvalue()), "news": news}, indent=1))
    print(name, len(raw.getvalue()) // 1024, "KB,", len(ship), "files shipped,", sum("t" in e for e in plan), "texts changed")


if __name__ == "__main__":
    base(sys.argv[2]) if sys.argv[1] == "base" else patch(sys.argv[2], sys.argv[3:])
