"""Robustness and fairness analysis for the report (run after experiments.py).

A. Hold-out test: the 90% rule was chosen after seeing seed-42 results, so the
   final candidates are re-tested on 100 NEW days (seed 123).
B. Two kinds of spread: day-to-day variation (SD, 5th-95th percentile of daily
   means) vs uncertainty of the estimated mean (95% confidence interval).
C. Paired comparison S4 vs S6 on the same days (common random numbers).
D. Scenario comparison: provided sheet vs 100 simulated days, and where the
   sheet's workload sits in the simulated distribution.
E. Priority at customer level: who gains, who loses, by how much.
F. Mean wait by hour for the recommended roster.
"""
import json
import math

import numpy as np
import pandas as pd

from experiments import STRATEGIES, TARGET
from generate import generate_days
from load_data import load_sheet, to_customers
from simulation import metrics, simulate

OUT = "results"
S = {k.split()[0]: (k, v) for k, v in STRATEGIES.items()}
SHEETS = {"Core": "Customers_Core", "PeakDay": "Customers_PeakDay", "LongService": "Customers_LongService"}


def daily(days, code, rule="FCFS"):
    return [metrics(simulate(d, S[code][1], rule)) for d in days]


def wilson(k, n, z=1.96):
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return 100 * (centre - half), 100 * (centre + half)


def spread_row(label, ms):
    mw = np.array([m["mean_wait"] for m in ms])
    k = int(np.sum(mw <= TARGET))
    lo, hi = wilson(k, len(mw))
    return {"set": label, "mean_wait": mw.mean(), "ci95_half": 1.96 * mw.std(ddof=1) / math.sqrt(len(mw)),
            "daily_sd": mw.std(ddof=1), "daily_p5": np.percentile(mw, 5), "daily_p95": np.percentile(mw, 95),
            "days_met_pct": 100 * k / len(mw), "days_met_ci_lo": lo, "days_met_ci_hi": hi,
            "worst_hour_mean": np.mean([m["worst_hour_mean"] for m in ms]),
            "cost": np.mean([m["cost"] for m in ms]),
            "scheduled_cost": sum(e - s for s, e in S[label.split()[0]][1]) / 60 * 48}


def main():
    out = {}
    days42 = generate_days(100, 42, "Core")
    days123 = generate_days(100, 123, "Core")

    # A + B
    rows = []
    for seed, days in [(42, days42), (123, days123)]:
        for code in ["S0", "S2", "S4", "S6"]:
            r = spread_row(f"{code} seed {seed}", daily(days, code))
            r["seed"] = seed
            rows.append(r)
    holdout = pd.DataFrame(rows).round(2)
    holdout.to_csv(f"{OUT}/holdout_and_spread.csv", index=False)

    # C
    paired = []
    for seed, days in [(42, days42), (123, days123)]:
        a = np.array([m["mean_wait"] for m in daily(days, "S4")])
        b = np.array([m["mean_wait"] for m in daily(days, "S6")])
        d = a - b
        paired.append({"seed": seed, "mean_diff_S4_minus_S6": d.mean(),
                       "ci95_half": 1.96 * d.std(ddof=1) / 10,
                       "S6_lower_on_pct_days": 100 * np.mean(d > 0),
                       "days_only_S6_meets": int(np.sum((a > TARGET) & (b <= TARGET))),
                       "days_only_S4_meets": int(np.sum((b > TARGET) & (a <= TARGET)))})
    paired = pd.DataFrame(paired).round(2)
    paired.to_csv(f"{OUT}/paired_S4_vs_S6.csv", index=False)

    # D
    scen = []
    for sc, sheet in SHEETS.items():
        custs = to_customers(load_sheet(sheet))
        sm = metrics(simulate(custs, S["S6"][1]))
        days = generate_days(100, 42, sc)
        ms = daily(days, "S6")
        mw = np.array([m["mean_wait"] for m in ms])
        work = np.array([sum(c["service"] for c in d) for d in days])
        noon = np.array([sum(c["service"] for c in d if 180 <= c["arrival"] < 300) for d in days])
        sheet_work = sum(c["service"] for c in custs)
        sheet_noon = sum(c["service"] for c in custs if 180 <= c["arrival"] < 300)
        scen.append({"scenario": sc, "sheet_customers": len(custs), "sheet_mean_wait": sm["mean_wait"],
                     "sheet_met": sm["mean_wait"] <= TARGET,
                     "sim_mean_wait": mw.mean(), "sim_ci95_half": 1.96 * mw.std(ddof=1) / 10,
                     "sim_daily_p5": np.percentile(mw, 5), "sim_daily_p95": np.percentile(mw, 95),
                     "sim_days_met_pct": 100 * np.mean(mw <= TARGET),
                     "sheet_workload_min": sheet_work, "sim_workload_mean": work.mean(),
                     "sheet_workload_percentile": 100 * np.mean(work < sheet_work),
                     "sheet_12to14_workload": sheet_noon, "sim_12to14_mean": noon.mean(),
                     "sheet_12to14_percentile": 100 * np.mean(noon < sheet_noon),
                     "sheet_rank_among_sim_waits": 100 * np.mean(mw < sm["mean_wait"])})
    scen = pd.DataFrame(scen).round(2)
    scen.to_csv(f"{OUT}/scenario_comparison_S6.csv", index=False)

    # E
    prio = []
    for code in ["S6", "S2", "S0"]:
        groups = {"assist": [], "other": []}
        for d in days42:
            f = {r["id"]: r["wait"] for r in simulate(d, S[code][1], "FCFS")["records"]}
            p = {r["id"]: r["wait"] for r in simulate(d, S[code][1], "PRIORITY")["records"]}
            for c in d:
                groups["assist" if c["assist"] else "other"].append((f[c["id"]], p[c["id"]]))
        for g, v in groups.items():
            v = np.array(v)
            delta = v[:, 1] - v[:, 0]
            prio.append({"strategy": code, "group": g, "n": len(v),
                         "mean_fcfs": v[:, 0].mean(), "mean_prio": v[:, 1].mean(),
                         "p95_fcfs": np.percentile(v[:, 0], 95), "p95_prio": np.percentile(v[:, 1], 95),
                         "max_fcfs": v[:, 0].max(), "max_prio": v[:, 1].max(),
                         "pct_worse_off": 100 * np.mean(delta > 1e-9),
                         "pct_better_off": 100 * np.mean(delta < -1e-9),
                         "max_extra_wait": delta.max(), "mean_extra_if_worse": delta[delta > 1e-9].mean()
                         if np.any(delta > 1e-9) else 0.0})
    prio = pd.DataFrame(prio).round(2)
    prio.to_csv(f"{OUT}/priority_customer_level.csv", index=False)

    # F
    ms = daily(days42, "S6")
    by_hour = {f"{9 + h}:00": float(np.nanmean([m["per_hour"][h] for m in ms])) for h in range(7)}
    out["S6_mean_wait_by_hour_100days"] = {k: round(v, 2) for k, v in by_hour.items()}
    with open(f"{OUT}/analysis_summary.json", "w") as f:
        json.dump(out, f, indent=2)

    pd.set_option("display.width", 250, "display.max_columns", 40)
    for name, df in [("HOLDOUT/SPREAD", holdout), ("PAIRED", paired), ("SCENARIOS", scen), ("PRIORITY", prio)]:
        print("==", name)
        print(df.to_string(index=False))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
