"""Puts a new version where every installed Skyforge finds it when the game starts.

    python3 publish.py patch <full jar> "what's new" "..."   "..." are the lines players read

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


def change(was, now):
    """How to get from the lines of an older text, known by their fingerprints, to the lines of the new one."""
    out = []
    for tag, a0, a1, b0, b1 in difflib.SequenceMatcher(None, was, [sha(l.encode())[:16] for l in now], False).get_opcodes():
        if tag == "equal": out.append([a0, a1])
        elif b1 > b0: out.append("".join(now[b0:b1]))
    return out


def patch(jar, news):
    """Our own files always go in whole. A text of the original Skyforge that we changed goes in as changes, once from every version
    of it that was ever published, so any installed version can be brought up to date without anything else."""
    old = json.loads((OUT / "base.json").read_text())
    past_at = OUT / "history.json"                   # {file: {fingerprint: [fingerprints of its lines]}}, oldest first
    past = json.loads(past_at.read_text())
    [stock] = (HERE / "libs").glob("skyforge-0*.jar")
    stock = read(stock)
    plan, ship = [], {}
    for n, b in read(jar).items():
        h = sha(b)
        e = {"n": n, "h": h}
        was = old["files"].get(n)
        if n in stock and sha(stock[n]) != h:
            if not n.endswith(TEXT):
                if not was or was[0] != h:
                    sys.exit(f"{n} belongs to the original Skyforge and changed: this one needs a full download")
            else:
                now = lines(b)
                seen = past.setdefault(n, {})
                seen.setdefault(sha(stock[n]), [sha(l.encode())[:16] for l in lines(stock[n])])
                e["a"] = [{"b": k, "t": change(v, now)} for k, v in seen.items() if k != h]
                first = old.get("legacy", {}).get(n)     # 1.27.0 only knows one way, and starts from itself
                if first and first != h:
                    e.update(next(a for a in e["a"] if a["b"] == first))
                seen[h] = [sha(l.encode())[:16] for l in now]
        elif n in stock:
            pass
        elif n.endswith(".jar"):
            if not was or was[0] != h:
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
    past_at.write_text(json.dumps(past, separators=(",", ":")))
    (OUT / "latest.json").write_text(json.dumps({"version": v, "base": old["version"], "file": name, "sha256": sha(raw.getvalue()), "news": news}, indent=1))
    print(name, len(raw.getvalue()) // 1024, "KB,", len(ship), "files shipped,", sum("a" in e for e in plan), "texts changed")


if __name__ == "__main__":
    patch(sys.argv[2], sys.argv[3:])
