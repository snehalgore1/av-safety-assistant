"""A quick look at the three search modes, on 13 questions reworded from randomly picked reports.

This is not the evaluation. Stage 5 builds 60 reviewed questions with a held-out set.
"""
import time

from search import MODES, search

# Written from the reports before any search was run. Only one report counts as right, so close matches score as misses.
QUESTIONS = [
    ("30270-11516", "robotaxi tried to squeeze behind a big truck that was stuck making a sharp left turn"),
    ("30270-9232", "autonomous car hit a curb in a parking lot after the test driver took over to get around a badly parked car"),
    ("30270-10109", "SUV scraped a parked self-driving car while pulling out from behind it at a ride share pickup zone"),
    ("30792-14655", "white Chevrolet Colorado pickup rear-ended an autonomous vehicle stopped at a red light in San Jose"),
    ("30270-10768", "bike rider coming off the sidewalk hit by robotaxi because plants blocked the view at a stop sign"),
    ("30270-14708", "two other cars collided at a red light and one was pushed into a Waymo in Los Angeles"),
    ("11535630", "adaptive cruise did not notice cars ahead on a mountain interstate in West Virginia and sped up downhill"),
    ("11611989", "windshield camera gets too hot in the sun and turns off all the driver assistance on a Honda minivan"),
    ("11478745", "full self driving suddenly slowed and swerved out of the lane on route 495"),
    ("11436674", "car braked by itself going over a speed bump and later over a steel plate in the road"),
    ("11452181", "owner stopped using cruise control because of sudden braking and the Tesla shop is 90 miles away in Santa Barbara"),
    ("26E026000", "robotaxi software lets the car drive into flooded streets"),
    ("24E013000", "robotaxi misjudged where a towed vehicle was going"),
]


def main():
    print(f"{'mode':<9}{'first':>7}{'top 8':>7}   typical search time")
    places = {}
    for mode in MODES:
        times = []
        for wanted, question in QUESTIONS:
            search(question, limit=1)  # saves the question's vector, so the times below are for the database only
            start = time.perf_counter()
            found = [row["doc_id"] for row in search(question, limit=50, mode=mode)["results"]]
            times.append(time.perf_counter() - start)
            places[wanted, mode] = found.index(wanted) + 1 if wanted in found else None
        got = [places[wanted, mode] for wanted, _ in QUESTIONS]
        print(f"{mode:<9}{sum(p == 1 for p in got):>4}/{len(got)}{sum(bool(p) and p <= 8 for p in got):>4}/{len(got)}"
              f"   {sorted(times)[len(times) // 2] * 1000:.0f} ms")
    print("\nplace of the right report (- means not in the first 50)")
    for wanted, question in QUESTIONS:
        print("  ".join(f"{mode} {places[wanted, mode] or '-':>2}" for mode in MODES), f" {question[:70]}")


if __name__ == "__main__":
    main()
