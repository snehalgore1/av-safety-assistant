"""Match crash vehicles to NHTSA owner complaints and recalls, and keep driver-assistance issues only.

Driver-assistance crashes link by make, model and year. Self-driving (ADS) crashes link to recalls by
company, because NHTSA files robotaxi recalls under the company ("WAYMO / 5TH GENERATION ADS"), not the car.
"""
import re
import zipfile
from collections import Counter, defaultdict
from functools import cache
from pathlib import Path

from names import company_name, squash

RAW = Path(__file__).parent / "data" / "raw"
COMPLAINT_FILES = ("2015-2019", "2020-2024", "2025-2026")

MAKE_FIXES = {
    "JLR": "JAGUAR", "JAQUAR": "JAGUAR", "2024": "JAGUAR", "HUYNDAI": "HYUNDAI", "ACRUA": "ACURA",
    "LUCID MOTORS": "LUCID", "LUCID AIR": "LUCID", "KENWORTH MOTOR TRUCK CO": "KENWORTH",
    "MERCEDES": "MERCEDES-BENZ", "MERCEDES BENZ": "MERCEDES-BENZ",
}
# Crash report wording -> NHTSA's model name. Only pairs with one possible meaning belong here.
# "SIERRA" and "SILVERADO" are left out because they could be a 1500, 2500 or 3500.
MODEL_FIXES = {
    ("TOYOTA", "SIENNA"): "SIENNA HYBRID", ("TOYOTA", "SIENNAA"): "SIENNA HYBRID", ("TOYOTA", "SIENNA HV"): "SIENNA HYBRID",
    ("TOYOTA", "CAMRY HV"): "CAMRY HYBRID", ("TOYOTA", "RAV4 HV"): "RAV4 HYBRID", ("TOYOTA", "VENZA"): "VENZA HYBRID",
    ("TOYOTA", "VENZA HV"): "VENZA HYBRID", ("TOYOTA", "COROLLA HYRBID"): "COROLLA HYBRID",
    ("TESLA", "CYBERCAB"): "ROBOTAXI (CYBERCAB)", ("TESLA", "MODEL 3 REFRESH"): "MODEL 3", ("TESLA", "Y"): "MODEL Y",
    ("TESLA", "MODEL Y REFRESH"): "MODEL Y", ("TESLA", "MODEL Y GOLDEN"): "MODEL Y",
    ("ZEEKR", "RT"): "RT (OJAI)", ("ZEEKR", "CM1E"): "RT (OJAI)", ("ZOOX", "ZOOX"): "ZOOX ROBOTAXI",
    ("CHEVROLET", "BOLT"): "BOLT EV", ("HYUNDAI", "KONA EV"): "KONA ELECTRIC",
    ("FORD", "MACH-E"): "MUSTANG MACH E", ("FORD", "MACH E"): "MUSTANG MACH E", ("FORD", "MUSTANG MACH-E SUV"): "MUSTANG MACH E",
    ("FORD", "F-150 LIGHTNING"): "F-150 LIGHTNING BEV", ("FORD", "F150 LIGHTING"): "F-150 LIGHTNING BEV",
    ("LEXUS", "RX450H"): "RX HYBRID", ("LEXUS", "RX 450H"): "RX HYBRID",
    ("NISSAN", "ARIYA HATCHBACK"): "ARIYA", ("NISSAN", "ARIYA MPV"): "ARIYA", ("NISSAN", "ROGUE SV"): "ROGUE",
    ("NISSAN", "LEAF SL"): "LEAF", ("NISSAN", "LEAF SV PLUS"): "LEAF", ("BMW", "IX XDRIVE50"): "IX",
    ("LUCID", "AIR TOURING"): "AIR", ("LUCID", "AIR (ALL GRADES)"): "AIR", ("LUCID", "GRAND TOURING"): "AIR", ("LUCID", "DREAM"): "AIR",
    ("PETERBILT", "PETERBILT 579"): "579", ("PETERBILT", "579M"): "579", ("PETERBILT", "579 EPIQ"): "579",
}

KEPT_COMPONENTS = (
    "FORWARD COLLISION AVOIDANCE", "LANE DEPARTURE", "ELECTRICAL SYSTEM:ADAS", "VEHICLE SPEED CONTROL:CRUISE CONTROL",
    "STEERING:AUTOMATED", "BACK OVER PREVENTION: REARVIEW SYSTEM BRAKING", "BACK OVER PREVENTION: AUTOMATIC SYSTEM BRAKING",
)
# Alerts that never brake or steer the car.
WARNING_ONLY = re.compile(r"FORWARD COLLISION AVOIDANCE: ?WARNINGS|LANE DEPARTURE: ?(WARNING|BLIND SPOT)|.*(BLINDSPOT|PARKING ASSIST)")
ADS_COMPONENT = "ELECTRICAL SYSTEM:ADAS:AUTONOMOUS"

PRIVATE = re.compile(
    r"[\w.+-]+@[\w-]+\.\w+"                                          # email address
    r"|(?<![\w-])(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?![\w-])"  # phone number
    r"|\b(?=[A-HJ-NPR-Z0-9]*\d)(?=[A-HJ-NPR-Z0-9]*[A-Z])[A-HJ-NPR-Z0-9]{17}\b", re.I)  # VIN


@cache
def make_name(text):
    return MAKE_FIXES.get(text.upper(), text.upper())


@cache
def letters(text):
    """'CR-V' and 'CRV' compare as equal."""
    return re.sub(r"[^A-Z0-9]", "", text.upper())


def is_driver_assistance(component):
    component = component.upper()
    return component.startswith(KEPT_COMPONENTS) and not WARNING_ONLY.match(component)


def iso_date(text):
    return f"{text[:4]}-{text[4:6]}-{text[6:]}" if re.fullmatch(r"(19|20)\d{6}", text) else ""


def read_zip(path):
    """Tab-separated rows from the single text file inside an NHTSA zip."""
    with zipfile.ZipFile(path) as archive, archive.open(archive.namelist()[0]) as file:
        for line in file:
            yield line.decode("utf-8").rstrip("\r\n").split("\t")


def clean_vehicles(crashes):
    """Adds nhtsa_make and nhtsa_model to each crash. Returns complaints, recalls, recall_vehicles and a log."""
    crash_makes = {make_name(c["make"]) for c in crashes}
    spellings = defaultdict(Counter)  # (make, letters of model) -> spellings NHTSA uses
    known = set()                     # every make, model and year NHTSA has a complaint or recall for

    def vehicle(make, model, year):
        key = (make_name(make), letters(model))
        if key[0] in crash_makes:
            spellings[key][model.upper()] += 1
            known.add((*key, year))
        return *key, year

    complaints = {}
    for period in COMPLAINT_FILES:
        for row in read_zip(RAW / "complaints" / f"COMPLAINTS_RECEIVED_{period}.zip"):
            if row[45] != "V":
                continue
            key = vehicle(row[3], row[4], row[5])
            if key[0] in crash_makes:  # NHTSA repeats the complaint once per component
                kept = complaints.setdefault(row[1], (row, key, []))
                kept[2].append(row[11])
    recall_rows = [(row, vehicle(row[2], row[3], row[4]))
                   for row in read_zip(RAW / "recalls" / "FLAT_RCL_POST_2010.zip")]

    crash_vehicles, matched = set(), Counter()
    for crash in crashes:
        make = make_name(crash["make"])
        model = letters(MODEL_FIXES.get((make, crash["model"]), crash["model"]))
        key = (make, model, crash["model_year"])
        crash_vehicles.add(key)
        found = bool(model) and key in known
        matched[crash["system_engaged"], found] += 1
        # Robotaxis stay unlinked: a Waymo must not inherit complaints from people driving their own Jaguar.
        link = found and crash["system_engaged"] != "ADS"
        crash["nhtsa_make"] = make if link else ""
        crash["nhtsa_model"] = spellings[make, model].most_common(1)[0][0] if link else ""

    def official(key):
        return {"make": key[0], "model": spellings[key[:2]].most_common(1)[0][0], "model_year": key[2]}

    kept_complaints, masked = [], 0
    for number, (row, key, components) in complaints.items():
        if key not in crash_vehicles or not any(map(is_driver_assistance, components)):
            continue
        text, hidden = PRIVATE.subn("[removed]", squash(row[19]))
        masked += hidden
        kept_complaints.append({
            "complaint_id": number, **official(key), "incident_date": iso_date(row[7]), "received_date": iso_date(row[16]),
            "state": row[13], "crash_claimed": row[6] == "Y", "injuries_claimed": int(row[9] or 0),
            "deaths_claimed": int(row[10] or 0), "components": "; ".join(sorted({squash(c) for c in components})),
            "description": text})

    recalls, recall_vehicles = {}, {}
    for row, key in recall_rows:
        software = row[10] == "E" and row[6].upper().startswith(ADS_COMPONENT)
        if not software and not (key in crash_vehicles and is_driver_assistance(row[6])):
            continue
        recall = recalls.setdefault(row[1], {
            "recall_id": row[1], "recall_type": "Self-driving software" if software else "Driver assistance",
            "company": company_name(row[2].title() if software else row[7]), "received_date": iso_date(row[15]),
            "units_affected": row[11], "components": set(), "defect": squash(row[19]),
            "consequence": squash(row[20]), "remedy": squash(row[21])})
        recall["components"].add(squash(row[6]))
        if key in crash_vehicles:
            recall_vehicles[row[1], key] = {"recall_id": row[1], **official(key)}
    for recall in recalls.values():
        recall["components"] = "; ".join(sorted(recall["components"]))

    log = {
        "crashes_matched_to_an_nhtsa_vehicle": {s: f"{matched[s, True]} of {matched[s, True] + matched[s, False]}"
                                                for s in ("ADAS", "ADS", "Unknown")},
        "crashes_linked_by_vehicle": sum(bool(c["nhtsa_make"]) for c in crashes),
        "complaints_read_for_crash_makes": len(complaints),
        "complaints_kept": len(kept_complaints),
        "complaint_private_details_masked": masked,
        "complaints_by_make": dict(Counter(c["make"] for c in kept_complaints).most_common(5)),
        "recalls_kept": dict(Counter(r["recall_type"] for r in recalls.values())),
        "recall_vehicle_links": len(recall_vehicles),
    }
    return (sorted(kept_complaints, key=lambda c: c["complaint_id"]), sorted(recalls.values(), key=lambda r: r["recall_id"]),
            list(recall_vehicles.values()), log)
