"""Archives here are small synthetic zips in the real CMS column layout."""

import csv
import datetime as dt
import gzip
import io
import zipfile

import pytest

from surveyrisk.snapshot import home_id, open_archive, outcome, parse_date, read, state_harm_rates

INFO = {
    "PROVNUM": "15009", "PROVNAME": "Test Home", "STATE": "AL", "OWNERSHIP": "For profit - Corporation",
    "BEDCERT": "100", "RESTOT": "80", "INHOSP": "N", "CHOW_LAST_12MOS": "N", "SFF": "Y",
    "overall_rating": "4", "survey_rating": "3", "quality_rating": "", "staffing_rating": "2",
    "RN_staffing_rating": "2", "FINE_TOT": "", "FINE_CNT": "0", "cmplnt_cnt": "2", "incident_cnt": "1",
    "FILEDATE": "2018-09-01",
}  # fmt: skip


def survey(cycle, date, defs="1", **topics):
    return {"PROVNUM": "015009", "cycle": cycle, "H_SURVEY_DATE": date, "H_TOT_DFCNCY": defs} | topics


def cite(date, scope, cycle="1", standard="Y", complaint="N", kind="Health"):
    return {"provnum": "015009", "survey_date_output": date, "SurveyType": kind, "scope": scope,
            "cycle": cycle, "standard": standard, "complaint": complaint}  # fmt: skip


def archive(path, surveys, cites, info=INFO, twice=False):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for name, rows in (
            ("ProviderInfo_Download.csv", [info]), ("SurveySummary_Download.csv", surveys),
            ("FireSafetyDeficiencies_Download.csv", [cite("2018-01-10", "L")]),
            ("HealthDeficiencies_Download.csv", cites),
        ):  # fmt: skip
            text = io.StringIO()
            w = csv.DictWriter(text, sorted({k for r in rows for k in r}), restval="")
            w.writeheader()
            w.writerows(rows)
            z.writestr(name, text.getvalue())
    path.write_bytes(gzip.compress(buffer.getvalue()) if twice else buffer.getvalue())
    return path


@pytest.mark.parametrize("scope, harm", [("F", False), ("G", True), ("L", True), ("E", False)])
def test_harm_starts_at_level_g(tmp_path, scope, harm):
    homes = read(archive(tmp_path / "a", [survey("1", "2018-01-10")], [cite("2018-01-10", scope)]))
    assert homes["015009"]["surveys"][1]["harm"] is harm


def test_fire_and_complaint_findings_do_not_count_as_inspection_harm(tmp_path):
    cites = [
        cite("2018-01-10", "J", kind="Fire Safety"),
        cite("2018-03-01", "G", standard="N", complaint="Y"),
        cite("2016-01-10", "G", cycle="1"),  # date does not match the cycle's inspection
    ]
    home = read(archive(tmp_path / "a", [survey("1", "2018-01-10")], cites))["015009"]
    assert home["surveys"][1]["harm"] is False
    assert home["complaint_cites"] == [(dt.date(2018, 3, 1), True)]


def test_ids_dates_and_double_compression(tmp_path):
    assert home_id("15009") == "015009"
    assert parse_date("8/1/2018") == parse_date("2018-08-01")
    path = archive(tmp_path / "a", [survey("1", "2018-01-10")], [cite("2018-01-10", "D")], twice=True)
    assert len(open_archive(path).namelist()) == 4
    home = read(path)["015009"]
    assert home["watch_list"] is True and home["quality_stars"] is None and home["fines"] == 0


def test_topic_counts_follow_the_2017_renaming(tmp_path):
    old = survey("1", "2018-01-10", H_MISTREAT_N="2")
    new = survey("1", "2018-01-10", H_ABS_NEG_EXP_N="2")
    got = [
        read(archive(tmp_path / n, [s], [cite("2018-01-10", "D")]))["015009"]["surveys"][1]["topics"]
        for n, s in (("old", old), ("new", new))
    ]
    assert got[0] == got[1] and got[0]["abuse and neglect"] == 2


def test_outcome_is_the_first_inspection_not_yet_shown():
    def home(*days):
        return {"surveys": {i: {"date": dt.date(2018, 1, 1) + dt.timedelta(d)} for i, d in enumerate(days, 1)}}

    now = home(0, -300)
    assert outcome(now, home(700, 350, 0))["date"] == dt.date(2018, 12, 17)
    assert outcome(now, home(0, -300)) is None  # nothing new: not a clean result
    assert outcome(now, None) is None  # closed or renumbered


def test_state_rates_count_only_the_latest_inspection():
    a = {"state": "AL", "surveys": {1: {"harm": False}, 2: {"harm": True}}}
    b = {"state": "AL", "surveys": {1: {"harm": True}}}
    assert state_harm_rates({"a": a, "b": b}) == {"AL": [1, 2]}
