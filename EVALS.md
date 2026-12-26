# Evaluation results

Every number comes from a real run. **"Waiting" means the free judge hit its daily limit before scoring that part.** Nothing is estimated.

## What was tested

- **80 questions:** 20 numbers (SQL), 20 text, 20 needing both, 10 trick questions, 10 on complaints and recalls.
- **54 development questions** were used to find and fix problems. **26 held-out questions** were run once, after the app was committed.
- **Agent:** the same code the web app uses. **Plain search:** the same model and search, but no planning, SQL or retry.
- **Models:** Gemini 3.5 Flash-Lite answers. GPT-OSS 120B on Groq, a different model family, is the judge.
- Correct numbers come from hand-written SQL in `evals/questions.json`. The questions were committed before any run.

## Scores

| Part | Dev: plain search | Dev: agent before fix | Dev: agent after fix | Held-out: plain search | Held-out: agent |
|---|---|---|---|---|---|
| Right tool chosen | 17/54 (31%) | 42/54 (78%) | **47/54 (87%)** | 7/26 (27%) | **23/26 (88%)** |
| Right SQL result | 0/31 | 26/31 (84%) | **28/31 (90%)** | 0/15 | **11/15 (73%)** |
| Right report found | 27/32 (84%) | 16/32 (50%) | **25/32 (78%)** | 12/14 (86%) | **12/14 (86%)** |
| Knows when it can't answer | 38/54 (70%) | 41/54 (76%) | **46/54 (85%)** | 20/26 (77%) | **23/26 (88%)** |
| Final answer correct | 21/54 (39%) | waiting | **44/54 (81%)** | waiting | waiting |
| Citations back the answer | 14/16 (88%) | waiting | **21/23 (91%)** | waiting | waiting |

- Plain search has no tools or SQL, so its first two rows only show what the design leaves out.
- With the judge's earlier instructions, the final answer score was 36/54 before the fix and 42/54 after. The judge was then shown
  the total that code had confirmed, because it had been rejecting correct totals. "Before" still has to be scored that way.
- Held-out answers settled by code alone: the agent has 10 right, 6 wrong and 10 waiting. Plain search has 4 right, 16 wrong and 6 waiting.
- All 7 development trick questions were handled correctly before and after the fix.

## Vector or hybrid search

Questions with one named report, searched exactly as typed:

| Search | Dev: first / top 8 (of 17) | Held-out: first / top 8 (of 7) |
|---|---|---|
| Keyword | 5 / 9 | 4 / 6 |
| Vector | 9 / 14 | 2 / 4 |
| **Hybrid (used)** | 8 / **15** | 5 / **6** |

Over all 24, hybrid found the report 21 times, vector 18 and keyword 15. That supports hybrid, but 24 questions is a small test.

## Does the judge agree with a person?

The project owner graded 30 development answers without seeing the judge's scores.

| | Agreement | Kappa (agreement beyond luck) |
|---|---|---|
| Is the answer correct? | 28/30 (93%) | -0.03 |
| Do the cited reports back it up? | 26/30 (87%) | 0.44 |

- **The 93% is weaker than it looks.** Both said "correct" to nearly everything, so luck alone would give about the same. The sheet
  only held answers that had already passed the code checks, so it had few bad ones.
- The 4 citation disagreements showed a mistake in the judge's instructions: it expected an example report to state the total. That
  was corrected. Agreement afterwards was 27/30 and 28/30, but this is not a blind test, because the grades had been seen.
- The confirmed total was added to the judge's view after this check, so the final version has not been compared with a person.

## Why answers failed, and the fix

Development failures that code could confirm:

| Cause | Before | After |
|---|---|---|
| **Refused without looking** | **11** | **5** |
| Looked, then said "I don't know" | 2 | 3 |
| Cited a different report or used the wrong table | 3 | 1 |
| Listed records instead of adding them up | 0 | 1 |
| Total | 16 | 10 |

**The fix:** the planner can only refuse by naming one of eight real limits, such as comparing safety. Otherwise the app searches first.

**It is only partly solved.** The planner still sometimes names a limit that does not apply, and two answers that were right became wrong.

## What the held-out set showed

6 of 26 were wrong by code. These were not fixed, because then the set would no longer be held out.

- **2 listed records instead of counting,** hit the 200-row limit and said "more than 200".
- **2 refused without looking,** the same problem as above.
- **1 counted parking garages** as well as parking lots: 274 instead of 269.
- **1 gave up** on a simple count for May Mobility.

## Cost and speed

| Per question | Agent (dev) | Agent (held-out) | Plain search (dev) | Plain search (held-out) |
|---|---|---|---|---|
| Middle time | 2.5 s | 2.2 s | 1.2 s | 0.9 s |
| 95th percentile | 8.6 s | 3.8 s | 2.6 s | 1.2 s |
| Tokens | 5,636 | 5,724 | 2,579 | 2,520 |
| Paid list price | $0.0022 | $0.0022 | $0.0010 | $0.0009 |

The actual cost was **$0**, on free tiers. Times leave out waiting for free rate limits. The run before the fix did not record that
waiting, so its times cannot be compared.

## Limits of this evaluation

- The questions were written by the same assistant that helped build the app, and reviewed by the project owner. Its author had seen
  the held-out questions, but no results, before the fix.
- Text questions accept one named report. A similar, correct report counts as wrong, so those scores may be a little low.
- 26 held-out questions is a small set. One question moves a score by about 4 points.
- Each question was answered once. Models can vary between runs.
- After the held-out run, one line in search changed so that tied reports keep a fixed order. In 22 of 23 development searches the
  same reports were found, and 18 kept the same order. The held-out questions were not run again.

## The check on every push

`.github/workflows/ci.yml` runs all tests, then 14 development questions using saved replies, so it needs no key. The build fails if a
score drops. It also fails if a prompt changes, because there is no saved reply, until someone reruns the questions and commits the new scores.

It passed in a clean copy with a new database. A planted fault dropped answers from 11/14 to 9/14 and failed it. It has not run on GitHub yet.

## Run it yourself

```bash
uv run --env-file .env python -m evals.ci check
```
