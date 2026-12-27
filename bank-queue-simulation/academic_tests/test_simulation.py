"""Original coursework tests (require the course workbook in data/).

Expected values for T1-T4 were worked out by hand BEFORE the code was written
(documented in the original assessment and the priority case below).

Run:  python academic_tests/test_simulation.py      -> prints a table and writes results/test_results.csv
      python -m pytest -q academic_tests/           -> same tests via pytest
"""
import csv
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

from load_data import load_sheet, to_customers  # noqa: E402
from simulation import simulate, metrics  # noqa: E402

ALL_DAY = (0, 420)
TABLE = []   # (id, what it checks, expected, actual, passed)


def record(tid, what, expected, actual, ok):
    TABLE.append((tid, what, expected, actual, "PASS" if ok else "FAIL"))
    assert ok, f"{tid}: expected {expected}, got {actual}"


def close(a, b, tol=1e-6):
    return abs(a - b) < tol


def raises(fn, exc=ValueError):
    try:
        fn()
    except exc as e:
        return True, type(e).__name__
    return False, "no error"


MINI = None


def mini():
    global MINI
    if MINI is None:
        MINI = to_customers(load_sheet("Mini_Test"))
    return MINI


# ---------- correctness against hand calculations ----------
def test_t1_mini_one_teller():
    m = metrics(simulate(mini(), [ALL_DAY]))
    total = round(m["mean_wait"] * 12, 4)
    record("T1", "Mini_Test, 1 teller, FCFS (hand-calculated)", "total 159.5, max 23.5, 8 of 12 > 10 min",
           f"total {total}, max {m['max_wait']}, {round(m['pct_over_10'] * 12 / 100)} of 12 > 10 min",
           close(total, 159.5) and close(m["max_wait"], 23.5) and close(m["pct_over_10"], 800 / 12))


def test_t2_mini_two_tellers():
    m = metrics(simulate(mini(), [ALL_DAY, ALL_DAY]))
    total = round(m["mean_wait"] * 12, 4)
    record("T2", "Mini_Test, 2 tellers, FCFS (hand-calculated)", "total 21.5, max 4.5, 0 > 10 min",
           f"total {total}, max {m['max_wait']}, {round(m['pct_over_10'] * 12 / 100)} > 10 min",
           close(total, 21.5) and close(m["max_wait"], 4.5) and m["pct_over_10"] == 0)


# Own case, 1 teller: A 0 (5 min), B 1 (5), C 2 (5), D 3 (5, needs assistance)
PRIO = [{"id": "A", "arrival": 0, "service": 5, "assist": False},
        {"id": "B", "arrival": 1, "service": 5, "assist": False},
        {"id": "C", "arrival": 2, "service": 5, "assist": False},
        {"id": "D", "arrival": 3, "service": 5, "assist": True}]


def waits(res):
    return {r["id"]: r["wait"] for r in res["records"]}


def test_t3_fcfs_order():
    w = waits(simulate(PRIO, [ALL_DAY], "FCFS"))
    record("T3", "Own 4-customer case, FCFS order", "A0 B4 C8 D12",
           " ".join(f"{k}{w[k]:g}" for k in "ABCD"), w == {"A": 0, "B": 4, "C": 8, "D": 12})


def test_t4_priority_non_preemptive():
    w = waits(simulate(PRIO, [ALL_DAY], "PRIORITY"))
    record("T4", "Same case, priority: D jumps queue but A is not interrupted", "A0 D2 B9 C13",
           " ".join(f"{k}{w[k]:g}" for k in "ADBC"), w == {"A": 0, "D": 2, "B": 9, "C": 13})


# ---------- shift rules ----------
def test_t5_midday_shift_end():
    custs = [{"id": "X", "arrival": 0, "service": 300, "assist": False},
             {"id": "Y", "arrival": 236, "service": 6, "assist": False}]
    res = simulate(custs, [ALL_DAY, (0, 240)])
    record("T5", "Extra shift ends mid-service: teller finishes customer, then leaves", "paid 242 min",
           f"paid {res['paid'][1]:g} min", close(res["paid"][1], 242))


def test_t6_closing_overtime():
    custs = [{"id": i, "arrival": 419, "service": 10, "assist": False} for i in range(3)]
    res = simulate(custs, [ALL_DAY])
    record("T6", "Arrivals at 15:59 are all served after closing; overtime paid",
           "3 served, paid 449 min", f"{len(res['records'])} served, paid {res['paid'][0]:g} min",
           len(res["records"]) == 3 and close(res["paid"][0], 449))


def test_t7_shift_start_picks_up_queue():
    res = simulate([{"id": "Z", "arrival": 30, "service": 5, "assist": False}], [(60, 420)])
    record("T7", "Teller starting at 10:00 serves a customer waiting since 09:30", "wait 30",
           f"wait {res['records'][0]['wait']:g}", close(res["records"][0]["wait"], 30))


# ---------- input validation ----------
def test_t8_rejects_short_shift():
    ok, got = raises(lambda: simulate(mini(), [(0, 180)]))
    record("T8", "Shift shorter than 4 hours is rejected", "ValueError", got, ok)


def test_t9_rejects_more_than_six_tellers():
    ok, got = raises(lambda: simulate(mini(), [ALL_DAY] * 7))
    record("T9", "Seven tellers at once (only six counters) is rejected", "ValueError", got, ok)


def test_t10_rejects_unknown_rule():
    ok, got = raises(lambda: simulate(mini(), [ALL_DAY], "VIP"))
    record("T10", "Unknown queue rule is rejected", "ValueError", got, ok)


def test_t11_empty_day():
    m = metrics(simulate([], [ALL_DAY]))
    record("T11", "Empty dataset runs without crashing; cost still reported",
           "0 customers, cost $336", f"{m['customers']} customers, cost ${m['cost']:g}",
           m["customers"] == 0 and close(m["cost"], 336) and math.isnan(m["mean_wait"]))


# ---------- integrity on the real data ----------
def test_t12_exactly_once_and_no_negative_waits():
    from experiments import STRATEGIES
    ok, n_runs = True, 0
    for sheet in ["Customers_Core", "Customers_PeakDay", "Customers_LongService"]:
        custs = to_customers(load_sheet(sheet))
        ids = sorted(c["id"] for c in custs)
        for shifts in STRATEGIES.values():
            for rule in ["FCFS", "PRIORITY"]:
                recs = simulate(custs, shifts, rule)["records"]
                ok &= sorted(r["id"] for r in recs) == ids and min(r["wait"] for r in recs) >= 0
                n_runs += 1
    record("T12", "Every customer served exactly once, no negative waits (3 sheets x all strategies x 2 rules)",
           f"true in all {n_runs} runs", "true" if ok else "false", ok)


def test_t13_loader_matches_data_profile():
    df = load_sheet("Customers_Core")
    got = (len(df), round(df.ServiceTime_min.mean(), 2), int((df.AssistanceRequired == "Y").sum()))
    record("T13", "Loader matches the workbook's Data Profile sheet (Core)", "205, 5.56, 4",
           ", ".join(map(str, got)), got == (205, 5.56, 4))


if __name__ == "__main__":
    tests = [v for k, v in sorted(dict(globals()).items(), key=lambda kv: int(kv[0].split("_")[1][1:])
             if kv[0].startswith("test_t") else 0) if k.startswith("test_")]
    failed = 0
    for t in tests:
        try:
            t()
        except AssertionError:
            failed += 1
    os.makedirs(os.path.join(HERE, "..", "results"), exist_ok=True)
    with open(os.path.join(HERE, "..", "results", "test_results.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Test", "What it checks", "Expected", "Actual", "Result"])
        w.writerows(TABLE)
    for row in TABLE:
        print(" | ".join(map(str, row)))
    print(f"{len(TABLE) - failed} of {len(TABLE)} tests passed")
