"""Turn a home's record into numbers. No name, address or later fact is used."""

import math

from .snapshot import TOPICS, state_harm_rates

STATE_K = 50  # homes of national-average evidence added to each state's rate
COMPLAINT_DAYS = 1095


NAMES = [
    "state harm rate", "harm, latest inspection", "harm, earlier inspections",
    "citations, latest inspection", "citations, earlier inspections", "widespread problems",
    "complaint citations", "harm found on complaints", "complaints filed", "incidents reported",
    "fines", "beds", "share of beds filled", "months since inspection", "overall stars",
    "inspection stars", "quality stars", "staffing stars", "nurse stars", "for profit",
    "government run", "inside a hospital", "new owner", "on the federal watch list",
]  # fmt: skip


def logit(p):
    p = min(max(p, 0.001), 0.999)  # a tiny file can have a rate of 0 or 1
    return math.log(p / (1 - p))


def state_table(homes):
    """Log-odds of harm at the latest inspection, by state, pulled towards the nation."""
    tally = state_harm_rates(homes)
    nation = sum(a for a, _ in tally.values()) / sum(n for _, n in tally.values())
    rates = {s: logit((a + STATE_K * nation) / (n + STATE_K)) for s, (a, n) in tally.items()}
    return rates, logit(nation)


def features(home, states):
    """{name: number or None} for one home on the day of its snapshot."""
    rates, nation = states
    s = home["surveys"]
    past = [s[c] for c in (1, 2, 3) if c in s]
    today = home["file_date"]
    recent = [h for d, h in home["complaint_cites"] if (today - d).days <= COMPLAINT_DAYS]
    beds = home["beds"] or None
    return {
        "state harm rate": rates.get(home["state"], nation),
        "harm, latest inspection": float(past[0]["harm"]),
        "harm, earlier inspections": sum(p["harm"] for p in past[1:]) / max(1, len(past) - 1),
        "citations, latest inspection": math.log1p(past[0]["defs"]),
        "citations, earlier inspections": math.log1p(
            sum(p["defs"] for p in past[1:]) / max(1, len(past) - 1)
        ),
        "widespread problems": math.log1p(sum(p["wide"] for p in past)),
        "complaint citations": math.log1p(len(recent)),
        "harm found on complaints": math.log1p(sum(recent)),
        "complaints filed": math.log1p(home["complaints"]),
        "incidents reported": math.log1p(home["incidents"]),
        "fines": math.log10(1 + home["fines"]),
        "beds": math.log(beds) if beds else None,
        "share of beds filled": min(1.2, home["residents"] / beds)
        if beds and home["residents"] is not None
        else None,
        "months since inspection": (today - past[0]["date"]).days / 30.4,
        "overall stars": home["overall"],
        "inspection stars": home["inspection_stars"],
        "quality stars": home["quality_stars"],
        "staffing stars": home["staffing_stars"],
        "nurse stars": home["rn_stars"],
        "for profit": float(home["ownership"] == "for profit"),
        "government run": float(home["ownership"] == "government"),
        "inside a hospital": float(home["in_hospital"]),
        "new owner": float(home["new_owner"]),
        "on the federal watch list": float(home["watch_list"]),
    }


def topic_history(home):
    """{topic: share of the last three inspections with at least one such citation}"""
    past = list(home["surveys"].values())
    return {t: sum(p["topics"][t] > 0 for p in past) / len(past) for t in TOPICS}


def topic_table(homes):
    """{state: {topic: share of latest inspections with such a citation}}, pulled to the nation."""
    nation = {t: 0 for t in TOPICS}
    tally = {}
    for h in homes.values():
        row = tally.setdefault(h["state"], {t: 0 for t in TOPICS} | {"n": 0})
        row["n"] += 1
        for t in TOPICS:
            hit = h["surveys"][1]["topics"][t] > 0
            row[t] += hit
            nation[t] += hit
    nation = {t: v / len(homes) for t, v in nation.items()}
    rates = {
        s: {t: (r[t] + STATE_K * nation[t]) / (r["n"] + STATE_K) for t in TOPICS}
        for s, r in tally.items()
    }
    return rates, nation


def topic_features(home, table, topic):
    """Three numbers per topic: this home's habit, its state's habit, its citation count."""
    rates, nation = table
    past = list(home["surveys"].values())
    share = topic_history(home)[topic]
    rate = rates.get(home["state"], nation)[topic]
    return [
        share,
        logit(rate),
        math.log1p(sum(p["defs"] for p in past) / len(past)),
    ]
