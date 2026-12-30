"""Rank homes and say why each one is where it is."""

import csv
import json

from .features import NAMES, features, state_table, topic_features, topic_table
from .model import DATA, load, score
from .snapshot import TOPICS, read


def from_archive(path):
    """Records ready to score from any monthly archive with the 2015 to 2019 layout."""
    homes = read(path)
    states, topics = state_table(homes), topic_table(homes)
    return [
        {
            "id": k, "state": h["state"], "x": list(features(h, states).values()),
            "tx": {t: topic_features(h, topics, t) for t in TOPICS},
        }
        for k, h in sorted(homes.items())
    ]  # fmt: skip


def rank(rows, state=None, top=None, reasons=3):
    model = load()
    topics = json.loads((DATA / "topics.json").read_text())
    if state:
        rows = [r for r in rows if r["state"] == state.upper()]
        if not rows:
            raise ValueError(f"no homes found for state {state!r}; use a code like OH")
    out = []
    for r in rows:
        p, pushes = score(model, r["x"])
        out.append((p, r, pushes))
    out.sort(key=lambda t: (-t[0], t[1]["id"]))
    result = []
    for place, (p, r, pushes) in enumerate(out[:top], 1):
        up = sorted(zip(pushes, NAMES, strict=True), reverse=True)[:reasons]
        chance = {t: score(topics[t], r["tx"][t])[0] for t in TOPICS}
        result.append({
            "rank": place, "home": r["id"], "state": r["state"], "chance": round(p, 4),
            "reasons": [n for push, n in up if push > 0],
            "topics": sorted(chance, key=lambda t: -chance[t])[:3],
        })  # fmt: skip
    return result


def write(rows, handle):
    w = csv.writer(handle)
    w.writerow(["rank", "home", "state", "chance", "main reasons", "likely topics"])
    for r in rows:
        w.writerow([r["rank"], r["home"], r["state"], f"{r['chance']:.3f}",
                    "; ".join(r["reasons"]), "; ".join(r["topics"])])  # fmt: skip
