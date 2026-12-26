# Data profile

Written by `profile_data.py` from the downloaded files. Do not edit by hand.

## Raw files

| File | Rows | Columns |
|---|---|---|
| dmv/2020_driver_disengagements.csv | 3,695 | 9 |
| dmv/2020_driver_mileage.csv | 650 | 17 |
| dmv/2020_first_time_disengagements.csv | 31 | 9 |
| dmv/2020_first_time_mileage.csv | 18 | 28 |
| dmv/2021_driver_disengagements.csv | 2,676 | 9 |
| dmv/2021_driver_mileage.csv | 1,174 | 17 |
| dmv/2021_driverless_disengagements.csv | 1 | 9 |
| dmv/2021_driverless_mileage.csv | 43 | 28 |
| dmv/2021_first_time_disengagements.csv | 31 | 9 |
| dmv/2021_first_time_mileage.csv | 5 | 28 |
| dmv/2022_driver_disengagements.csv | 8,216 | 9 |
| dmv/2022_driver_mileage.csv | 1,553 | 17 |
| dmv/2022_driverless_first_time_mileage.csv | 3 | 28 |
| dmv/2022_driverless_mileage.csv | 552 | 17 |
| dmv/2022_first_time_disengagements.csv | 204 | 9 |
| dmv/2022_first_time_mileage.csv | 10 | 28 |
| dmv/2023_driver_disengagements.csv | 6,562 | 9 |
| dmv/2023_driver_mileage.csv | 1,603 | 17 |
| dmv/2023_driverless_disengagements.csv | 14 | 9 |
| dmv/2023_driverless_mileage.csv | 1,225 | 17 |
| dmv/2023_first_time_disengagements.csv | 8 | 9 |
| dmv/2023_first_time_mileage.csv | 19 | 28 |
| dmv/2024_driver_disengagements.csv | 1,773 | 9 |
| dmv/2024_driver_mileage.csv | 2,819 | 17 |
| dmv/2024_driverless_disengagements.csv | 22 | 9 |
| dmv/2024_driverless_mileage.csv | 1,073 | 17 |
| dmv/2024_first_time_disengagements.csv | 29,853 | 9 |
| dmv/2024_first_time_mileage.csv | 17 | 28 |
| nhtsa_archive/Incident_Reports_ADAS.csv | 4,027 | 137 |
| nhtsa_archive/Incident_Reports_ADS.csv | 2,295 | 137 |
| nhtsa_archive/Incident_Reports_OTHER.csv | 3,598 | 137 |
| nhtsa_current/Incident_Reports_ADAS.csv | 3,229 | 116 |
| nhtsa_current/Incident_Reports_ADS.csv | 2,008 | 116 |
| nhtsa_current/Incident_Reports_OTHER.csv | 37 | 116 |

Complaints and recalls arrive as large zip files (222 MB). They are filtered to the tables below and stay out of the list above.

## What cleaning removed, kept and flagged

```json
{
  "nhtsa": {
    "raw_rows": 15194,
    "removed_nothing_to_report_filings": 3522,
    "removed_outdated_versions": 2024,
    "removed_duplicate_reports_of_same_crash": 433,
    "crashes": 9215,
    "crashes_without_incident_id": 42,
    "merged_crashes_where_reports_disagree_on_injury": 7,
    "narratives": {
      "readable": 3733,
      "redacted": 5100,
      "partial": 381,
      "missing": 1
    },
    "narratives_by_system": {
      "ADS": {
        "partial": 301,
        "readable": 3125,
        "redacted": 12
      },
      "ADAS": {
        "readable": 461,
        "redacted": 4983,
        "partial": 75,
        "missing": 1
      },
      "Unknown": {
        "readable": 147,
        "redacted": 105,
        "partial": 5
      }
    },
    "redacted_narratives_by_company": {
      "Tesla, Inc.": 5010,
      "BMW": 31,
      "Subaru of America, Inc.": 21,
      "Lucid USA, Inc.": 14,
      "Argo AI": 9
    },
    "narratives_with_garbled_characters": 14,
    "impossible_speeds_blanked": 4,
    "placeholder_dates_blanked": 1
  },
  "dmv": {
    "disengagement_rows": 53086,
    "identical_rows_kept": 32554,
    "permit_years_checked_against_company_totals": 149,
    "permit_years_where_rows_differ_from_total": 0,
    "wrong_permit_numbers_fixed": 3,
    "unreadable_dates": 0,
    "dates_outside_reporting_period": 13,
    "unclear_initiator": 58,
    "missing_descriptions": 0,
    "distinct_descriptions": 1608,
    "mileage_rows": 10764,
    "mileage_rows_where_months_differ_from_annual_total": 7,
    "miles_by_year": {
      "2020 with driver": 1993884,
      "2021 driverless": 24982,
      "2021 with driver": 4091158,
      "2022 driverless": 622259,
      "2022 with driver": 5106023,
      "2023 driverless": 3267793,
      "2023 with driver": 5801676,
      "2024 driverless": 552895,
      "2024 with driver": 3943384
    }
  },
  "vehicles": {
    "crashes_matched_to_an_nhtsa_vehicle": {
      "ADAS": "5430 of 5520",
      "ADS": "3238 of 3438",
      "Unknown": "244 of 257"
    },
    "crashes_linked_by_vehicle": 5674,
    "complaints_read_for_crash_makes": 764932,
    "complaints_kept": 10746,
    "complaint_private_details_masked": 59,
    "complaints_by_make": {
      "TESLA": 4675,
      "HONDA": 3153,
      "HYUNDAI": 450,
      "FORD": 404,
      "SUBARU": 358
    },
    "recalls_kept": {
      "Driver assistance": 20,
      "Self-driving software": 19
    },
    "recall_vehicle_links": 133
  }
}
```

## Clean table: crashes (9,215 rows)

Blank means not filed, withheld, or not on that version of the form. Answers such as `Unknown` are counted separately.

| Column | Blank | Unknown or withheld | Distinct | Free text | Example |
|---|---|---|---|---|---|
| `report_id` | 0 (0%) | 0 | 9215 |  | 10003-2932 |
| `report_version` | 0 (0%) | 0 | 7 |  | 1 |
| `other_report_ids` | 8,805 (96%) | 0 | 410 |  | 10003-2800 |
| `source_file` | 0 (0%) | 0 | 6 |  | archive_ADS |
| `company` | 0 (0%) | 0 | 63 |  | Navistar, Inc. |
| `reporting_entity` | 0 (0%) | 0 | 63 |  | Navistar, Inc. |
| `operating_entity` | 5,655 (61%) | 0 | 111 |  | BMW of North America, LLC |
| `make` | 0 (0%) | 0 | 59 |  | INTERNATIONAL |
| `model` | 5 (0%) | 0 | 264 |  | LT |
| `model_year` | 14 (0%) | 0 | 15 |  | 2022 |
| `odometer_miles` | 5,280 (57%) | 0 | 3816 |  | 56429 |
| `operator_type` | 0 (0%) | 12 | 7 |  | Consumer |
| `system_engaged` | 0 (0%) | 257 | 3 |  | Unknown |
| `engagement_status` | 4,179 (45%) | 0 | 4 |  | Verified Engaged |
| `within_design_domain` | 10 (0%) | 5,619 | 5 |  | Unknown |
| `incident_month` | 25 (0%) | 0 | 78 |  | 2021-11-01 |
| `incident_time` | 219 (2%) | 0 | 1504 |  | 19:57 |
| `city` | 196 (2%) | 0 | 2307 |  | Maxatawny Township |
| `state` | 69 (1%) | 0 | 52 |  | PA |
| `roadway_type` | 1 (0%) | 1,720 | 9 |  | Street |
| `roadway_conditions` | 1 (0%) | 1,531 | 43 |  | Dry; No Unusual Conditions |
| `lighting` | 5,037 (55%) | 849 | 7 |  | Dark - Not Lighted |
| `weather` | 1 (0%) | 862 | 27 |  | Unknown |
| `speed_limit_mph` | 5,544 (60%) | 0 | 24 |  | 25 |
| `speed_mph` | 731 (8%) | 0 | 112 |  | 55 |
| `crash_with` | 1 (0%) | 2,482 | 17 |  | Other Fixed Object |
| `injury_severity` | 0 (0%) | 5,018 | 6 |  | Unknown |
| `vehicle_movement` | 1 (0%) | 2,331 | 17 |  | Proceeding Straight |
| `other_movement` | 1,410 (15%) | 2,817 | 22 |  | Proceeding Straight |
| `airbag_deployed` | 0 (0%) | 132 | 4 |  | No |
| `towed` | 0 (0%) | 4,808 | 3 |  | Yes |
| `vehicle_contact_area` | 1 (0%) | 2,523 | 210 |  | Front |
| `other_contact_area` | 1,663 (18%) | 3,110 | 97 |  | Front Right |
| `narrative_status` | 0 (0%) | 0 | 4 |  | readable |
| `narrative` | 1 (0%) | 0 | 4118 | **yes** | This vehicle is equipped with Lane Keep Assist fea |
| `nhtsa_make` | 3,541 (38%) | 0 | 37 |  | INTERNATIONAL |
| `nhtsa_model` | 3,541 (38%) | 0 | 155 |  | LT |

## Clean table: disengagements (53,086 rows)

Blank means not filed, withheld, or not on that version of the form. Answers such as `Unknown` are counted separately.

| Column | Blank | Unknown or withheld | Distinct | Free text | Example |
|---|---|---|---|---|---|
| `row_id` | 0 (0%) | 0 | 53086 |  | DMV-2020-driver-2 |
| `report_year` | 0 (0%) | 0 | 5 |  | 2020 |
| `permit_type` | 0 (0%) | 0 | 3 |  | driver |
| `company` | 0 (0%) | 0 | 40 |  | aiMotive |
| `filed_name` | 0 (0%) | 0 | 84 |  | AImotive Inc. |
| `permit_number` | 0 (0%) | 0 | 42 |  | AVT036 |
| `vin` | 0 (0%) | 0 | 832 |  | JTDKN3DU2A5101201 |
| `event_date` | 0 (0%) | 0 | 1497 |  | 2019-12-02 |
| `driver_present` | 0 (0%) | 37 | 3 |  | Yes |
| `initiated_by` | 0 (0%) | 58 | 5 |  | Test driver |
| `location_type` | 0 (0%) | 0 | 9 |  | Freeway |
| `description` | 0 (0%) | 0 | 1608 | **yes** | The test vehicle's software recommended an incorre |

## Clean table: mileage (10,764 rows)

Blank means not filed, withheld, or not on that version of the form. Answers such as `Unknown` are counted separately.

| Column | Blank | Unknown or withheld | Distinct | Free text | Example |
|---|---|---|---|---|---|
| `row_id` | 0 (0%) | 0 | 10764 |  | DMV-2020-driver-miles-2 |
| `report_year` | 0 (0%) | 0 | 5 |  | 2020 |
| `permit_type` | 0 (0%) | 0 | 4 |  | driver |
| `company` | 0 (0%) | 0 | 42 |  | aiMotive |
| `filed_name` | 0 (0%) | 0 | 92 |  | AImotive Inc. |
| `permit_number` | 0 (0%) | 0 | 49 |  | AVT036 |
| `vin` | 0 (0%) | 0 | 3787 |  | JTDKN3DU2A5101201 |
| `disengagements` | 0 (0%) | 0 | 150 |  | 25 |
| `miles` | 0 (0%) | 0 | 5945 |  | 543.0 |

## Clean table: complaints (10,746 rows)

Blank means not filed, withheld, or not on that version of the form. Answers such as `Unknown` are counted separately.

| Column | Blank | Unknown or withheld | Distinct | Free text | Example |
|---|---|---|---|---|---|
| `complaint_id` | 0 (0%) | 0 | 10746 |  | 10864837 |
| `make` | 0 (0%) | 0 | 36 |  | CHRYSLER |
| `model` | 0 (0%) | 0 | 136 |  | PACIFICA |
| `model_year` | 0 (0%) | 0 | 15 |  | 2017 |
| `incident_date` | 0 (0%) | 0 | 2338 |  | 2016-05-02 |
| `received_date` | 0 (0%) | 0 | 2134 |  | 2016-05-13 |
| `state` | 0 (0%) | 0 | 54 |  | IA |
| `crash_claimed` | 0 (0%) | 0 | 2 |  | False |
| `injuries_claimed` | 0 (0%) | 0 | 11 |  | 0 |
| `deaths_claimed` | 0 (0%) | 0 | 4 |  | 0 |
| `components` | 0 (0%) | 0 | 764 |  | FORWARD COLLISION AVOIDANCE; STEERING |
| `description` | 0 (0%) | 7 | 10701 | **yes** | MY LOCAL DEALER (CONFIRMED BY FCA LLC) HAS TOLD ME |

## Clean table: recalls (39 rows)

Blank means not filed, withheld, or not on that version of the form. Answers such as `Unknown` are counted separately.

| Column | Blank | Unknown or withheld | Distinct | Free text | Example |
|---|---|---|---|---|---|
| `recall_id` | 0 (0%) | 0 | 39 |  | 18V332000 |
| `recall_type` | 0 (0%) | 0 | 2 |  | Driver assistance |
| `company` | 0 (0%) | 0 | 17 |  | Chrysler (FCA US LLC) |
| `received_date` | 0 (0%) | 0 | 38 |  | 2018-05-17 |
| `units_affected` | 0 (0%) | 0 | 37 |  | 4815661 |
| `components` | 0 (0%) | 0 | 17 |  | VEHICLE SPEED CONTROL:CRUISE CONTROL |
| `defect` | 0 (0%) | 0 | 39 | **yes** | Chrysler (FCA US LLC) is recalling certain 2014-20 |
| `consequence` | 0 (0%) | 0 | 38 | **yes** | If the vehicle maintains its speed or accelerates  |
| `remedy` | 0 (0%) | 0 | 39 | **yes** | Chrysler will notify owners, and dealers will insp |

## Clean table: recall_vehicles (133 rows)

Blank means not filed, withheld, or not on that version of the form. Answers such as `Unknown` are counted separately.

| Column | Blank | Unknown or withheld | Distinct | Free text | Example |
|---|---|---|---|---|---|
| `recall_id` | 0 (0%) | 0 | 22 |  | 18V332000 |
| `make` | 0 (0%) | 0 | 14 |  | CHRYSLER |
| `model` | 0 (0%) | 0 | 23 |  | PACIFICA |
| `model_year` | 0 (0%) | 0 | 14 |  | 2017 |

## 10 questions this data can answer

Text questions use plain keyword matching here, only to prove the information exists. It makes mistakes: question 6 also returns a motorcycle crash. Stage 3 replaces it.

### 1. How many crashes with a self-driving system (ADS) engaged were reported in California each year? (SQL)

| year | crashes |
|---|---|
| 2021 | 46 |
| 2022 | 108 |
| 2023 | 168 |
| 2024 | 327 |
| 2025 | 619 |
| 2026 | 640 |

```sql
SELECT substr(incident_month, 1, 4) AS year, count(*) AS crashes FROM crashes
WHERE system_engaged = 'ADS' AND state = 'CA' AND coalesce(engagement_status, '') <> 'Verified Not Engaged'
GROUP BY year ORDER BY year
```

### 2. How many reported crashes had a fatality, split by system type? (SQL)

| system_engaged | fatal_crashes |
|---|---|
| ADAS | 76 |
| Unknown | 14 |
| ADS | 3 |

```sql
SELECT system_engaged, count(*) AS fatal_crashes FROM crashes
WHERE injury_severity = 'Fatality' GROUP BY system_engaged ORDER BY 2 DESC
```

### 3. In ADS crashes, what was the automated vehicle doing most often just before impact? (SQL)

| vehicle_movement | crashes |
|---|---|
| Stopped | 1533 |
| Proceeding Straight | 1131 |
| Parked | 271 |
| Making Left Turn | 148 |
| Making Right Turn | 107 |

```sql
SELECT vehicle_movement, count(*) AS crashes FROM crashes WHERE system_engaged = 'ADS'
GROUP BY vehicle_movement ORDER BY 2 DESC LIMIT 5
```

### 4. What was Waymo's disengagement rate per 1,000 miles, with a test driver, in each DMV report year? (SQL)

| report_year | disengagements | miles | per_1000_miles |
|---|---|---|---|
| 2020 | 21 | 628838.0 | 0.033 |
| 2021 | 292 | 2325843.0 | 0.126 |
| 2022 | 170 | 2900145.0 | 0.059 |
| 2023 | 212 | 3669964.0 | 0.058 |
| 2024 | 244 | 2389565.0 | 0.102 |

```sql
SELECT report_year, sum(disengagements) AS disengagements, round(sum(miles)) AS miles,
round(1000.0 * sum(disengagements) / sum(miles), 3) AS per_1000_miles FROM mileage
WHERE company = 'Waymo' AND permit_type = 'driver' GROUP BY report_year ORDER BY report_year
```

### 5. Which companies reported driverless test miles in California in report year 2024? (SQL)

| company | miles |
|---|---|
| Waymo | 516572.0 |
| Zoox | 35683.0 |
| WeRide | 471.0 |
| Nuro | 169.0 |

```sql
SELECT company, round(sum(miles)) AS miles FROM mileage
WHERE report_year = 2024 AND permit_type = 'driverless' GROUP BY company ORDER BY 2 DESC
```

### 6. Which crash narratives describe a cyclist hitting an open door? (Text)

| report_id | company | excerpt |
|---|---|---|
| 30270-14232 | Waymo |  at the intersection with [XXX] when a Waymo AV passenger opened the rear right door of the Waymo AV. At the same time, a cyclist was approaching from the rear in the bic |
| 30270-11496 | Waymo | onary passenger car, a passenger in the passenger car opened the rear left side door and the motorcycle made contact with the open rear left side door of the passenger ca |
| 30270-11205 | Waymo | the Waymo AV to the right, a Waymo AV passenger opened the front passenger side door and the front passenger side door of the Waymo AV made contact with the cyclist. The  |

```sql
SELECT report_id, company, substr(narrative, max(1, instr(lower(narrative), 'door') - 80), 170) AS excerpt
FROM crashes WHERE narrative LIKE '%cyclist%' AND narrative LIKE '%opened%door%' ORDER BY incident_month DESC LIMIT 3
```

### 7. Which disengagements were caused by emergency vehicles? (Text)

| row_id | company | excerpt |
|---|---|---|
| DMV-2024-first_time-8263 | Beep | Test driver yielded the right of way to an emergency vehicle. Test driver allowed the emergency vehicle to pass safely and re-engaged autonomy. Root c |
| DMV-2024-first_time-8012 | Beep | Test driver yielded the right of way to an emergency vehicle. Test driver allowed the emergency vehicle to pass safely and re-engaged autonomy. Root c |
| DMV-2024-first_time-7992 | Beep | Test driver yielded the right of way to an emergency vehicle. Test driver allowed the emergency vehicle to pass safely and re-engaged autonomy. Root c |

```sql
SELECT row_id, company, substr(description, 1, 150) AS excerpt FROM disengagements
WHERE description LIKE '%emergency vehicle%' OR description LIKE '%fire truck%' ORDER BY event_date DESC LIMIT 3
```

### 8. Which crash narratives mention an animal running into the road? (Text)

| report_id | company | excerpt |
|---|---|---|
| 540-17718 | General Motors, LLC | the time of the crash. An OnStar audio recording indicates the vehicle struck a deer. System Data indicates that Super Cruise state changed to Disabled/Not Ready 2 second |
| 540-17446 | General Motors, LLC | crash. According to the OnStar audio recordings, the driver stated she struck a deer, no other vehicles were involved, and that she was not injured. System Data indicates |
| 540-17673 | General Motors, LLC |  crash. According to the OnStar audio recordings, the driver stated he struck a deer and that he and his wife had stomach pain. System Data indicates that Super Cruise st |

```sql
SELECT report_id, company, substr(narrative, max(1, instr(lower(narrative), 'deer') - 80), 170) AS excerpt
FROM crashes WHERE narrative LIKE '%deer%' AND narrative_status = 'readable' ORDER BY incident_month DESC LIMIT 3
```

### 9. How many ADS crashes had a serious injury or a death, and what do the narratives say happened? (Both)

| crashes | with_usable_narrative | fatal_report_ids |
|---|---|---|
| 17 | 17 | 30270-11713,30270-16196,30270-9724 |

```sql
SELECT count(*) AS crashes, sum(narrative_status IN ('readable', 'partial')) AS with_usable_narrative,
group_concat(CASE WHEN injury_severity = 'Fatality' THEN report_id END) AS fatal_report_ids
FROM crashes WHERE system_engaged = 'ADS' AND injury_severity IN ('Serious', 'Fatality')
```

### 10. How often was a stopped ADS vehicle hit in the rear, and how do the reports describe it? (Both)

| crashes | example_report |
|---|---|
| 1074 | 13781-11507 |

```sql
SELECT count(*) AS crashes, min(report_id) AS example_report FROM crashes
WHERE system_engaged = 'ADS' AND vehicle_movement = 'Stopped' AND vehicle_contact_area LIKE '%Rear%'
```

## 3 more questions from complaints and recalls

Complaints are unverified owner statements. Neither complaints nor recalls explain a particular crash.

### 11. Which self-driving software recalls has Waymo filed? (SQL)

| recall_id | received_date | units_affected | defect |
|---|---|---|---|
| 24E013000 | 2024-02-13 | 444 | Waymo LLC (Waymo) is recalling certain 5th Generation Automated Driving Systems (ADS) with software versions released prior to December 20, 2023. The ADS systems may inaccurately predict the movement  |
| 24E049000 | 2024-06-10 | 672 | Waymo LLC (Waymo) is recalling certain 5th Generation Automated Driving Systems (ADS) with software versions released prior to May 29, 2024 and map software released prior to June 4, 2024. The ADS sys |
| 25E034000 | 2025-05-12 | 1212 | Waymo LLC (Waymo) is recalling certain 5th Generation Automated Driving Systems (ADS) with software versions released prior to the November 7, 2024 software release. The software may cause the vehicle |
| 25E084000 | 2025-12-08 | 3067 | Waymo LLC (Waymo) is recalling certain 5th Generation Automated Driving Systems (ADS) operating a software version prior to the November 5, 2025 release. The software may cause the vehicle to pass a s |
| 26E026000 | 2026-05-01 | 3791 | Waymo LLC (Waymo) is recalling certain 5th and 6th Generation Automated Driving Systems (ADS). The software may allow the vehicle to slow and then drive into standing water on higher speed roadways. |
| 26E035000 | 2026-06-12 | 3871 | Waymo LLC (Waymo) is recalling certain 5th Generation Automated Driving Systems (ADS). The software may allow the vehicle to enter a closed freeway construction zone and continue driving at speed. |
| 26E086000 | 2026-11-20 | 4488 | Waymo LLC (Waymo) is recalling certain 5th Generation and 6th Generation Automated Driving Systems (ADS). The software may allow the vehicle to enter a closed freeway lane and continue driving at spee |
| 26E087000 | 2026-11-20 | 4488 | Waymo LLC (Waymo) is recalling certain 5th Generation and 6th Generation Automated Driving Systems (ADS) operating a software version prior to the September 17, 2026 release. The vehicle may fail to r |

```sql
SELECT recall_id, received_date, units_affected, substr(defect, 1, 200) AS defect FROM recalls
WHERE company = 'Waymo' ORDER BY received_date
```

### 12. What do Tesla Model Y owners say about unexpected braking? (Both)

| complaint_id | model_year | excerpt |
|---|---|---|
| 11785890 | 2021 | The contact owns a 2021 Tesla Model Y. The contact stated that while driving 55 MPH with the Self Driving Mode activated, the message "Camera View Obstructed " was displa |
| 11784514 | 2026 | The contact owns a 2026 Tesla Model Y. The contact stated that while driving at approximately 30–31 MPH with the Full Self-Driving feature activated in the daytime, the v |
| 11780953 | 2026 | Since installing software update 2026.38.6.11 with FSD (Supervised) v15.0.1, my 2026 Tesla Model Y Long Range (Hardware 4) has phantom braked twice in two days while FSD  |

```sql
SELECT complaint_id, model_year, substr(description, 1, 170) AS excerpt FROM complaints
WHERE make = 'TESLA' AND model = 'MODEL Y' AND description LIKE '%phantom brak%'
ORDER BY received_date DESC LIMIT 3
```

### 13. Which driver-assistance recalls cover a vehicle model and year that appears in the crash reports? (SQL)

| recall_id | company | vehicle_years_covered |
|---|---|---|
| 26V744000 | PACCAR Incorporated | 1 |
| 26V316000 | Hyundai Motor America | 3 |
| 26V165000 | Ford Motor Company | 4 |
| 25V585000 | Rivian Automotive, LLC | 2 |
| 25V559000 | VinFast Auto, LLC | 2 |

```sql
SELECT r.recall_id, r.company, count(*) AS vehicle_years_covered FROM recalls r
JOIN recall_vehicles v ON v.recall_id = r.recall_id WHERE r.recall_type = 'Driver assistance'
GROUP BY r.recall_id, r.company ORDER BY r.received_date DESC LIMIT 5
```

## Questions it cannot answer

- Did a complaint or recall cause a particular crash? They are linked by model or company, not by event.
- Which model has the worst driver assistance? Complaint counts depend on how many are sold and who reports.
- What do Waymo's passengers complain about? Owner complaints come from people who own the car.
- Which company has the lowest crash rate per mile? NHTSA publishes no miles driven.
- What did Tesla's narratives say? Almost all are withheld as confidential business information.
- On what exact day or street did a crash happen? NHTSA removes both.
- How many disengagements did a company have in report year 2025? The DMV files are not available for download.
- Did the automated system cause the crash? Reports describe events and do not assign fault.
