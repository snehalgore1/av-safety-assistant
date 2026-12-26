import csv

import pytest

import clean
import clean_vehicles as cv


@pytest.mark.parametrize("component, kept", [
    ("FORWARD COLLISION AVOIDANCE: AUTOMATIC EMERGENCY BRAKING", True),
    ("FORWARD COLLISION AVOIDANCE: ADAPTIVE CRUISE CONTROL", True),
    ("LANE DEPARTURE: ASSIST", True),
    ("STEERING:AUTOMATED/ADAPTIVE STEERING", True),
    ("VEHICLE SPEED CONTROL:CRUISE CONTROL", True),
    ("STEERING", False),
    ("STEERING:RACK AND PINION", False),
    ("SERVICE BRAKES", False),
    ("FORWARD COLLISION AVOIDANCE: WARNINGS", False),
    ("LANE DEPARTURE: BLIND SPOT DETECTION", False),
    ("ELECTRICAL SYSTEM:ADAS:BLINDSPOT:SENSORS", False),
])
def test_only_driver_assistance_components_are_kept(component, kept):
    assert cv.is_driver_assistance(component) == kept


def test_model_spellings_compare_as_equal():
    assert cv.letters("CR-V") == cv.letters("CRV") == "CRV"
    assert cv.make_name("Huyndai") == "HYUNDAI"


@pytest.mark.parametrize("text", ["5YJ3E1EA7KF000316", "(555) 010-4477", "555-010-4477", "owner@example.com"])
def test_private_details_are_masked(text):
    assert cv.PRIVATE.sub("[removed]", f"call {text} now") == "call [removed] now"


@pytest.mark.parametrize("text", ["at 45 mph on 10/12/2023", "UNCONTROLLABLEBRAKE", "complaint 11184030", "2023.44.30.6"])
def test_ordinary_text_is_not_masked(text):
    assert cv.PRIVATE.search(text) is None


# ---------- checks on the real cleaned data ----------

def load(name):
    with open(clean.CLEAN / name, encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def test_robotaxi_crashes_never_link_to_owner_complaints():
    crashes = load("crashes.csv")
    assert not any(c["nhtsa_make"] or c["nhtsa_model"] for c in crashes if c["system_engaged"] == "ADS")
    assert sum(bool(c["nhtsa_make"]) for c in crashes if c["system_engaged"] == "ADAS") > 5000


def test_ambiguous_trucks_stay_unlinked():
    vague = [c for c in load("crashes.csv") if c["make"] == "GMC" and c["model"] == "SIERRA"]
    assert vague and not any(c["nhtsa_model"] for c in vague)


def test_complaints_are_unique_on_topic_and_hold_no_private_columns():
    complaints = load("complaints.csv")
    assert len({c["complaint_id"] for c in complaints}) == len(complaints)
    assert all(any(map(cv.is_driver_assistance, c["components"].split("; "))) for c in complaints)
    assert not {"vin", "city", "dealer_name"} & set(complaints[0])
    assert not any(cv.PRIVATE.search(c["description"]) for c in complaints)


def test_known_recalls_are_present():
    recalls = {r["recall_id"]: r for r in load("recalls.csv")}
    assert recalls["23V838000"]["company"] == "Tesla, Inc."    # Autopilot, 2 million cars
    assert recalls["24E013000"]["company"] == "Waymo"          # filed with no car model or year
    assert recalls["24E013000"]["recall_type"] == "Self-driving software"
