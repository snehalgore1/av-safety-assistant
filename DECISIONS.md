# Decisions

Each entry has the same shape so it can be explained out loud: the problem, the options, the choice and why,
the weak spot, and the pushback to expect. Every number comes from `data/clean/quality.json` or `DATA_PROFILE.md`.

## Stage 1: data

### 1. Use DMV data through report year 2024 only
- **Problem:** The DMV announced its 2025 reports in February 2026, but its reports page now returns "Page not found" and the files are not in the site's file index.
- **Options:** Copy the files from a third-party site, wait for the DMV, or stop at 2024.
- **Choice:** Stop at 2024 and have the app say it has no 2025 DMV data. The app's value is trust in its sources, and a copy cannot be checked against the original.
- **Weak spot:** The two sources cover different periods. NHTSA runs to November 2026 and the DMV to November 2024.
- **Pushback: "Isn't your data stale?"** Yes, for disengagements. I chose a known gap over an unverified copy. Adding 2025 means adding files to one list in `download.py`.

### 2. Count one row per crash, not one row per report
- **Problem:** The NHTSA files hold 15,194 rows but only 9,215 distinct crashes. Counting rows would overstate crashes by 65%.
- **What was removed:** 3,522 "nothing to report" filings, 2,024 outdated versions, and 433 extra reports of a crash already reported by someone else (often Waymo and its operations contractor Transdev, or Cruise and GM).
- **Options:** Keep every row, match crashes by place and time, or use NHTSA's own `Same Incident ID`.
- **Choice:** Keep the highest version of each report, then group by `Same Incident ID`. NHTSA builds that ID from the full details, which the public file hides, so it beats any guess I could make.
- **Weak spot:** 42 crashes have no incident ID and stay separate, so a few duplicates may remain. A wrong NHTSA ID would also carry through: one pair of Waymo reports shares an ID although the times are 13 minutes apart.
- **Pushback: "Why not fuzzy matching?"** I looked. The same car often has two real crashes in one month in one city, so fuzzy matching would merge separate crashes.

### 3. Which report speaks for a merged crash
- **Choice:** Prefer a report with a usable narrative, then the vehicle operator's own report, then the longest narrative. The other report IDs are kept in `other_report_ids`.
- **Why:** The app must cite a report that a reader can open and learn from.
- **Weak spot:** In 7 of the 410 merged crashes the reports disagree on injury severity. The app shows only the main report's answer.
- **Pushback: "Why not take the worst injury?"** Then the cited report would not support the answer. I count the disagreements instead of hiding them.

### 4. Do NOT remove identical DMV rows
- **Problem:** 32,554 of 53,086 disengagement rows are exact copies of another row. They look like duplicates.
- **Check:** Each company also files its own total. The row counts match those totals in all 149 company-permit-years, but only with the identical rows kept.
- **Choice:** Keep them. Many companies file the date without a time and reuse stock descriptions, so two real events on one day look the same.
- **Weak spot:** If a company double-counted in both files, this check cannot see it.
- **Pushback: "Isn't removing duplicates standard?"** Only when a duplicate is an error. Here it would have deleted 61% of real events.

### 5. Never offer a crash rate per mile
- **Problem:** People will ask which company is safest.
- **Fact:** NHTSA publishes no miles driven. Its older files have a `Mileage` column, but that is the car's odometer. It is renamed `odometer_miles` so that neither a person nor the language model mistakes it for exposure.
- **Choice:** Rates per mile only for DMV disengagements, where miles exist. The DMV also says its reports are not meant for comparing companies, so the app must show that warning.
- **Weak spot:** DMV miles are California testing only. Commercial robotaxi trips under a deployment permit are not included.
- **Pushback: "Couldn't you divide NHTSA crashes by DMV miles?"** No. They cover different places, dates and types of driving, so the result would look precise and mean nothing.

### 6. Label narratives as readable, partial, redacted or missing
- **Fact:** 5,100 of 9,215 narratives are fully redacted, and Tesla filed 5,010 of those. Another 381 are partial and 1 is missing. For self-driving (ADS) crashes only 12 of 3,438 are redacted.
- **Choice:** Store the status next to the text. `[XXX]`, which hides personal details such as the day, does not count as redacted because the story is still readable.
- **Why it matters:** Text search mostly sees ADS crashes. Without this label the app could imply that Tesla crashes "don't mention" something, when the text is simply hidden.
- **Weak spot:** "At least 10 words left" is a simple cut-off for calling a narrative partial.

### 7. Combine the old and new NHTSA forms
- **Problem:** The form changed in June 2025: 137 columns before, 116 after, with different wording.
- **Choice:** One table with shared names. Fields found on only one form, such as lighting and speed limit, stay blank for the other.
- **Weak spot:** Reporting rules changed too, so a jump in crashes after June 2025 may come from the rules or more driving, not from worse safety. Trend answers need that warning.

### 8. Make our own row IDs for DMV records
- **Problem:** Answers must cite a report ID, and DMV rows have none.
- **Choice:** File name plus line number, such as `DMV-2023-driver-1250`. Anyone can open the file at that row and check. For multi-line rows it is the record number, not the text-editor line.
- **Weak spot:** It is our ID, not an official one, and the app must say so.

### 9. Correct as little as possible, and log it
- Three Apollo rows were filed under Valeo's permit number. Apollo's own total proves where they belong, so they were moved.
- Two permit numbers with swapped letters were fixed.
- Four impossible speeds (785 to 925 mph) and one 1900 placeholder date were blanked, not guessed.
- 13 DMV dates fall outside their reporting period and 14 narratives have garbled characters. Both are left as filed.
- **Rule:** Fix a value only when another official field proves the right answer. Otherwise blank it or leave it, and count it.

### 10. Plain Python, no pandas
- **Choice:** The standard library `csv` module. The data is about 70,000 rows and cleans in seconds, and there is less to install in a slim Docker image.
- **Tradeoff:** Slightly more code for grouping. At millions of rows I would switch.

### 11. Commit the clean data, not the raw files
- **Problem:** NHTSA replaces its files every month under the same address, so a later download gives different numbers and would break the evals.
- **Choice:** Commit `data/clean` (about 20 MB) and record a SHA-256 fingerprint of every raw file. Raw files stay out of Git.
- **Weak spot:** Refreshing the data is a manual step, and eval answers must be recomputed with it.
