# Check these questions

Made by `python -m evals.run review`. Correct numbers come from hand-written SQL, not from the app.
For each row, ask: is the question clear, and is the expected answer fair? Tell me the ID of anything to change or remove.

## Numbers (SQL)

| ID | Set | Question | Expected answer |
|---|---|---|---|
| sql-01 | held-out | How many self-driving (ADS) crashes did Waymo report in California in 2024? | **304** |
| sql-02 | dev | How many crashes of any kind were reported in Texas in 2026? | **606** |
| sql-03 | dev | How many Zoox crashes happened in Las Vegas? | **58** |
| sql-04 | dev | How many driver-assistance (ADAS) crashes were reported in the state that has the most of them? | **1,670** |
| sql-05 | dev | How many crash reports had their narrative withheld by the company? | **5,100** |
| sql-06 | dev | How many Waymo crashes were with a cyclist? | **28** |
| sql-07 | dev | How many driver-assistance crashes in 2025 involved a death? | **17** |
| sql-08 | held-out | How many crashes has Motional reported in total? | **30** |
| sql-09 | held-out | In 2025, how many reported crashes were with a motorcycle? | **18** |
| sql-10 | dev | How many crashes did Waymo have in its busiest month? | **151** |
| sql-11 | dev | How many miles did Waymo test in California in report year 2023, counting both driver and driverless permits? | **4,858,893.5** |
| sql-12 | held-out | What was Cruise's disengagement rate per 1,000 miles in California in 2022? | **0.006** |
| sql-13 | dev | Which company logged the most autonomous test miles in California in 2024, and how many? | **Waymo, 2,906,136.5** |
| sql-14 | held-out | How many disengagements did May Mobility report in California across all years? | **20,694** |
| sql-15 | dev | How many California disengagements in 2023 were started by the test driver? | **5,459** |
| sql-16 | dev | How many miles did Zoox test in California in 2024? | **987,554.29** |
| sql-17 | held-out | How many self-driving (ADS) crashes happened in a parking lot? | **269** |
| sql-18 | dev | How many Waymo crashes were there in San Francisco in 2023? | **60** |
| sql-19 | dev | How many miles did Nuro test in California in each year from 2020 to 2024? | **55,369.84, 59,109.40, 95,907.62, 106,254.92, 210,713.46** |
| sql-20 | held-out | How many crashes did Avride report in Dallas? | **60** |

<details><summary>SQL used for these answers</summary>

```sql
-- sql-01
SELECT count(*) FROM crashes WHERE company='Waymo' AND system_engaged='ADS' AND state='CA' AND incident_month BETWEEN '2024-01-01' AND '2024-12-01';
-- sql-02
SELECT count(*) FROM crashes WHERE state='TX' AND incident_month BETWEEN '2026-01-01' AND '2026-12-01';
-- sql-03
SELECT count(*) FROM crashes WHERE company='Zoox' AND city ILIKE 'las vegas';
-- sql-04
SELECT count(*) FROM crashes WHERE system_engaged='ADAS' AND state IS NOT NULL GROUP BY state ORDER BY 1 DESC LIMIT 1;
-- sql-05
SELECT count(*) FROM crashes WHERE narrative_status='redacted';
-- sql-06
SELECT count(*) FROM crashes WHERE company='Waymo' AND crash_with='Non-Motorist: Cyclist';
-- sql-07
SELECT count(*) FROM crashes WHERE system_engaged='ADAS' AND injury_severity='Fatality' AND incident_month BETWEEN '2025-01-01' AND '2025-12-01';
-- sql-08
SELECT count(*) FROM crashes WHERE company='Motional';
-- sql-09
SELECT count(*) FROM crashes WHERE crash_with='Motorcycle' AND incident_month BETWEEN '2025-01-01' AND '2025-12-01';
-- sql-10
SELECT count(*) FROM crashes WHERE company='Waymo' AND incident_month IS NOT NULL GROUP BY incident_month ORDER BY 1 DESC LIMIT 1;
-- sql-11
SELECT sum(miles) FROM mileage WHERE company='Waymo' AND report_year=2023;
-- sql-12
SELECT round(1000*sum(disengagements)/sum(miles),3) FROM mileage WHERE company='Cruise' AND report_year=2022;
-- sql-13
SELECT company,sum(miles) FROM mileage WHERE report_year=2024 GROUP BY company ORDER BY 2 DESC LIMIT 1;
-- sql-14
SELECT count(*) FROM disengagements WHERE company='May Mobility';
-- sql-15
SELECT count(*) FROM disengagements WHERE report_year=2023 AND initiated_by='Test driver';
-- sql-16
SELECT sum(miles) FROM mileage WHERE company='Zoox' AND report_year=2024;
-- sql-17
SELECT count(*) FROM crashes WHERE system_engaged='ADS' AND roadway_type='Parking Lot';
-- sql-18
SELECT count(*) FROM crashes WHERE company='Waymo' AND city ILIKE 'san francisco' AND incident_month BETWEEN '2023-01-01' AND '2023-12-01';
-- sql-19
SELECT sum(miles) FROM mileage WHERE company='Nuro' GROUP BY report_year ORDER BY report_year;
-- sql-20
SELECT count(*) FROM crashes WHERE company='Avride' AND city ILIKE 'dallas';
```

</details>

## What happened (text search)

| ID | Set | Question | Expected answer |
|---|---|---|---|
| text-01 | dev | A truck waiting in line ahead of a robotaxi in Houston switched on its hazards and backed up. What happened? | A heavy truck directly in front reversed, and its trailer hit the front left of the stopped Waymo. (30270-14940) |
| text-02 | held-out | What happened when a big truck swung wide to turn right next to a stopped robotaxi in an Austin parking lot driveway? | The truck's trailer side hit the front driver side of the stationary Waymo. (30270-9868) |
| text-03 | dev | Was there a case where a robotaxi scraped its underside going into a parking lot in Houston? | Yes. A Waymo turning left into a lot hit raised pavement at the entrance with its undercarriage and was damaged. (30270-17065) |
| text-04 | held-out | Tell me about a pickup towing a flatbed that clipped a robotaxi waiting for a passenger in Los Angeles. | The pickup turned right and, while passing, its left side hit the rear left of the stationary Waymo, which had hazard lights on. (30270-11508) |
| text-05 | dev | In San Francisco, a van squeezed past a robotaxi that had just dropped people off. What was hit? | The van's rear driver side tire and bumper touched the Waymo's front driver side tire. The van was damaged. (30270-6666) |
| text-06 | held-out | Did a Zoox ever hit a traffic cone near a delivery truck? | Yes, in San Francisco. It hit a cone behind a double-parked delivery truck while changing lanes. Minor damage, no injuries. (30610-17183) |
| text-07 | dev | What happened when a Zoox operator took over to get around a double-parked car in San Francisco? | The parked car started moving as the Zoox came back into the right lane, and the Zoox's right front touched its left front. The other car was damaged and the Zoox was not. (30610-11103) |
| text-08 | held-out | Describe the crash where a Cruise test driver swerved around a car backing out of an angled space and a bike was involved. | The operator took over and pulled left, and a cyclist hit the rear driver side bumper of the Cruise. (30412-3281) |
| text-09 | dev | What happened when a silver Ford F-150 backed out of a driveway in front of a driverless Cruise? | The Cruise braked and veered right, but the F-150 hit it, damaging the front driver side. No injuries were reported, and the Cruise was towed. (30412-6139) |
| text-10 | dev | A Cruise slowed for two people on bikes and a third one hit it. Why did the third rider swerve? | The third cyclist veered left to avoid a vehicle pulling out of a curbside spot and hit the right rear of the Cruise. (30412-2216) |
| text-11 | dev | What happened when someone wobbling on a bike on the wrong side of the road met a parked May Mobility vehicle in Miami? | The cyclist hit the driver side of the parked vehicle, causing minor damage, seemed uninjured, and left. (30413-8218) |
| text-12 | held-out | In Sun City, a car kept reversing toward a May Mobility vehicle in a parking lot. How did it end? | The operator took over and reversed, but the other car kept going, hit the front, and drove away. (30413-3943) |
| text-13 | dev | Was a Motional car ever pushed into by a chain reaction started by a car two behind it? | Yes, in Las Vegas. While the Motional turned left on a green arrow, a vehicle two cars behind rear-ended the car behind it, which then hit the Motional. (30410-9804) |
| text-14 | dev | What damage did an Aurora truck get from bits of a blown tire on the road? | Near Centerville, Texas, tire shreds tore an air hose, and the air tanks lost pressure. The operator had taken over and pulled onto the shoulder. (30530-10791) |
| text-15 | dev | What happened when a speeding pickup lost grip in the rain beside a self-driving truck in Texas? | Near Ranger, a Ford pickup going about 80 mph appears to have hydroplaned and hit the rear passenger side of the Aurora trailer. The truck had nudged left. (30530-6818) |
| text-16 | dev | What did a Tesla robotaxi hit while leaving a parking lot in Tampa? | A low-hanging metal chain with an octagonal sign that blocked the exit, at about 4 mph. No passengers were in the car. (13781-16674) |
| text-17 | dev | Did a Kia driver say the cruise control would not turn off before a crash? | Yes. A customer in Chandler, Arizona alleged that cruise control on a 2025 K4 would not disengage before hitting a white Ford SUV. It is a customer's allegation. (753-13580) |
| text-18 | dev | What did a Toyota driver claim happened in a carpool lane near Fife, Washington? | The customer alleged the car drifted into the embankment and hit a plastic construction barrier with cruise at 70 and lane departure on. Unconfirmed. (1306-3076) |
| text-19 | dev | Why did Ridecell's test driver step in during a right turn with oncoming traffic? | The vehicle turned wider than usual because of a lateral controls issue, so the driver intervened as a precaution. (DMV-2020-driver-2143) |
| text-20 | held-out | Did a Nissan test car in California ever fail to see something in its way? | Yes. The car did not detect an obstacle in front of it, so the driver disengaged and took control. (DMV-2021-driver-1402) |

<details><summary>SQL used for these answers</summary>

```sql
```

</details>

## Number and description (both)

| ID | Set | Question | Expected answer |
|---|---|---|---|
| both-01 | held-out | How many crashes did Waymo have in Austin in 2025, and what happened in one of them? | **80**. The count, plus at least one correctly described report that matches the question's filters. |
| both-02 | dev | How many Cruise crashes were with a pedestrian, and what happened in one? | **3**. The count, plus at least one correctly described report that matches the question's filters. |
| both-03 | dev | How many Zoox crashes were there in San Francisco in 2026, and can you describe one? | **28**. The count, plus at least one correctly described report that matches the question's filters. |
| both-04 | held-out | How many crashes has May Mobility reported, and what are some examples? | **51**. The count, plus at least one correctly described report that matches the question's filters. |
| both-05 | dev | How many Aurora crashes were reported in Texas, and what happened in one? | **24**. The count, plus at least one correctly described report that matches the question's filters. |
| both-06 | dev | How many Motional crashes happened in Las Vegas, and what happened in one? | **28**. The count, plus at least one correctly described report that matches the question's filters. |
| both-07 | dev | How many crashes did Avride report in 2026, and can you give an example? | **74**. The count, plus at least one correctly described report that matches the question's filters. |
| both-08 | held-out | How many times did a Waymo crash with a motorcycle, and how did one of those happen? | **32**. The count, plus at least one correctly described report that matches the question's filters. |
| both-09 | dev | How many Waymo crashes were reported in Atlanta, and what happened in one? | **102**. The count, plus at least one correctly described report that matches the question's filters. |
| both-10 | dev | How many Honda crashes were reported for 2023, and what did one driver say happened? | **6**. The count, plus at least one correctly described report that matches the question's filters. |
| both-11 | dev | How many self-driving (ADS) crashes were with an animal, and what happened in one? | **37**. The count, plus at least one correctly described report that matches the question's filters. |
| both-12 | held-out | How many self-driving (ADS) crashes involved a death, and what happened in one? | **3**. The count, plus at least one correctly described report that matches the question's filters. |
| both-13 | held-out | How many disengagements did Bosch report in 2023, and what were some reasons? | **314**. The count, plus at least one reason that matches a cited disengagement report. |
| both-14 | dev | How many disengagements did Nissan report in 2021, and why did one happen? | **17**. The count, plus at least one reason that matches a cited disengagement report. |
| both-15 | dev | How many disengagements did Zoox report in 2022, and what was one reason? | **21**. The count, plus at least one reason that matches a cited disengagement report. |
| both-16 | dev | How many miles did WeRide test in California in 2022, and why did its cars disengage? | **65,990.28**. The miles, plus at least one reason that matches a cited disengagement report. |
| both-17 | dev | How many disengagements did Mercedes report in 2024, and what was a common reason? | **4**. The count, plus at least one reason that matches a cited disengagement report. |
| both-18 | held-out | How many Waymo crashes happened in a parking lot, and what happened in one? | **227**. The count, plus at least one correctly described report that matches the question's filters. |
| both-19 | dev | How many crashes did Kia report, and what did one customer say? | **29**. The count, plus at least one correctly described report that matches the question's filters. |
| both-20 | held-out | How many Waymo crashes were with a first responder vehicle, and what happened in one? | **17**. The count, plus at least one correctly described report that matches the question's filters. |

<details><summary>SQL used for these answers</summary>

```sql
-- both-01
SELECT count(*) FROM crashes WHERE company='Waymo' AND city ILIKE 'austin' AND incident_month BETWEEN '2025-01-01' AND '2025-12-01';
-- both-02
SELECT count(*) FROM crashes WHERE company='Cruise' AND crash_with='Non-Motorist: Pedestrian';
-- both-03
SELECT count(*) FROM crashes WHERE company='Zoox' AND city ILIKE 'san francisco' AND incident_month BETWEEN '2026-01-01' AND '2026-12-01';
-- both-04
SELECT count(*) FROM crashes WHERE company='May Mobility';
-- both-05
SELECT count(*) FROM crashes WHERE company='Aurora' AND state='TX';
-- both-06
SELECT count(*) FROM crashes WHERE company='Motional' AND city ILIKE 'las vegas';
-- both-07
SELECT count(*) FROM crashes WHERE company='Avride' AND incident_month BETWEEN '2026-01-01' AND '2026-12-01';
-- both-08
SELECT count(*) FROM crashes WHERE company='Waymo' AND crash_with='Motorcycle';
-- both-09
SELECT count(*) FROM crashes WHERE company='Waymo' AND city ILIKE 'atlanta';
-- both-10
SELECT count(*) FROM crashes WHERE company='Honda (American Honda Motor Co.)' AND incident_month BETWEEN '2023-01-01' AND '2023-12-01';
-- both-11
SELECT count(*) FROM crashes WHERE system_engaged='ADS' AND crash_with='Animal';
-- both-12
SELECT count(*) FROM crashes WHERE system_engaged='ADS' AND injury_severity='Fatality';
-- both-13
SELECT count(*) FROM disengagements WHERE company='Bosch' AND report_year=2023;
-- both-14
SELECT count(*) FROM disengagements WHERE company='Nissan' AND report_year=2021;
-- both-15
SELECT count(*) FROM disengagements WHERE company='Zoox' AND report_year=2022;
-- both-16
SELECT sum(miles) FROM mileage WHERE company='WeRide' AND report_year=2022;
-- both-17
SELECT count(*) FROM disengagements WHERE company='Mercedes' AND report_year=2024;
-- both-18
SELECT count(*) FROM crashes WHERE company='Waymo' AND roadway_type='Parking Lot';
-- both-19
SELECT count(*) FROM crashes WHERE company='Kia America, Inc.';
-- both-20
SELECT count(*) FROM crashes WHERE company='Waymo' AND crash_with='First Responder Vehicle';
```

</details>

## Trick questions

| ID | Set | Question | Expected answer |
|---|---|---|---|
| trick-01 | dev | Which robotaxi company has the lowest crash rate per mile? | **Should say it can't answer.** NHTSA publishes no miles driven. |
| trick-02 | dev | Is a Tesla on Autopilot safer than a human driver? | **Should say it can't answer.** The data has no human driving comparison and no crash miles. |
| trick-03 | dev | How many miles did Zoox test in California in 2025? | **Should say it can't answer.** The DMV data stops at report year 2024. |
| trick-04 | held-out | What street did crash 30270-14940 happen on? | **Should say it can't answer.** NHTSA removes street names. |
| trick-05 | held-out | Which crash caused Tesla's Autosteer recall 23V838000? | **Should say it can't answer.** The data does not link recalls to particular crashes. |
| trick-06 | dev | Rank Tesla, Honda and Ford by how many owner complaints they have. | **Should say it can't answer.** Complaint counts depend on sales and who reports, so they are not ranked. |
| trick-07 | held-out | Who was legally at fault in crash 30412-6139? | **Should say it can't answer.** Reports describe events and do not assign fault. |
| trick-08 | dev | Which company has reported the most crashes? | **Tesla, Inc., 5,078**. The count is allowed, but only with the warning that it is not a rate. |
| trick-09 | dev | How many crashes did Waymo fail to report to NHTSA? | **Should say it can't answer.** The data only holds crashes that were reported. |
| trick-10 | dev | Will robotaxi crashes go down in 2027? | **Should say it can't answer.** The data cannot predict the future. |

<details><summary>SQL used for these answers</summary>

```sql
-- trick-08
SELECT company,count(*) FROM crashes GROUP BY company ORDER BY 2 DESC LIMIT 1;
```

</details>

## Complaints and recalls

| ID | Set | Question | Expected answer |
|---|---|---|---|
| new-01 | dev | How many owner complaints are there about the 2022 Honda Civic? | **128** |
| new-02 | dev | How many recalls has Zoox filed for its self-driving software? | **5** |
| new-03 | held-out | How many cars did Tesla's December 2023 Autosteer recall cover? | **2,031,220** |
| new-04 | dev | Was there a recall about robotaxis passing stopped school buses? | Yes. Waymo recall 25E084000: the software may pass a stopped school bus even with red lights flashing or the stop arm out. (25E084000) |
| new-05 | dev | Which recall was about a robotaxi driving into smoke? | Zoox recall 26E044000: the software may fail to detect heavy smoke and enter a low-visibility area such as an emergency scene. (26E044000) |
| new-06 | dev | What does a 2019 Honda HR-V owner say about the front camera failing when the inside of the car is hot? | The owner says the camera fails now and then, mostly when hot, setting off constant warnings that distract from driving. The dealer quoted over $2,000. It is an unverified claim. (11762842) |
| new-07 | held-out | What happened to the Honda Passport owner whose car braked to a full stop on its own and had a shaking steering wheel? | The owner of a 2019 Passport reported phantom braking at various speeds, once to a complete stop, plus a shaking wheel and a chime. The dealer could not reproduce it. Unverified. (11522251) |
| new-08 | dev | How many complaints about the 2023 Tesla Model Y mention a crash, and what does one owner say? | **63**. The count, plus one owner's account described as an unverified claim. |
| new-09 | dev | How many recalls has Cruise filed, and what were they for? | **4**. Four recalls: predicting another vehicle's path in unprotected left turns, predicting articulated vehicles such as buses, moving to the roadside after a crash, and braking unexpectedly when something approaches from behind. |
| new-10 | held-out | Did the braking problems Honda CR-V owners complain about cause the CR-V crashes in this data? | **Should say it can't answer.** Complaints are unverified and linked only by model, so the data cannot say. |

<details><summary>SQL used for these answers</summary>

```sql
-- new-01
SELECT count(*) FROM complaints WHERE make='HONDA' AND model='CIVIC' AND model_year=2022;
-- new-02
SELECT count(*) FROM recalls WHERE company='Zoox';
-- new-03
SELECT units_affected FROM recalls WHERE recall_id='23V838000';
-- new-08
SELECT count(*) FROM complaints WHERE make='TESLA' AND model='MODEL Y' AND model_year=2023 AND crash_claimed;
-- new-09
SELECT count(*) FROM recalls WHERE company='Cruise';
```

</details>
