"""Turn the raw NHTSA and DMV files into three clean CSVs plus a quality log.

crashes.csv         one row per crash (newest version, duplicate reporters merged)
disengagements.csv  one row per DMV disengagement (identical rows are kept, see DECISIONS.md)
mileage.csv         one row per vehicle per DMV reporting year
quality.json        every count removed, flagged or redacted, and a hash of each raw file
"""
import csv
import hashlib
import io
import json
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).parent
RAW, CLEAN = ROOT / "data" / "raw", ROOT / "data" / "clean"

# One display name per company. Matched on the start of the filed name, so
# "WAYMO LLC" and "Waymo LLC" agree. The filed name is always kept as well.
COMPANIES = [
    "aiMotive", "Apollo", "Apple", "Argo AI", "Aurora", "AutoX", "Beep", "BMW", "Cruise", "Didi",
    "EasyMile", "Gatik", "Ghost Autonomy", "Imagry", "Intel", "Lyft", "May Mobility", "Mercedes", "Motional", "Nissan",
    "Nuro", "NVIDIA", "Pony.ai", "Qcraft", "Qualcomm", "Deeproute.ai", "Toyota Research Institute", "Udelv",
    "Valeo", "Vueron", "Waymo", "WeRide", "Zoox",
]
RENAMED = {"woven planet": "Woven by Toyota", "woven by toyota": "Woven by Toyota", "robert bosch": "Bosch", "bosch": "Bosch"}
PERMIT_TYPOS = {"ATV069": "AVT069", "AVTD007": "AVDT007"}


def read_csv(path):
    """Rows as lists of text. Some files are UTF-8 and some are Windows-1252."""
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    rows = csv.reader(io.StringIO(text, newline=""))
    return [[squash(cell) for cell in row] for row in rows]


def squash(text):
    return re.sub(r"\s+", " ", text or "").strip()


def company_name(filed):
    lowered = filed.lower()
    for prefix, name in RENAMED.items():
        if lowered.startswith(prefix):
            return name
    return next((c for c in COMPANIES if lowered.startswith(c.lower())), filed)


# ---------- NHTSA ----------

def narrative_status(text):
    """missing, redacted (nothing useful left), partial (some business text removed) or readable.

    [XXX] marks removed personal details such as the day or street. It is so common
    that it does not count as redaction here.
    """
    if not text:
        return "missing"
    left = re.sub(r"\[?REDACTED[^\]]*\]?", " ", text)
    if left == text:
        return "readable"
    return "partial" if len(re.findall(r"\w+", left)) >= 10 else "redacted"


def latest_versions(rows):
    best = {}
    for row in rows:
        kept = best.get(row["Report ID"])
        if kept is None or int(row["Report Version"]) > int(kept["Report Version"]):
            best[row["Report ID"]] = row
    return list(best.values())


def merge_same_crash(reports):
    """Group reports by NHTSA's Same Incident ID. Returns [(main report, other reports)].

    The main report is one with a readable narrative, then the vehicle operator's own
    report, then the longest narrative. Reports without an incident ID stay separate.
    """
    groups = defaultdict(list)
    for report in reports:
        groups[report["Same Incident ID"] or "report " + report["Report ID"]].append(report)

    def preference(report):
        operator = company_name(report["Operating Entity"]) == company_name(report["Reporting Entity"])
        usable = narrative_status(report["Narrative"]) in ("readable", "partial")
        return usable, operator, len(report["Narrative"]), report["Report ID"]

    merged = []
    for group in groups.values():
        group.sort(key=preference, reverse=True)
        merged.append((group[0], group[1:]))
    return merged


def flags(row, *prefixes):
    """Join the names of all 'Y' columns that start with a prefix: 'Clear; Rain'."""
    return "; ".join(col[len(p):] for p in prefixes for col, value in row.items()
                     if col.startswith(p) and value == "Y")


def severity(text):
    if "No Inj" in text:
        return "No injuries reported"
    return text.split(" W")[0] or "Unknown"


def subject_vehicle(row, old_column, new_column):
    """Old files answer Yes/No. New files say 'Yes Subject Vehicle, No Crash Partner'."""
    if old_column in row:
        return row[old_column] or "Unknown"
    answer = row[new_column]
    match = re.search(r"(Yes|No|Unknown) Subject Vehicle", answer)
    return match.group(1) if match else answer


def month(text):
    """'MAY-2025' -> '2025-05-01'. NHTSA hides the day. JAN-1900 is a placeholder."""
    if not text or text.endswith("1900"):
        return ""
    return datetime.strptime(text.title(), "%b-%Y").date().isoformat()


def crash_row(row, others):
    speed = row["SV Precrash Speed (MPH)"]
    odd = row["Within ODD?"]
    if "Roadway Surface" in row:
        road = "; ".join(v for v in (row["Roadway Surface"], row["Roadway Description"]) if v)
    else:
        road = flags(row, "Roadway-")
    return {
        "report_id": row["Report ID"],
        "report_version": row["Report Version"],
        "other_report_ids": "; ".join(o["Report ID"] for o in others),
        "source_file": row["source_file"],
        "company": company_name(row["Reporting Entity"]),
        "reporting_entity": row["Reporting Entity"],
        "operating_entity": row["Operating Entity"],
        "make": row["Make"].upper(),
        "model": row["Model"].upper(),
        "model_year": row["Model Year"],
        "odometer_miles": row.get("Mileage", ""),
        "operator_type": row["Driver / Operator Type"],
        "system_engaged": {"ADS": "ADS", "ADAS": "ADAS"}.get(row["Automation System Engaged?"], "Unknown"),
        "engagement_status": row.get("Engagement Status", ""),
        "within_design_domain": "Redacted" if "REDACTED" in odd else odd.split(",")[0],
        "incident_month": month(row["Incident Date"]),
        "incident_time": row["Incident Time (24:00)"],
        "city": row["City"].title(),
        "state": "" if row["State"] == "UNK" else row["State"],
        "roadway_type": row["Roadway Type"],
        "roadway_conditions": road,
        "lighting": row.get("Lighting", ""),
        "weather": flags(row, "Weather - "),
        "speed_limit_mph": row.get("Posted Speed Limit (MPH)", ""),
        "speed_mph": speed if speed.isdigit() and int(speed) <= 200 else "",
        "crash_with": row["Crash With"],
        "injury_severity": severity(row["Highest Injury Severity Alleged"]),
        "vehicle_movement": row["SV Pre-Crash Movement"],
        "other_movement": row["CP Pre-Crash Movement"],
        "airbag_deployed": subject_vehicle(row, "SV Any Air Bags Deployed?", "Any Air Bags Deployed?"),
        "towed": subject_vehicle(row, "SV Was Vehicle Towed?", "Was Any Vehicle Towed?"),
        "vehicle_contact_area": flags(row, "SV Contact Area - "),
        "other_contact_area": flags(row, "CP Contact Area - "),
        "narrative_status": narrative_status(row["Narrative"]),
        "narrative": row["Narrative"],
    }


def clean_crashes():
    raw = []
    for era in ("archive", "current"):
        for kind in ("ADS", "ADAS", "OTHER"):
            header, *rows = read_csv(RAW / f"nhtsa_{era}" / f"Incident_Reports_{kind}.csv")
            raw += [dict(zip(header, row, strict=True), source_file=f"{era}_{kind}") for row in rows]
    incidents = [r for r in raw if not r["Report Type"].startswith("No New")]
    latest = latest_versions(incidents)
    merged = merge_same_crash(latest)
    crashes = sorted((crash_row(main, others) for main, others in merged), key=lambda c: c["report_id"])

    speeds = [m["SV Precrash Speed (MPH)"] for m, _ in merged]
    log = {
        "raw_rows": len(raw),
        "removed_nothing_to_report_filings": len(raw) - len(incidents),
        "removed_outdated_versions": len(incidents) - len(latest),
        "removed_duplicate_reports_of_same_crash": len(latest) - len(merged),
        "crashes": len(crashes),
        "crashes_without_incident_id": sum(not m["Same Incident ID"] for m, _ in merged),
        "merged_crashes_where_reports_disagree_on_injury": sum(
            len({severity(r["Highest Injury Severity Alleged"]) for r in [m, *o]}) > 1 for m, o in merged),
        "narratives": dict(Counter(c["narrative_status"] for c in crashes)),
        "narratives_by_system": {
            s: dict(Counter(c["narrative_status"] for c in crashes if c["system_engaged"] == s))
            for s in ("ADS", "ADAS", "Unknown")},
        "redacted_narratives_by_company": dict(Counter(
            c["company"] for c in crashes if c["narrative_status"] == "redacted").most_common(5)),
        "narratives_with_garbled_characters": sum(bool(re.search("Ã|â€", c["narrative"])) for c in crashes),
        "impossible_speeds_blanked": sum(s.isdigit() and int(s) > 200 for s in speeds),
        "placeholder_dates_blanked": sum(m["Incident Date"].endswith("1900") for m, _ in merged),
    }
    return crashes, log


# ---------- California DMV ----------

DATE_FORMATS = ("%m/%d/%Y", "%m/%d/%y", "%Y-%m-%d", "%Y.%m.%d", "%Y%m%d", "%d-%b-%y", "%d/%b/%y", "%Y/%m/%d")


def parse_date(text):
    """Companies use about ten date styles. Drop any time of day, then try each style."""
    day = text.split()[0].rstrip(".") if text else ""
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(day, fmt).date().isoformat()
        except ValueError:
            pass
    return ""


def initiator(text):
    lowered = text.lower()
    if "driver" in lowered and "av system" in lowered:
        return "Unclear"  # aiMotive filed "Test driver, AV system" for single events
    if "driver" in lowered or lowered in ("operator", "test drive"):
        return "Test driver"
    if "av system" in lowered or lowered in ("ads", "software"):
        return "AV system"
    return {"in-field retrieval": "In-field retrieval", "passenger": "Passenger"}.get(lowered, "Unclear")


def location(text):
    lowered = text.lower()
    for kind in ("Freeway", "Interstate", "Highway", "Street", "Parking facility"):
        if kind.lower() in lowered:
            return kind
    return {"express way": "Expressway", "rural road": "Rural road", "urban": "Urban"}.get(lowered, "Other")


def number(text):
    try:
        return float(text.replace(",", "").replace(" ", ""))
    except ValueError:
        return 0.0


def outside_period(event):
    """Reports run December to November. First-time filers may go back one more year."""
    year = int(event["report_year"])
    start = f"{year - 2}-01-01" if "first_time" in event["permit_type"] else f"{year - 1}-12-01"
    return bool(event["event_date"]) and not start <= event["event_date"] <= f"{year}-11-30"


def clean_dmv():
    events, vehicles, stated = [], [], Counter()
    wrong_permits = identical = total_mismatches = 0
    for path in sorted((RAW / "dmv").glob("*.csv")):
        year, name = path.stem.split("_", 1)
        permit_type, kind = name.rsplit("_", 1)
        header, *rows = read_csv(path)
        for line, row in enumerate(rows, start=2):  # line 1 is the header
            if not any(row):
                continue
            permit = PERMIT_TYPOS.get(row[1], row[1])
            company = company_name(row[0])
            if company == "Apollo" and permit == "AVT017":  # Valeo's permit; Apollo's own total matches AVT015
                permit, wrong_permits = "AVT015", wrong_permits + 1
            base = {"row_id": f"DMV-{year}-{permit_type}-{line}", "report_year": year, "permit_type": permit_type,
                    "company": company, "filed_name": row[0], "permit_number": permit}
            if kind == "disengagements":
                events.append(base | {
                    "vin": row[3], "event_date": parse_date(row[2]), "driver_present": row[5],
                    "initiated_by": initiator(row[6]), "location_type": location(row[7]), "description": row[8]})
            else:
                end = header.index("ANNUAL TOTAL")
                miles = sum(number(cell) for cell in row[4:end])
                total_mismatches += abs(miles - number(row[end])) > 1
                stated[year, permit] += int(number(row[3]))
                vehicles.append(base | {"vin": row[2], "disengagements": int(number(row[3])), "miles": round(miles, 2)})
        if kind == "disengagements":
            filled = [tuple(r[:9]) for r in rows if any(r)]
            identical += len(filled) - len(set(filled))
    counted = Counter((e["report_year"], e["permit_number"]) for e in events)
    miles_by_year = Counter()  # a year with no published driverless file is absent, not zero
    for v in vehicles:
        miles_by_year[f"{v['report_year']} {'driverless' if v['permit_type'].startswith('driverless') else 'with driver'}"] += v["miles"]
    log = {
        "disengagement_rows": len(events),
        "identical_rows_kept": identical,
        "permit_years_checked_against_company_totals": len(stated),
        "permit_years_where_rows_differ_from_total": sum(counted[k] != n for k, n in stated.items()),
        "wrong_permit_numbers_fixed": wrong_permits,
        "unreadable_dates": sum(not e["event_date"] for e in events),
        "dates_outside_reporting_period": sum(map(outside_period, events)),
        "unclear_initiator": sum(e["initiated_by"] == "Unclear" for e in events),
        "missing_descriptions": sum(not e["description"] for e in events),
        "distinct_descriptions": len({e["description"] for e in events}),
        "mileage_rows": len(vehicles),
        "mileage_rows_where_months_differ_from_annual_total": total_mismatches,
        "miles_by_year": {key: round(total) for key, total in sorted(miles_by_year.items())},
    }
    return events, vehicles, log


def write_csv(name, rows):
    with open(CLEAN / name, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def main():
    CLEAN.mkdir(parents=True, exist_ok=True)
    crashes, crash_log = clean_crashes()
    events, vehicles, dmv_log = clean_dmv()
    write_csv("crashes.csv", crashes)
    write_csv("disengagements.csv", events)
    write_csv("mileage.csv", vehicles)
    hashes = {str(p.relative_to(RAW)): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted(RAW.rglob("*.*")) if p.is_file()}
    log = {"nhtsa": crash_log, "dmv": dmv_log, "raw_file_sha256": hashes}
    (CLEAN / "quality.json").write_text(json.dumps(log, indent=2) + "\n")
    print(json.dumps({"nhtsa": crash_log, "dmv": dmv_log}, indent=2))


if __name__ == "__main__":
    main()
