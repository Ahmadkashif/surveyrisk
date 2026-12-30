"""Show the recorded test results and score one made-up home, offline."""

import datetime as dt
import json
from pathlib import Path

from .features import NAMES, features, logit
from .model import DATA, load, score

TODAY = dt.date(2018, 9, 1)
# Not a real home: every value here is invented, to show how a score splits into reasons.
MADE_UP_HOME = {
    "state": "made up", "file_date": TODAY, "ownership": "for profit", "beds": 120, "residents": 96,
    "surveys": {
        1: {"date": dt.date(2017, 10, 1), "harm": True, "defs": 14, "wide": 2},
        2: {"date": dt.date(2016, 10, 1), "harm": False, "defs": 9, "wide": 1},
    },
    "complaint_cites": [(dt.date(2018, 3, 1), True)] + [(dt.date(2017, 5, 1), False)] * 7,
    "complaints": 6, "incidents": 2, "fines": 9000, "overall": 1, "inspection_stars": 1, "quality_stars": 3,
    "staffing_stars": 2, "rn_stars": 2, "in_hospital": False, "new_owner": False, "watch_list": False,
}  # fmt: skip
MADE_UP_STATE_RATE = 0.2


def run(out="demo/index.html"):
    r = json.loads((DATA / "results.json").read_text())
    data = {
        "homes": r["test_rows"], "harm": r["test_harm"], "table": {"model": r["model"], **r["guesses"]},
        "curves": r["curves"], "topics": r["topics"], "states": r["states"], "example": example(),
    }  # fmt: skip
    page = (DATA / "page.html").read_text().replace("/*DATA*/null", json.dumps(data).replace("</", "<\\/"))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page)
    return summary(data)


def example():
    """Score the made-up home with the shipped weights."""
    x = features(MADE_UP_HOME, ({}, logit(MADE_UP_STATE_RATE)))
    p, pushes = score(load(), list(x.values()))
    ranked = sorted(zip(pushes, NAMES, strict=True), key=lambda t: -abs(t[0]))[:7]
    return {"chance": p, "pushes": [[n, v] for v, n in ranked]}


def summary(d):
    names = {"model": "surveyrisk", "state rate": "state rate alone", "harm before": "harm found before",
             "past citations": "most citations last time", "inspection stars": "fewest inspection stars"}  # fmt: skip
    lines = [
        "Recorded results of the held-out test (not recomputed here).",
        f"{d['homes']:,} real homes as known in September 2018; {d['harm']:,} had a harm-level citation next time.",
        "",
        f"{'ranking':<26}{'found in top 10%':>18}{'avg precision':>15}{'AUC':>7}{'AUC in state':>14}",
    ]
    for k, name in names.items():
        t = d["table"][k]
        lines.append(
            f"{name:<26}{t['found']['0.1']:>18.1%}{t['average_precision']:>15.3f}{t['auc']:>7.3f}{t['auc_within_state']:>14.3f}"
        )
    e = d["example"]
    lines += ["", f"Scored now: a made-up home gets a {e['chance']:.0%} chance. Main reason: {e['pushes'][0][0]}."]
    return "\n".join(lines)
