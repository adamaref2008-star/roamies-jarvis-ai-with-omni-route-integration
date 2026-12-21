"""
holo/ — the Holo Lab's experiences, one module each.

Any module in this folder that defines classes based on holo.base.Experience is
picked up automatically, so a new experience is just a new file (The Engineer
can add one: "Ultron, add a gravity lab to the Holo Lab"). A file that fails to
load is skipped and reported; the others still work.
"""
from __future__ import annotations

import importlib
import pkgutil

from holo.base import CATEGORIES, Experience


def load() -> list[type[Experience]]:
    found = []
    for info in pkgutil.iter_modules(__path__):
        if info.name == "base":
            continue
        try:
            mod = importlib.import_module(f"holo.{info.name}")
        except Exception as e:
            print(f"[Holo] {info.name} failed to load: {e}")
            continue
        found += [v for v in vars(mod).values()
                  if isinstance(v, type) and issubclass(v, Experience) and v is not Experience
                  and v.__module__ == mod.__name__ and "name" in vars(v)]
    order = {c: i for i, c in enumerate(CATEGORIES)}
    return sorted(found, key=lambda c: (order.get(c.category, 99), c.order, c.name))
