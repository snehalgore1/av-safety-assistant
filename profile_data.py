"""Write DATA_PROFILE.md: columns, gaps, free text and 10 questions answered from the clean data."""
import csv
import json
import sqlite3
from pathlib import Path

from clean import CLEAN, RAW, ROOT, read_csv

FREE_TEXT = {"crashes": ["narrative"], "disengagements": ["description"], "mileage": [],
             "complaints": ["description"], "recalls": ["defect", "consequence", "remedy"], "recall_vehicles": []}

QUESTIONS = [
    ("SQL", "How many crashes with a self-driving system (ADS) engaged were reported in California each year?",
     """SELECT substr(incident_month, 1, 4) AS year, count(*) AS crashes FROM crashes
        WHERE system_engaged = 'ADS' AND state = 'CA' AND coalesce(engagement_status, '') <> 'Verified Not Engaged'
        GROUP BY year ORDER BY year"""),
    ("SQL", "How many reported crashes had a fatality, split by system type?",
     """SELECT system_engaged, count(*) AS fatal_crashes FROM crashes
        WHERE injury_severity = 'Fatality' GROUP BY system_engaged ORDER BY 2 DESC"""),
    ("SQL", "In ADS crashes, what was the automated vehicle doing most often just before impact?",
     """SELECT vehicle_movement, count(*) AS crashes FROM crashes WHERE system_engaged = 'ADS'
        GROUP BY vehicle_movement ORDER BY 2 DESC LIMIT 5"""),
    ("SQL", "What was Waymo's disengagement rate per 1,000 miles, with a test driver, in each DMV report year?",
     """SELECT report_year, sum(disengagements) AS disengagements, round(sum(miles)) AS miles,
        round(1000.0 * sum(disengagements) / sum(miles), 3) AS per_1000_miles FROM mileage
        WHERE company = 'Waymo' AND permit_type = 'driver' GROUP BY report_year ORDER BY report_year"""),
    ("SQL", "Which companies reported driverless test miles in California in report year 2024?",
     """SELECT company, round(sum(miles)) AS miles FROM mileage
        WHERE report_year = 2024 AND permit_type = 'driverless' GROUP BY company ORDER BY 2 DESC"""),
    ("Text", "Which crash narratives describe a cyclist hitting an open door?",
     """SELECT report_id, company, substr(narrative, max(1, instr(lower(narrative), 'door') - 80), 170) AS excerpt
        FROM crashes WHERE narrative LIKE '%cyclist%' AND narrative LIKE '%opened%door%' ORDER BY incident_month DESC LIMIT 3"""),
    ("Text", "Which disengagements were caused by emergency vehicles?",
     """SELECT row_id, company, substr(description, 1, 150) AS excerpt FROM disengagements
        WHERE description LIKE '%emergency vehicle%' OR description LIKE '%fire truck%' ORDER BY event_date DESC LIMIT 3"""),
    ("Text", "Which crash narratives mention an animal running into the road?",
     """SELECT report_id, company, substr(narrative, max(1, instr(lower(narrative), 'deer') - 80), 170) AS excerpt
        FROM crashes WHERE narrative LIKE '%deer%' AND narrative_status = 'readable' ORDER BY incident_month DESC LIMIT 3"""),
    ("Both", "How many ADS crashes had a serious injury or a death, and what do the narratives say happened?",
     """SELECT count(*) AS crashes, sum(narrative_status IN ('readable', 'partial')) AS with_usable_narrative,
        group_concat(CASE WHEN injury_severity = 'Fatality' THEN report_id END) AS fatal_report_ids
        FROM crashes WHERE system_engaged = 'ADS' AND injury_severity IN ('Serious', 'Fatality')"""),
    ("Both", "How often was a stopped ADS vehicle hit in the rear, and how do the reports describe it?",
     """SELECT count(*) AS crashes, min(report_id) AS example_report FROM crashes
        WHERE system_engaged = 'ADS' AND vehicle_movement = 'Stopped' AND vehicle_contact_area LIKE '%Rear%'"""),
]

NEW_SOURCE_QUESTIONS = [
    ("SQL", "Which self-driving software recalls has Waymo filed?",
     """SELECT recall_id, received_date, units_affected, substr(defect, 1, 200) AS defect FROM recalls
        WHERE company = 'Waymo' ORDER BY received_date"""),
    ("Both", "What do Tesla Model Y owners say about unexpected braking?",
     """SELECT complaint_id, model_year, substr(description, 1, 170) AS excerpt FROM complaints
        WHERE make = 'TESLA' AND model = 'MODEL Y' AND description LIKE '%phantom brak%'
        ORDER BY received_date DESC LIMIT 3"""),
    ("SQL", "Which driver-assistance recalls cover a vehicle model and year that appears in the crash reports?",
     """SELECT r.recall_id, r.company, count(*) AS vehicle_years_covered FROM recalls r
        JOIN recall_vehicles v ON v.recall_id = r.recall_id WHERE r.recall_type = 'Driver assistance'
        GROUP BY r.recall_id, r.company ORDER BY r.received_date DESC LIMIT 5"""),
]

UNANSWERABLE = [
    "Did a complaint or recall cause a particular crash? They are linked by model or company, not by event.",
    "Which model has the worst driver assistance? Complaint counts depend on how many are sold and who reports.",
    "What do Waymo's passengers complain about? Owner complaints come from people who own the car.",
    "Which company has the lowest crash rate per mile? NHTSA publishes no miles driven.",
    "What did Tesla's narratives say? Almost all are withheld as confidential business information.",
    "On what exact day or street did a crash happen? NHTSA removes both.",
    "How many disengagements did a company have in report year 2025? The DMV files are not available for download.",
    "Did the automated system cause the crash? Reports describe events and do not assign fault.",
]


def table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(str("" if v is None else v).replace("|", "/") for v in row) + " |" for row in rows]
    return "\n".join(lines) + "\n"


def load(db, name):
    with open(CLEAN / f"{name}.csv", encoding="utf-8", newline="") as file:
        header, *rows = csv.reader(file)
    numeric = {"report_year", "disengagements", "miles", "speed_mph", "speed_limit_mph", "odometer_miles", "model_year",
               "injuries_claimed", "deaths_claimed", "units_affected"}
    columns = ", ".join(f"{c} {'NUMERIC' if c in numeric else 'TEXT'}" for c in header)
    db.execute(f"CREATE TABLE {name} ({columns})")
    db.executemany(f"INSERT INTO {name} VALUES ({', '.join('?' * len(header))})",
                   [[value or None for value in row] for row in rows])
    return header, rows


def answer(db, out, number, kind, question, sql):
    cursor = db.execute(sql)
    found = cursor.fetchall()
    assert found, f"question {number} found nothing"
    out.append(f"### {number}. {question} ({kind})\n")
    out.append(table([c[0] for c in cursor.description], found))
    out.append("```sql\n" + "\n".join(line.strip() for line in sql.splitlines()) + "\n```\n")


def main():
    log = json.loads((CLEAN / "quality.json").read_text())
    db = sqlite3.connect(":memory:")
    out = ["# Data profile\n", "Written by `profile_data.py` from the downloaded files. Do not edit by hand.\n",
           "## Raw files\n"]
    out.append(table(["File", "Rows", "Columns"], [
        [str(p.relative_to(RAW)), f"{sum(any(r) for r in rows) - 1:,}", sum(bool(c) for c in rows[0])]
        for p in sorted(RAW.rglob("*.csv")) for rows in [read_csv(p)]]))
    out.append("Complaints and recalls arrive as large zip files (222 MB). They are filtered to the tables below "
               "and stay out of the list above.\n")
    out += ["## What cleaning removed, kept and flagged\n", "```json\n" + json.dumps(
        {"nhtsa": log["nhtsa"], "dmv": log["dmv"], "vehicles": log["vehicles"]}, indent=2) + "\n```\n"]
    for name in FREE_TEXT:
        header, rows = load(db, name)
        out.append(f"## Clean table: {name} ({len(rows):,} rows)\n")
        out.append("Blank means not filed, withheld, or not on that version of the form. "
                   "Answers such as `Unknown` are counted separately.\n")
        detail = []
        for i, column in enumerate(header):
            values = [r[i] for r in rows]
            blank, unknown = values.count(""), sum(v in ("Unknown", "Unclear", "Redacted") for v in values)
            example = next((v for v in values if v), "")
            detail.append([f"`{column}`", f"{blank:,} ({blank / len(rows):.0%})", f"{unknown:,}", len(set(values) - {""}),
                           "**yes**" if column in FREE_TEXT[name] else "", example[:50]])
        out.append(table(["Column", "Blank", "Unknown or withheld", "Distinct", "Free text", "Example"], detail))
    out.append("## 10 questions this data can answer\n")
    out.append("Text questions use plain keyword matching here, only to prove the information exists. "
               "It makes mistakes: question 6 also returns a motorcycle crash. Stage 3 replaces it.\n")
    for number, item in enumerate(QUESTIONS, 1):
        answer(db, out, number, *item)
    out.append("## 3 more questions from complaints and recalls\n")
    out.append("Complaints are unverified owner statements. Neither complaints nor recalls explain a particular crash.\n")
    for number, item in enumerate(NEW_SOURCE_QUESTIONS, len(QUESTIONS) + 1):
        answer(db, out, number, *item)
    out += ["## Questions it cannot answer\n", "\n".join(f"- {q}" for q in UNANSWERABLE) + "\n"]
    (ROOT / "DATA_PROFILE.md").write_text("\n".join(out), encoding="utf-8")


if __name__ == "__main__":
    main()
