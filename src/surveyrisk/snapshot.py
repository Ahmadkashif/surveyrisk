"""Read one monthly CMS Nursing Home Compare archive into one record per home.

Only facts already published in that month's files go into a record, so a record
is what a person could have known on that day.
"""

import csv
import datetime as dt
import gzip
import io
import zipfile
from collections import defaultdict

HARM = set("GHIJKL")  # actual harm (G to I) or immediate jeopardy (J to L)
TOPICS = {  # our topic -> CMS summary columns, before and after the November 2017 change
    "abuse and neglect": ("H_MISTREAT_N", "H_ABS_NEG_EXP_N"),
    "quality of care": ("H_QUALITY_CARE_N", "H_QOC_QOL_N", "H_NRS_MD_SVC_N"),
    "assessment and care plans": ("H_RES_ASMNT_N", "H_CARE_PLAN_N"),
    "resident rights": ("H_RES_RIGHTS_N",),
    "nutrition and food": ("H_NUTRITION_N",),
    "pharmacy": ("H_PHARMACY_N",),
    "building and infection control": ("H_ENVIRONMENTAL_N",),
    "administration": ("H_ADMINISTRATION_N",),
}


def open_archive(path):
    """Open a zip, or a zip that was gzipped once more, as some months are."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    return zipfile.ZipFile(io.BytesIO(data))


def _rows(archive, ending, skip="Fire"):
    name = next(n for n in archive.namelist() if n.endswith(ending) and skip not in n)
    with archive.open(name) as f:
        for r in csv.DictReader(io.TextIOWrapper(f, "utf-8", errors="replace")):
            yield {k.upper(): (v or "").strip() for k, v in r.items() if k}


def home_id(text):
    return text.strip().zfill(6)


def parse_date(text):
    if "/" in text:
        m, d, y = map(int, text.split("/"))
        return dt.date(y, m, d)
    return dt.date.fromisoformat(text)


def number(text):
    try:
        return float(text)
    except ValueError:
        return None


def read(path):
    """{home id: record}. Homes with no dated health inspection are left out."""
    z = open_archive(path)
    homes = {}
    for r in _rows(z, "ProviderInfo_Download.csv"):
        homes[home_id(r["PROVNUM"])] = {
            "state": r["STATE"], "ownership": r["OWNERSHIP"].split(" - ")[0].lower(),
            "beds": number(r["BEDCERT"]), "residents": number(r["RESTOT"]),
            "in_hospital": r["INHOSP"].upper().startswith("Y"),
            "new_owner": r["CHOW_LAST_12MOS"].upper().startswith("Y"),
            "watch_list": (r.get("SFF") or r.get("SFFSTATUS") or "") in ("Y", "SFF"),
            "overall": number(r["OVERALL_RATING"]), "inspection_stars": number(r["SURVEY_RATING"]),
            "quality_stars": number(r["QUALITY_RATING"]), "staffing_stars": number(r["STAFFING_RATING"]),
            "rn_stars": number(r["RN_STAFFING_RATING"]), "fines": number(r["FINE_TOT"]) or 0.0,
            "fine_count": number(r["FINE_CNT"]) or 0.0, "complaints": number(r["CMPLNT_CNT"]) or 0.0,
            "incidents": number(r["INCIDENT_CNT"]) or 0.0,
            "file_date": parse_date(r["FILEDATE"]), "surveys": {}, "complaint_cites": [],
        }  # fmt: skip
    for r in _rows(z, "SurveySummary_Download.csv"):
        home = homes.get(home_id(r["PROVNUM"]))
        if home and r["H_SURVEY_DATE"]:
            home["surveys"][int(r["CYCLE"])] = {
                "date": parse_date(r["H_SURVEY_DATE"]), "defs": number(r["H_TOT_DFCNCY"]) or 0.0,
                "harm": False, "wide": 0,
                "topics": {
                    t: sum(number(r.get(c, "")) or 0 for c in cols) for t, cols in TOPICS.items()
                },
            }  # fmt: skip
    for r in _rows(z, "Deficiencies_Download.csv"):
        home = homes.get(home_id(r["PROVNUM"]))
        if not home or r["SURVEYTYPE"] != "Health":
            continue
        date, harm = parse_date(r["SURVEY_DATE_OUTPUT"]), r["SCOPE"][:1] in HARM
        if r["STANDARD"] == "Y":
            survey = home["surveys"].get(int(r["CYCLE"]))
            if survey and survey["date"] == date:
                survey["harm"] |= harm
                survey["wide"] += r["SCOPE"][:1] in set("CFIL")
        if r["COMPLAINT"] == "Y":
            home["complaint_cites"].append((date, harm))
    return {k: h for k, h in homes.items() if h["surveys"].get(1)}


def outcome(home, later):
    """The first inspection in `later` that `home`'s own snapshot did not yet show."""
    if later is None:
        return None
    known = home["surveys"][1]["date"]
    unseen = [s for s in later["surveys"].values() if s["date"] > known]
    return min(unseen, key=lambda s: s["date"]) if unseen else None


def state_harm_rates(homes):
    """{state: (homes with a harm-level citation at their latest inspection, homes)}"""
    tally = defaultdict(lambda: [0, 0])
    for h in homes.values():
        tally[h["state"]][0] += h["surveys"][1]["harm"]
        tally[h["state"]][1] += 1
    return dict(tally)
