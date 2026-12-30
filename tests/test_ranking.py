import csv
import datetime as dt
import io
import json
import math
import random
import re
import zipfile
from pathlib import Path

import pytest
from test_snapshot import INFO, archive, cite, survey

from surveyrisk import demo, metrics
from surveyrisk.cli import main
from surveyrisk.features import NAMES, features, state_table
from surveyrisk.model import DATA, fit, load, score
from surveyrisk.snapshot import TOPICS, read
from surveyrisk.train import HOMES, by_state, predict, rank_scores, read_homes, simple_guesses, write_homes


@pytest.fixture(scope="module")
def homes():
    """The real test homes. They are not shipped: `surveyrisk train` writes them on your machine."""
    path = Path(__file__).parents[1] / "data" / HOMES
    if not path.exists():
        pytest.skip("needs data/homes_2018.csv.gz, which `surveyrisk train` writes from the CMS archives")
    return read_homes(path)


def record(tmp_path, **info):
    path = archive(
        tmp_path / "a.zip",
        [survey("1", "2018-01-10", "4"), survey("2", "2017-01-10", "2")],
        [cite("2018-01-10", "G"), cite("2018-02-01", "D", standard="N", complaint="Y")],
        INFO | info,
    )
    return path, read(path)["015009"]


def test_features_have_fixed_names_and_ignore_the_future(tmp_path):
    _, home = record(tmp_path)
    states = state_table({"a": home, "b": home | {"surveys": {1: home["surveys"][2]}}})
    x = features(home, states)
    assert list(x) == NAMES
    assert x["harm, latest inspection"] == 1 and x["harm, earlier inspections"] == 0
    assert x["quality stars"] is None
    home["complaint_cites"].append((dt.date(2010, 1, 1), True))  # older than three years
    assert features(home, states) == x


def test_pushes_explain_the_whole_score():
    model = load()
    values = [m + s for m, s in zip(model["mean"], model["scale"], strict=True)]
    p, pushes = score(model, values)
    assert math.log(p / (1 - p)) == pytest.approx(model["bias"] + sum(pushes))
    assert score(model, [None] * len(NAMES))[0] == score(model, model["fill"])[0]
    with pytest.raises(ValueError):
        score(model, values[:-1])


def test_fit_recovers_a_known_signal():
    rng = random.Random(3)
    rows = [[rng.gauss(0, 1), rng.gauss(0, 1) if i % 9 else None] for i in range(3000)]
    labels = [int(rng.random() < 1 / (1 + math.exp(1 - 2 * r[0]))) for r in rows]
    m = fit(rows, labels, alpha=1)
    assert m["weight"][0] == pytest.approx(2, abs=0.25) and abs(m["weight"][1]) < 0.15


def test_metrics_on_known_answers():
    y = [1, 0, 1, 0]
    assert metrics.auc([4, 3, 2, 1], y) == 0.75
    assert metrics.auc([1, 1, 1, 1], y) == 0.5
    assert metrics.average_precision([4, 3, 2, 1], y) == pytest.approx((1 + 2 / 3) / 2)
    assert metrics.average_precision([1, 1, 1, 1], y) == 0.5  # ties earn no luck
    assert metrics.share_found([4, 3, 2, 1], y, 0.25) == 0.5
    # Perfect across groups, useless inside them.
    assert metrics.within_group_auc([2, 2, 1, 1], [1, 0, 1, 0], "aabb") == 0.5


def test_published_result_can_be_repeated_on_the_real_homes(homes):
    results = json.loads((DATA / "results.json").read_text())
    got = rank_scores(predict(load(), homes), homes)
    assert got["found"]["0.1"] == pytest.approx(results["model"]["found"]["0.1"], abs=0.002)
    assert results["curves"]["model"][9] == round(results["model"]["found"]["0.1"], 4)
    assert len(results["curves"]["model"]) == 50


def test_model_beats_every_simple_ranking_on_held_out_homes(homes):
    ours = rank_scores(predict(load(), homes), homes)
    for guess in simple_guesses(homes).values():
        theirs = rank_scores(guess, homes)
        assert ours["average_precision"] > theirs["average_precision"]
        assert ours["auc_within_state"] > theirs["auc_within_state"]


def test_a_shuffled_answer_gives_no_skill(homes):
    labels = [r["harm"] for r in homes]
    random.Random(1).shuffle(labels)
    assert metrics.auc(predict(load(), homes), labels) == pytest.approx(0.5, abs=0.03)


def made_up_archive(path, homes=30):
    """Invented homes in two states: harm is common in WA and never seen in NY."""
    info, surveys, cites = [], [], []
    for i in range(homes):
        key, state = f"{i:06d}", ("WA", "NY")[i % 2]
        info.append(INFO | {"PROVNUM": key, "STATE": state, "survey_rating": str(1 + i % 5)})
        surveys.append(survey("1", "2018-01-10", str(i % 7), H_MISTREAT_N=str(i % 3)) | {"PROVNUM": key})
        cites.append(cite("2018-01-10", "G" if state == "WA" else "D") | {"provnum": key})
    archive(path, surveys, cites, info[0])
    text = io.StringIO()
    w = csv.DictWriter(text, list(info[0]))
    w.writeheader()
    w.writerows(info)
    with zipfile.ZipFile(path) as z:
        parts = {n: z.read(n) for n in z.namelist()} | {"ProviderInfo_Download.csv": text.getvalue()}
    with zipfile.ZipFile(path, "w") as z:
        for name, body in parts.items():
            z.writestr(name, body)
    return str(path)


def ranked(capsys, *args):
    assert main(["rank", *args]) == 0
    return list(csv.DictReader(io.StringIO(capsys.readouterr().out)))


def test_rank_orders_a_cms_archive(tmp_path, capsys):
    rows = ranked(capsys, "--archive", made_up_archive(tmp_path / "a.zip"), "--top", "30")
    assert len(rows) == 30
    chances = [float(r["chance"]) for r in rows]
    assert chances == sorted(chances, reverse=True)
    assert rows[0]["state"] == "WA" and rows[-1]["state"] == "NY"
    assert all(len(r["likely topics"].split("; ")) == 3 for r in rows)
    assert "state harm rate" in rows[0]["main reasons"]


def test_rank_can_keep_one_state(tmp_path, capsys):
    rows = ranked(capsys, "--archive", made_up_archive(tmp_path / "a.zip"), "--state", "ny", "--top", "5")
    assert len(rows) == 5 and {r["state"] for r in rows} == {"NY"}


def test_rank_works_on_a_single_home(tmp_path, capsys):
    path, _ = record(tmp_path)
    assert ranked(capsys, "--archive", str(path))[0]["home"] == "015009"


@pytest.mark.parametrize(
    "archive_file, args, message",
    [(None, ["--state", "ZZ"], "no homes found"), (None, ["--top", "0"], "1 or more"),
     ("missing.zip", [], "missing.zip"), (__file__, [], "not a CMS zip")],
)  # fmt: skip
def test_bad_input_is_explained(archive_file, args, message, tmp_path, capsys):
    path = archive_file or made_up_archive(tmp_path / "a.zip")
    assert main(["rank", "--archive", path, *args]) == 2
    assert message in capsys.readouterr().err


def test_homes_table_survives_a_round_trip(tmp_path):
    """Invented rows, written and read back."""
    row = {
        "id": "000001", "state": "WA", "x": [None] + [0.5] * (len(NAMES) - 1), "stars": None, "harm": 1,
        "next": "2019-01-01", "tx": {t: [0.0, 1.0, 0.25] for t in TOPICS},
        "habit": {t: 0.5 for t in TOPICS}, "cited": {t: 1 for t in TOPICS},
    }  # fmt: skip
    write_homes(tmp_path / "h.gz", [row])
    assert read_homes(tmp_path / "h.gz") == [row]
    assert by_state([row, row | {"harm": 0}], [0.2, 0.4], least=2) == [["WA", 2, 0.5, pytest.approx(0.3)]]


def test_recorded_results_agree_with_each_other():
    r = json.loads((DATA / "results.json").read_text())
    assert r["curves"]["model"][9] == round(r["model"]["found"]["0.1"], 4)
    assert len(r["curves"]["model"]) == 50
    assert r["test_harm"] / r["test_rows"] == pytest.approx(r["test_rate"])
    for guess in r["guesses"].values():
        assert r["model"]["average_precision"] > guess["average_precision"]


def test_no_home_records_are_shipped():
    assert sorted(p.name for p in DATA.iterdir()) == ["model.json", "page.html", "results.json", "topics.json"]


def test_demo_page_is_self_contained_and_says_what_it_shows(tmp_path):
    out = tmp_path / "p.html"
    text = demo.run(out)
    page = out.read_text()
    assert not re.search(r"""(src|href)=|https?://|@import|url\(""", page)
    assert "Recorded results" in page and "made-up home" in page
    assert "Recorded results" in text and "made-up home" in text
