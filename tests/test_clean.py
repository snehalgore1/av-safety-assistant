import csv
import json
from collections import Counter

import pytest

import clean


def report(report_id, version="1", incident="i1", entity="Waymo LLC", operator="Waymo LLC", narrative="A car hit the AV."):
    return {"Report ID": report_id, "Report Version": version, "Same Incident ID": incident,
            "Reporting Entity": entity, "Operating Entity": operator, "Narrative": narrative}


def test_newest_version_wins_even_when_listed_first():
    kept = clean.latest_versions([report("a", "2"), report("a", "10"), report("a", "9"), report("b")])
    assert [(r["Report ID"], r["Report Version"]) for r in kept] == [("a", "10"), ("b", "1")]


def test_same_crash_merges_and_prefers_the_operators_report():
    long_text = "The contractor describes the same crash with many more words than the operator did."
    merged = clean.merge_same_crash([report("t", entity="Transdev", narrative=long_text), report("w")])
    assert [(main["Report ID"], [o["Report ID"] for o in others]) for main, others in merged] == [("w", ["t"])]


def test_readable_report_beats_a_redacted_operator_report():
    merged = clean.merge_same_crash([report("w", narrative="[REDACTED, MAY CONTAIN X]"), report("t", entity="Transdev")])
    assert merged[0][0]["Report ID"] == "t"


def test_reports_without_an_incident_id_are_never_merged():
    assert len(clean.merge_same_crash([report("a", incident=""), report("b", incident="")])) == 2


@pytest.mark.parametrize("text, expected", [
    ("", "missing"),
    ("[REDACTED, MAY CONTAIN CONFIDENTIAL BUSINESS INFORMATION]", "redacted"),
    ("REDACTED CONFIDENTIAL BUSINESS INFORMATION]", "redacted"),
    ("Customer stated to FCA US LLC that: [REDACTED, MAY CONTAIN X]", "redacted"),
    ("On May [XXX], 2024 the AV was stopped when a car hit it.", "readable"),
    ("The AV was stopped at a light when a car hit it from behind. [REDACTED, MAY CONTAIN X]", "partial"),
])
def test_narrative_status(text, expected):
    assert clean.narrative_status(text) == expected


@pytest.mark.parametrize("text, expected", [
    ("2021.03.04.", "2021-03-04"), ("2021.12.06. 10:39:23", "2021-12-06"), ("20191204", "2019-12-04"),
    ("2021-01-05 / 10:00:00", "2021-01-05"), ("7/9/22", "2022-07-09"), ("17/Jun/21", "2021-06-17"),
    ("12-Jan-20", "2020-01-12"), ("2022/03/02", "2022-03-02"), ("", ""), ("unknown", ""),
])
def test_parse_date(text, expected):
    assert clean.parse_date(text) == expected


@pytest.mark.parametrize("text, expected", [
    ("Fatality", "Fatality"), ("Serious W/ Hospitalization", "Serious"), ("Minor W/O Hospitalization", "Minor"),
    ("Property Damage. No Injured Reported", "No injuries reported"), ("No Injuries Reported", "No injuries reported"),
    ("", "Unknown"),
])
def test_severity(text, expected):
    assert clean.severity(text) == expected


@pytest.mark.parametrize("answer, expected", [
    ("Yes Subject Vehicle, No Crash Partner", "Yes"), ("Yes Crash Partner, No Subject Vehicle", "No"),
    ("Yes Crash Partner, Unknown Subject Vehicle", "Unknown"), ("Unknown", "Unknown"),
])
def test_airbag_answer_is_about_the_automated_vehicle(answer, expected):
    assert clean.subject_vehicle({"new": answer}, "old", "new") == expected


# ---------- checks on the real cleaned data ----------

def load(name):
    with open(clean.CLEAN / name, encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def test_crash_ids_are_unique_and_every_raw_row_is_accounted_for():
    crashes = load("crashes.csv")
    log = json.loads((clean.CLEAN / "quality.json").read_text())["nhtsa"]
    assert len({c["report_id"] for c in crashes}) == len(crashes) == log["crashes"]
    removed = sum(count for name, count in log.items() if name.startswith("removed_"))
    assert log["raw_rows"] - removed == len(crashes)


def test_disengagement_rows_match_the_totals_companies_filed():
    counted = Counter((e["report_year"], e["permit_number"]) for e in load("disengagements.csv"))
    stated = Counter()
    for vehicle in load("mileage.csv"):
        stated[vehicle["report_year"], vehicle["permit_number"]] += int(vehicle["disengagements"])
    assert counted == +stated


def test_2023_miles_match_the_dmv_press_release():
    miles = Counter()
    for vehicle in load("mileage.csv"):
        if vehicle["report_year"] == "2023":
            miles[vehicle["permit_type"] == "driverless"] += float(vehicle["miles"])
    assert miles[True] == pytest.approx(3_267_792, rel=0.0002)
    assert miles[False] == pytest.approx(5_801_069, rel=0.0002)
