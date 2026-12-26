"""Download the raw files from the official NHTSA and California DMV sites.

Stops at the first failure and names the file to fetch by hand.
"""
import sys
import urllib.request
from pathlib import Path

RAW = Path(__file__).parent / "data" / "raw"
NHTSA = "https://static.nhtsa.gov/odi/ffdd/sgo-2021-01/"
DMV = "https://www.dmv.ca.gov/portal/file/"
NHTSA_VEHICLES = {
    "complaints/COMPLAINTS_RECEIVED_2015-2019.zip": "cmpl/COMPLAINTS_RECEIVED_2015-2019.zip",
    "complaints/COMPLAINTS_RECEIVED_2020-2024.zip": "cmpl/COMPLAINTS_RECEIVED_2020-2024.zip",
    "complaints/COMPLAINTS_RECEIVED_2025-2026.zip": "cmpl/COMPLAINTS_RECEIVED_2025-2026.zip",
    "complaints/CMPL.txt": "cmpl/CMPL.txt",
    "recalls/FLAT_RCL_POST_2010.zip": "rcl/FLAT_RCL_POST_2010.zip",
    "recalls/RCL.txt": "rcl/RCL.txt",
}

# (year, permit type) -> (disengagement slug, mileage slug). Slugs are irregular on
# the DMV site, so they are listed as published. 2020 and 2022 lack some driverless files.
DMV_FILES = {
    ("2020", "driver"): ("2020-autonomous-vehicle-disengagement-reports-csv", "2020-autonomous-mileage-reports-csv"),
    ("2020", "first_time"): ("2019-20-autonomous-vehicle-disengagement-reports-csv", "2019-20-autonomous-mileage-reports-csv"),
    ("2021", "driver"): ("2021-autonomous-vehicle-disengagement-reports-csv", "2021-autonomous-mileage-reports-csv"),
    ("2021", "first_time"): ("2020-21-autonomous-vehicle-disengagement-reports-csvfirst-time-filers-csv", "2020-21-autonomous-mileage-reports-csvfirst-time-filers"),
    ("2021", "driverless"): ("2020-21-autonomous-vehicle-disengagement-reports-csvdriverless-csv", "2021-21-autonomous-mileage-reports-csvdriverless-csv"),
    ("2022", "driver"): ("2022-autonomous-vehicle-disengagement-reports-csv", "2022-autonomous-mileage-reports-csv"),
    ("2022", "first_time"): ("2021-22-autonomous-vehicle-disengagement-reports-csv-first-time-filers", "2021-22-autonomous-mileage-reports-csv-first-time-filers"),
    ("2022", "driverless"): (None, "2022-autonomous-mileage-reports-csv-driverless"),
    ("2022", "driverless_first_time"): (None, "2021-22-autonomous-mileage-reports-csv-driverless"),
    ("2023", "driver"): ("2023-autonomous-vehicle-disengagement-reports-csv", "2023-autonomous-mileage-reports-csv"),
    ("2023", "first_time"): ("2022-23-autonomous-vehicle-disengagement-reports-csvfirst-time-filers", "2022-23-autonomous-mileage-reports-csvfirst-time-filers"),
    ("2023", "driverless"): ("2023-autonomous-vehicle-disengagement-reports-csvdriverless", "2023-autonomous-mileage-reports-csvdriverless"),
    ("2024", "driver"): ("2024-autonomous-vehicle-disengagement-reports-csv", "2024-autonomous-mileage-reports-csv"),
    ("2024", "first_time"): ("2023-24-autonomous-vehicle-disengagement-reports-csvfirst-time-filers", "2023-24-autonomous-mileage-reports-csvfirst-time-filers"),
    ("2024", "driverless"): ("2024-autonomous-vehicle-disengagement-reports-csvdriverless", "2024-autonomous-mileage-reports-csvdriverless"),
}


def sources():
    for folder, prefix in (("nhtsa_current", ""), ("nhtsa_archive", "Archive-2021-2025/")):
        for name in ("Incident_Reports_ADS.csv", "Incident_Reports_ADAS.csv",
                     "Incident_Reports_OTHER.csv", "Data_Element_Definitions.pdf"):
            yield f"{folder}/{name}", f"{NHTSA}{prefix}SGO-2021-01_{name}"
    for (year, permit), slugs in DMV_FILES.items():
        for kind, slug in zip(("disengagements", "mileage"), slugs):
            if slug:
                yield f"dmv/{year}_{permit}_{kind}.csv", f"{DMV}{slug}/"
    for name, path in NHTSA_VEHICLES.items():
        yield name, f"https://static.nhtsa.gov/odi/ffdd/{path}"


def main():
    for name, url in sources():
        path = RAW / name
        if path.exists():
            continue
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(request, timeout=60) as response:
                body = response.read()
            expected = {".pdf": b"%PDF", ".zip": b"PK"}.get(path.suffix, b"")
            if not body or b"<html" in body[:2000].lower() or not body.startswith(expected):
                raise ValueError("the server did not return the expected file")
        except (OSError, ValueError) as error:
            sys.exit(f"DOWNLOAD FAILED: {name}\n  from {url}\n  {error}\nSave it by hand as {path}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        print(f"{len(body):>9,}  {name}")


if __name__ == "__main__":
    main()
