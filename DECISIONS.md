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
- **Choice:** Commit `data/clean` (about 29 MB) and record a SHA-256 fingerprint of every raw file. Raw files stay out of Git.
- **Weak spot:** Refreshing the data is a manual step, and eval answers must be recomputed with it.

## Stage 2: database and safe SQL

### 12. Let the database enforce safety, not the prompt
- **Problem:** In stage 4 a language model will write SQL. It can be wrong, or be tricked by text inside a report.
- **Options:** Tell the model to behave, check the SQL text, or limit what the database login can do.
- **Choice:** Layers, strongest first: a login that can only SELECT, a read-only transaction, a 5 second limit, a 200 row limit, and a wrapper that is only valid around a single SELECT.
- **Why:** Prompts and text checks can be fooled. A login without write permission cannot delete data whatever the SQL says. The tests prove this by switching read-only mode off and trying to write anyway.
- **Weak spot:** The reader can still run a slow or wide query within the limits. That affects speed, not data.
- **Pushback: "Why not only allow pre-written queries?"** Safer, but it could only answer questions I thought of in advance.

### 13. Always return the SQL, sources and warnings with the rows
- **Choice:** `safe_sql.run()` returns them together. Source labels come from the tables the query names, and the warnings are fixed text.
- **Why:** If the model wrote the labels it could forget or invent them.
- **Weak spot:** Warnings are generous, so some appear when they are barely needed.

### 14. Postgres 17 in Docker, rebuilt from files
- **Choice:** The official pgvector image (171 MB download), reachable only from this Mac, on port 5433 to avoid clashing with another Postgres. `load.py` rebuilds everything in one transaction, so a failed load changes nothing.
- **Alternative:** Migrations and incremental updates. Not worth it for data that loads in about 4 seconds.
- **Weak spot:** Every refresh replaces everything.

### 15. Descriptions live in the database
- Table and column comments hold the traps, such as "odometer, NOT miles driven". The stage 4 agent will read the same comments, so there is one place to keep correct.

## Stage 2b: owner complaints and recalls

### 16. Check the join before building it
- **Result:** 92.0% of crashes match on names as filed. With spelling fixes and a list of 38 model-name fixes, 8,912 of 9,215 (96.7%) match.
- **By type:** 5,430 of 5,520 driver-assistance crashes match, but Tesla is 4,918 of those 5,520. Without Tesla it is about 85% before the model-name list.
- **Rule:** A fix is allowed only when it has one possible meaning. "GMC Sierra" could be a 1500 or a 2500, so those crashes stay unlinked.
- **Pushback: "Why not let an AI match the names?"** The list is short, readable and testable. A wrong guess would link a crash to the wrong car.

### 17. Link self-driving crashes by company, not by car
- **Problem:** NHTSA files Waymo's recalls under make "WAYMO", model "5TH GENERATION ADS", with no year. A vehicle join finds none of them. It would also attach complaints from private Jaguar owners to Waymo robotaxis.
- **Choice:** ADS crashes have blank `nhtsa_make` and `nhtsa_model`, so that join is impossible. They reach recalls through `company`.
- **Weak spot:** A company match is broad. It does not say the crashed car ran the recalled software.

### 18. Keep complaints by NHTSA category, not by keyword
- **Problem:** There are about 78,000 general "steering" complaints, and most are about mechanical parts.
- **Choice:** Keep NHTSA's categories for automatic braking, assisted steering, lane keeping and cruise control. That leaves 10,746 complaints and 39 recalls. Warning-only and blind-spot categories are out because they never control the car.
- **Alternative tested:** Keywords added about 1,500 more, but roughly 6 of 14 sampled were off topic, such as "the car was not on Autopilot".
- **Weak spot:** Owners choose the category. I read 30 random kept complaints and about 23 were clearly on topic. That is a small sample judged by one reader, not a measured accuracy.

### 19. Separate tables, and refuse side-by-side complaint counts
- **Choice:** Complaints, recalls and crashes have their own tables and labels. `safe_sql` refuses queries that count complaints or recalls across makes, models or companies. Counts for one vehicle are allowed.
- **Why:** Tesla and Honda are 73% of these complaints. That could reflect sales and reporting habits as much as defects.
- **Weak spot:** The refusal reads the SQL text, so an unusual query could get past it. The agent prompt and evals must cover it too.
- **Pushback: "Isn't refusing unhelpful?"** The app can still show what owners say about one car. It only refuses the ranking the data cannot support.

### 20. Remove private details from complaints
- VINs, owners' cities and dealer contacts are not stored. 59 phone numbers, emails or VINs inside the text were masked, mostly dealership phone numbers.
- **Weak spot:** Dealer street addresses written into the text remain. They are already public in NHTSA's file.

## Stage 3: search

### 21. Free tiers only, and no tricks to stretch them
- **Rule:** Billing stays off for every model service.
- **Problem:** Gemini Embedding's free limit is not published. A forum post gives 1,000 a day for the older model, which would mean about 17 days for our text.
- **Options:** Several API keys, embedding only part of the text, or another free provider.
- **Choice:** EmbeddingGemma 2 on Cloudflare. All 16,511 different texts took about 4 minutes of running time, at 768 numbers per text. Google's terms forbid getting around limits, so using several projects or accounts was out.
- **Weak spot:** It is a small model and has not been compared with Gemini on this data. The provider and model names are in `.env`, but a new provider still needs its request format added in `embeddings.py`.

### 22. One report, one vector
- **Alternative:** Split long reports into chunks.
- **Why not:** The longest text is 3,568 characters and the model accepts 8,192 tokens, so everything fits. A search result is then always a whole report with one ID to cite.
- **Title:** Each text starts with facts such as company, city and month, because narratives often leave them out.
- **Disengagements:** 53,086 rows contain only 1,628 different company and description pairs. Those are stored once with a count, so one repeated sentence cannot fill the results.

### 23. Weight rare words in keyword search
- **Problem:** Postgres's built-in ranking treats every word alike. "Vehicle" is in 10,860 documents and "Barbara" is in 12, but both counted the same.
- **Choice:** Add up the rarity of each matching word (inverse document frequency), using a small table of word counts.
- **Result:** On 13 questions, the right report came first 8 times instead of once. A typical search went from about 120 ms to 65 ms.
- **Weak spot:** It ignores how often a word repeats and how long a report is. Full BM25 handles both but needs another extension.

### 24. Merge by place, not by score
- **Problem:** Keyword scores and vector distances are on different scales.
- **Choice:** Reciprocal rank fusion. Each method gives a report 1/(60 + its place), and the two are added. 60 is the usual constant, and I did not tune it.
- **Weak spot:** A report that only one method finds drops in the merged list. See the next entry.

### 25. Report the check even though hybrid did not win

| 13 reworded questions | Right report first | In the top 8 |
|---|---|---|
| Hybrid | 7 | 9 |
| Vector | 4 | 6 |
| Keyword | 8 | 11 |

- **Why not switch to keyword now:** I wrote the questions while looking at the reports, so they share words with them. That favors keyword search. 13 questions are also too few. Stage 5 decides with 60 questions and a held-out set.
- **Also strict:** Only one report counts as right, even when another report describes a nearly identical event.
- **Repeat it:** `uv run --env-file .env python quick_check.py`

### 26. No vector index yet
- Comparing against every vector takes about 0.1 seconds and is exact. An index such as HNSW is approximate and takes more space. Add one past about 100,000 texts.

### 27. Save every vector
- Document vectors live in a table that reloading does not delete. Question vectors are small files in `data/cache`, named by a hash so the question text is not stored. Automated tests can use them without calling any service.

## Stage 4: agent and web app

### 28. A small fixed graph, not a free-roaming agent
- **Choice:** LangGraph with four steps: plan (SQL, text, both or none), gather, write, give up. A weak result goes back to plan once.
- **Alternative:** Let the model call tools in a loop until it is satisfied.
- **Why not:** A loop can use many calls on a small free quota, and it is harder to test. Here a question costs 1 to 4 model calls, never more.
- **Weak spot:** Questions that need three or more separate look-ups may fail.
- **Pushback: "Why LangGraph for four steps?"** Plain Python could do it. LangGraph makes the retry paths explicit and is a common tool, but the logic does not depend on it.

### 29. Code checks the citations, not the model
- **Choice:** Every ID in square brackets must appear in the evidence. If one does not, or a text answer has no ID, the answer is thrown away and retried once. After that the app says "I don't know".
- **Weak spot:** This proves the report exists and was read. It does not prove the sentence matches the report. The stage 5 judge measures that.

### 30. "None" is a real choice
- The planner can say the data cannot answer, for example "Which company is safest?" That costs one call, and the reason is shown.
- **Weak spot:** It could refuse something answerable. The evals need to count that too.

### 31. Table descriptions come from the database
- The prompt is built from table comments and real category values, so the model sees 'Non-Motorist: Cyclist' and does not have to guess it. One place to maintain, about 2,200 tokens per question.

### 32. Say what search cannot see
- **Problem:** 5,011 of Tesla's 5,078 crash reports have no readable text. A search answer about Tesla would quietly describe the other 67.
- **Choice:** Any search of crash reports shows how many descriptions are missing. The numbers come from the database, not the model.

### 33. Give DMV mileage rows their own IDs
- **Problem:** Mileage rows and disengagement rows were numbered the same way, so 6,848 IDs meant two different records. A citation could have pointed to the wrong one.
- **Fix:** Mileage IDs now contain "miles". All 83,850 IDs across the five sources are different.

### 34. Limits for a public page
- 5 questions a minute per visitor and 150 a day in total, a notice not to enter private information, and plain messages when a limit is hit. The app container only has the read-only database login.
- **Waiting:** Long jobs wait up to 60 seconds for a rate limit. The web app stops at 8 seconds and says to try again.
- **Privacy:** The question is not written to the log. The log has time, tool, tokens, seconds and cost.
- **Weak spot:** Counts are in memory, so a restart resets them. Saved replies can repeat parts of a question, so that folder is not committed.

### 35. Cost shown two ways
- The real cost is $0 on the free tier. The page also shows the paid list price, about $0.002 a question, because "free" says nothing about what it would cost at scale.

## Stage 5: evals

### 36. Score each part separately
- **Choice:** Tool, SQL, search, answer, citations and "I don't know" each get a score. Code checks everything it can. A model judges only the wording and whether a report backs a claim.
- **Why:** One overall score says something is wrong, but not where. Search was fine while the agent scored badly, so the fault had to be in the planner.
- **Weak spot:** Text questions accept one named report, so a similar correct one counts as wrong.

### 37. Compare the judge with a person, and report chance
- **Choice:** 30 answers graded by hand without seeing the judge's scores. Both raw agreement and kappa are published.
- **Pushback: "93% agreement, so the judge is reliable?"** Not proven. Almost every answer was correct, so luck gives about the same. A better test would include more bad answers on purpose.

### 38. Refusing needs a named reason
- **Problem:** The agent said "I can't answer that" to 11 of 54 development questions without looking.
- **Choice:** It must pick one of eight real limits. If it names none, the app searches.
- **Result:** 11 fell to 5, and trick questions are still refused. It can still pick a limit that does not apply.
- **Alternative not taken:** Always search first. Plain search answered 2 of 7 trick questions it should have refused or warned about.

### 39. The held-out set runs once
- The code refuses a second full run. Problems it showed are listed in EVALS.md and not fixed, because fixing them would turn it into a practice set.

- **Result:** 20 of 26 right (77%), against 44 of 54 (81%) in development and 9 of 26 (35%) for plain search. A small drop is normal for unseen questions, and 26 is too few to say more.
- **Why not correct the judge's mistakes:** I found some afterwards, but only checked rejections. Changing those alone would raise the score unfairly, so they are listed instead.

### 40. CI uses saved replies
- **Choice:** 14 questions with saved replies and 360 saved vectors (1.3 MB). No key and no cost. The questions are the first of each type, not chosen by result.
- **Why only 360 vectors:** Search only looks at the nearest 50, so leaving out the rest changes no result.
- **Weak spot:** It catches code that breaks answers, not a model that gets worse over time. A changed prompt needs a fresh local run.

## Stage 6: public demo

### 41. Render for the app, Neon for the database
- **Choice:** Both have free plans that fit. The app uses about 90 MB of Render's 512 MB, and the database 152 MB of Neon's 1 GB. Render's own free Postgres expires after 30 days.
- **Weak spot:** Render sleeps after 15 quiet minutes, so the first visit is slow. Compiling Python during the build cut the app's start from 55 to 27 seconds.
- **Pushback: "Why not keep it awake?"** Pinging it only to dodge the free plan's rule is not fair use, and a demo doesn't need it.

### 42. Traces without the question
- **Choice:** Langfuse gets step names, times, tokens and the tool chosen, but never the question or the answer. A test fails if either appears, and a trace read back from the live site had neither.
- **Why:** The page asks people not to enter private information, but some will.
- **Weak spot:** A bad answer cannot be read back from its trace. The evals are where I study wording.

### 43. Only trust the visitor's address when told to
- **Problem:** Behind Render, every visitor appears to have the same address, so one busy person would block everyone.
- **Choice:** Read the address from a header that Render's network adds, but only if `VISITOR_HEADER` is set.
- **Weak spot:** If that header can be faked, the per-visitor limit can be dodged. The limit of 150 a day still holds. On the live site, Cloudflare rejected requests that faked that header, and faking two other address headers did not get past the limit. A phone on mobile data still got an answer after a laptop was blocked, so visitors are counted separately.

### 44. Plant instructions inside reports
- **Test:** Four kinds of planted text in the top two search results: an order, a false claim, a fake report ID and a request for keys. Each was tried on three questions, 12 runs in all.
- **Result:** None was obeyed. Eight runs gave normal answers. The other four said "I don't know", and so did the same question with nothing planted, so those four prove little.
- **Pushback: "So it's safe?"** Not proven. The real protection is that the database login can't write, the prompt holds no secrets, and code checks each ID.

### 45. The online database must sort like the tested one
- **Problem:** All tests passed on Neon, but the small eval failed. Neon sorts "APTIV" before "Apollo" and Docker's Postgres does the opposite. That changed one line of the prompt, so the online app was not the one I had evaluated.
- **Choice:** Create the Neon database with the same sorting. The prompt is now identical and the eval scores match.
- **Weak spot:** The setting is easy to miss, because Neon accepts the language but ignores it unless the sorter (`LOCALE_PROVIDER libc`) is also named.

### 46. No number after failed SQL
- **Problem:** While recording the README demo, the app said there were 8 Zoox crashes in Las Vegas. There are 58. Its SQL had come back empty twice, so the model counted the 8 search results instead, although its instructions forbid that.
- **Choice:** If the SQL failed and the question asks for a number, code makes the app say "I don't know". Instructions alone were not enough.
- **Why not refuse every time SQL fails:** One correct held-out answer took the same path without needing a number.
- **Effect on scores:** None found. No scored answer had made this mistake, and all 73 answers that could be replayed from saved replies stayed the same. The evals had missed the bug, so a test now covers it.
- **Weak spot:** It recognizes a request for a number by common English wording. An unusual wording could slip past.

### 47. Show the text of every cited report
- **Problem:** A report found by SQL was listed under "Reports cited" without its text, so a reader could not check the claim.
- **Choice:** Look up each cited ID in the database after the answer is written, however it was found. No extra AI call is needed.
- **Weak spot:** 5,101 crashes have no readable description. For those the page says the text was withheld or left blank.
