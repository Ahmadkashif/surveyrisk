"""Build the yearly panels, tune on one year, then test once on the next."""

import csv
import gzip
import io
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import metrics
from .features import NAMES, features, state_table, topic_features, topic_history, topic_table
from .model import DATA, fit, score
from .snapshot import TOPICS, outcome, read

ARCHIVES = ["cms_2015_10.zip", "cms_2016_10.zip", "cms_2017_10.zip", "cms_2018_10.zip", "cms_2019_11.zip"]
ALPHAS = [3, 30, 300]
HOMES = "homes_2018.csv.gz"  # written to the git-ignored data folder, never shipped
BUDGETS = [0.05, 0.1, 0.2, 0.3]


def panel(homes, later):
    """One row per home whose next inspection shows up in the later snapshot."""
    states, topics = state_table(homes), topic_table(homes)
    rows = []
    for key, home in sorted(homes.items()):
        nxt = outcome(home, later.get(key))
        if nxt is None:
            continue
        rows.append({
            "id": key, "state": home["state"], "x": list(features(home, states).values()),
            "harm": int(nxt["harm"]), "next": nxt["date"].isoformat(),
            "stars": home["inspection_stars"],
            "habit": topic_history(home),
            "tx": {t: topic_features(home, topics, t) for t in TOPICS},
            "cited": {t: int(nxt["topics"][t] > 0) for t in TOPICS},
        })  # fmt: skip
    return rows


def stack(panels):
    return [r for p in panels for r in p]


def predict(model, rows):
    return [score(model, r["x"])[0] for r in rows]


def simple_guesses(rows):
    """Rankings anyone could make from the same public files."""
    at = NAMES.index
    return {
        "state rate": [r["x"][at("state harm rate")] for r in rows],
        "harm before": [r["x"][at("harm, latest inspection")] + r["x"][at("harm, earlier inspections")] for r in rows],
        "inspection stars": [-(3 if r["stars"] is None else r["stars"]) for r in rows],
        "past citations": [r["x"][at("citations, latest inspection")] for r in rows],
    }  # fmt: skip


def rank_scores(scores, rows):
    y, g = [r["harm"] for r in rows], [r["state"] for r in rows]
    return {
        "average_precision": metrics.average_precision(scores, y), "auc": metrics.auc(scores, y),
        "auc_within_state": metrics.within_group_auc(scores, y, g),
        "found": {str(b): metrics.share_found(scores, y, b) for b in BUDGETS},
    }  # fmt: skip


def test_topics(models, rows, picks=3):
    """Of the three topics named for each home, how many were cited next time?"""
    national = {t: sum(r["habit"][t] for r in rows) / len(rows) for t in TOPICS}
    ways = {
        "model": lambda r: {t: score(models[t], r["tx"][t])[0] for t in TOPICS},
        "same three for every home": lambda r: national,
        "this home's own past": lambda r: r["habit"],
    }
    cited = [r for r in rows if any(r["cited"].values())]
    out = {}
    for name, way in ways.items():
        hit = 0
        for r in cited:
            s = way(r)
            hit += sum(r["cited"][t] for t in sorted(TOPICS, key=lambda t: (-s[t], -national[t]))[:picks])
        out[name] = hit / (picks * len(cited))
    return {"homes": len(cited), "precision_at_3": out}


def run(raw="data/raw", out=DATA, local="data"):
    raw, out = Path(raw), Path(out)
    with ProcessPoolExecutor(2) as pool:
        snaps = list(pool.map(read, [raw / a for a in ARCHIVES]))
    panels = [panel(a, b) for a, b in zip(snaps, snaps[1:], strict=False)]
    early, tune, test = stack(panels[:2]), panels[2], panels[3]
    tuning = {}
    for alpha in ALPHAS:
        m = fit([r["x"] for r in early], [r["harm"] for r in early], alpha)
        tuning[alpha] = metrics.average_precision(predict(m, tune), [r["harm"] for r in tune])
    alpha = max(tuning, key=tuning.get)
    rows = stack(panels[:3])
    model = fit([r["x"] for r in rows], [r["harm"] for r in rows], alpha) | {"names": NAMES}
    topics = {t: fit([r["tx"][t] for r in rows], [r["cited"][t] for r in rows], alpha) for t in TOPICS}

    p, y, g = predict(model, test), [r["harm"] for r in test], [r["state"] for r in test]
    guesses = simple_guesses(test)
    base = sum(r["harm"] for r in rows) / len(rows)
    gap = metrics.bootstrap(metrics.average_precision, y, p, guesses["state rate"], groups=g)
    result = {
        "archives": ARCHIVES, "alpha": alpha, "tuning_average_precision": tuning,
        "train_rows": len(rows), "train_rate": base, "test_rows": len(test), "test_homes_in_file": len(snaps[3]),
        "test_harm": sum(y), "test_rate": sum(y) / len(y),
        "test_inspections": [min(r["next"] for r in test), max(r["next"] for r in test)],
        "model": rank_scores(p, test), "guesses": {k: rank_scores(s, test) for k, s in guesses.items()},
        "gap_to_state_rate_95": gap,
        "brier": {"model": metrics.brier(p, y), "same chance for all": metrics.brier([base] * len(y), y)},
        "calibration": metrics.calibration(p, y), "topics": test_topics(topics, test),
        "curves": {k: [round(metrics.share_found(s, y, b / 100), 4) for b in range(1, 51)]
                   for k, s in {"model": p, **guesses}.items()},
    }  # fmt: skip
    result["states"] = by_state(test, p)
    out.mkdir(parents=True, exist_ok=True)
    (out / "model.json").write_text(json.dumps(model, indent=1) + "\n")
    (out / "topics.json").write_text(json.dumps(topics, indent=1) + "\n")
    (out / "results.json").write_text(json.dumps(result, indent=1) + "\n")
    write_homes(Path(local) / HOMES, test)
    return result


def by_state(rows, chances, least=50):
    """[state, homes, share with harm, mean chance] for states with enough homes."""
    states = {}
    for r, p in zip(rows, chances, strict=True):
        s = states.setdefault(r["state"], [0, 0, 0.0])
        s[0] += 1
        s[1] += r["harm"]
        s[2] += p
    table = [[s, n, h / n, e / n] for s, (n, h, e) in states.items() if n >= least]
    return sorted(table, key=lambda t: -t[2])


def write_homes(path, rows):
    """The test homes, without names, so the test can be repeated on this machine."""
    topics = list(TOPICS)
    with open(path, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as z:
        text = io.TextIOWrapper(z, "utf-8", newline="")
        w = csv.writer(text)
        w.writerow(["id", "state", *NAMES, "stars", *(f"{t}/{i}" for t in topics for i in range(3)),
                    *(f"habit/{t}" for t in topics), *(f"cited/{t}" for t in topics), "harm", "next"])  # fmt: skip

        def short(v):
            return "" if v is None else f"{v:.5g}"

        for r in rows:
            w.writerow([r["id"], r["state"], *map(short, r["x"]), short(r["stars"]),
                        *(short(v) for t in topics for v in r["tx"][t]),
                        *(short(r["habit"][t]) for t in topics), *(r["cited"][t] for t in topics),
                        r["harm"], r["next"]])  # fmt: skip
        text.flush()
        text.detach()


def read_homes(path):
    topics = list(TOPICS)

    def num(v):
        return float(v) if v else None

    with gzip.open(path, "rt", encoding="utf-8") as f:
        return [
            {
                "id": r["id"], "state": r["state"], "x": [num(r[n]) for n in NAMES],
                "stars": num(r["stars"]), "harm": int(r["harm"]), "next": r["next"],
                "tx": {t: [float(r[f"{t}/{i}"]) for i in range(3)] for t in topics},
                "habit": {t: float(r[f"habit/{t}"]) for t in topics},
                "cited": {t: int(r[f"cited/{t}"]) for t in topics},
            }
            for r in csv.DictReader(f)
        ]  # fmt: skip
