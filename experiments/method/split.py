"""Pre-registered Defects4J dev/test split (stdlib only, deterministic).

Population: Defects4J v1.2 (395 bugs) minus the 7 bugs deprecated in Defects4J 3.0.1 = 388.
Dev: 20 % per project (rounded), drawn with random.Random(SEED).sample from the sorted bug ids.
Test: the remaining bugs. Writes split.json next to this file when run as a script.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

SEED = 20261204
DEV_FRACTION = 0.20
V12 = {"Chart": 26, "Closure": 133, "Lang": 65, "Math": 106, "Mockito": 38, "Time": 27}
DEPRECATED = {("Closure", 63), ("Closure", 93), ("Lang", 2), ("Lang", 18), ("Lang", 25), ("Lang", 48), ("Time", 21)}


def population() -> dict[str, list[int]]:
    return {p: [b for b in range(1, n + 1) if (p, b) not in DEPRECATED] for p, n in V12.items()}


def split() -> dict[str, dict[str, list[int]]]:
    out: dict[str, dict[str, list[int]]] = {"dev": {}, "test": {}}
    for project, bugs in population().items():
        k = round(DEV_FRACTION * len(bugs))
        dev = sorted(random.Random(f"{SEED}-{project}").sample(bugs, k))
        out["dev"][project] = dev
        out["test"][project] = [b for b in bugs if b not in dev]
    return out


def role(project: str, bug: int) -> str:
    s = split()
    if bug in s["dev"].get(project, []):
        return "dev"
    if bug in s["test"].get(project, []):
        return "test"
    return "outside"


if __name__ == "__main__":
    s = split()
    total = {k: sum(len(v) for v in s[k].values()) for k in s}
    Path(__file__).with_name("split.json").write_text(json.dumps({"seed": SEED, "counts": total, **s}, indent=1) + "\n")
    for k in s:
        print(k, total[k], {p: len(v) for p, v in s[k].items()})
    for p, v in s["dev"].items():
        print("dev", p, ", ".join(map(str, v)))
