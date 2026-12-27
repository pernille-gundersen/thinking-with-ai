"""Run all experiments and write results/ (CSV tables + PNG figures).

1. Core sheet: named strategies, FCFS and PRIORITY.
2. Variants (PeakDay, LongService sheets): edge cases / sensitivity.
3. 100 simulated days (seed 42) per scenario, common random numbers:
   every strategy is run on the SAME 100 days.
4. Roster search: every combination of 2-5 all-day tellers plus up to two
   4-hour extra shifts; cheapest roster that meets the target.
"""
import itertools
import os

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from generate import generate_days  # noqa: E402
from load_data import load_sheet, to_customers  # noqa: E402
from simulation import MAX_COUNTERS, max_concurrent, metrics, simulate  # noqa: E402

OUT = "results"
TARGET = 5.0
N_DAYS, SEED = 100, 42
ALL_DAY = (0, 420)
H = lambda clock: (clock - 9) * 60  # noqa: E731  clock hour -> minutes after 09:00


def roster(fixed, *extras):
    return [ALL_DAY] * fixed + [(H(a), H(b)) for a, b in extras]


STRATEGIES = {
    "S0 Baseline: 3 all day": roster(3),
    "S1 4 all day": roster(4),
    "S2 3 + extra 11-15": roster(3, (11, 15)),
    "S3 3 + extra 12-16": roster(3, (12, 16)),
    "S4 3 + extras 11-15 & 12-16": roster(3, (11, 15), (12, 16)),
    "S5 2 + extras 10-14 & 12-16": roster(2, (10, 14), (12, 16)),
    "S6 3 + extras 10-14 & 12-16": roster(3, (10, 14), (12, 16)),
}

KEYS = ["mean_wait", "p95_wait", "max_wait", "pct_over_10", "worst_hour_mean",
        "mean_wait_assist", "mean_wait_other", "utilisation", "paid_hours", "cost"]


def run_single(customers, rule):
    rows = []
    for name, shifts in STRATEGIES.items():
        m = metrics(simulate(customers, shifts, rule))
        rows.append({"strategy": name, "rule": rule, **{k: m[k] for k in KEYS}})
    return rows


def run_many(days, shifts, rule):
    return [metrics(simulate(d, shifts, rule)) for d in days]


def summarise(name, rule, ms):
    row = {"strategy": name, "rule": rule}
    for k in KEYS:
        v = np.array([m[k] for m in ms], dtype=float)
        row[k] = np.nanmean(v)
    mw = np.array([m["mean_wait"] for m in ms])
    row["mean_wait_p5"] = np.percentile(mw, 5)
    row["mean_wait_p95"] = np.percentile(mw, 95)
    row["days_target_met_pct"] = 100 * np.mean(mw <= TARGET)
    a = np.array([m["mean_wait_assist"] for m in ms])
    row["mean_wait_assist"] = np.nanmean(a)
    return row


def fmt(df):
    return df.round(2)


def main():
    os.makedirs(OUT, exist_ok=True)

    # ---- 1 + 2: provided sheets
    sheet_rows = []
    for sheet in ["Customers_Core", "Customers_PeakDay", "Customers_LongService"]:
        custs = to_customers(load_sheet(sheet))
        for rule in ["FCFS", "PRIORITY"]:
            for r in run_single(custs, rule):
                sheet_rows.append({"sheet": sheet, **r})
    sheets = fmt(pd.DataFrame(sheet_rows))
    sheets.to_csv(f"{OUT}/provided_sheets_results.csv", index=False)

    # per-hour profile on Core (FCFS) for the figure
    core = to_customers(load_sheet("Customers_Core"))
    hourly = {name: metrics(simulate(core, s, "FCFS"))["per_hour"] for name, s in STRATEGIES.items()}

    # ---- 3: 100 simulated days, common random numbers
    sim_rows, per_day = [], {}
    for scenario in ["Core", "PeakDay", "LongService"]:
        days = generate_days(N_DAYS, SEED, scenario)
        for name, shifts in STRATEGIES.items():
            for rule in ["FCFS", "PRIORITY"]:
                ms = run_many(days, shifts, rule)
                sim_rows.append({"scenario": scenario, **summarise(name, rule, ms)})
                if scenario == "Core" and rule == "FCFS":
                    per_day[name] = [m["mean_wait"] for m in ms]
    sim = fmt(pd.DataFrame(sim_rows))
    sim.to_csv(f"{OUT}/simulated_100_days_results.csv", index=False)

    # ---- 4: roster search on the 100 Core days (FCFS)
    starts = [9, 10, 11, 12]                       # 4-hour extra shifts must end by 16:00
    search = []
    for scenario in ["Core", "PeakDay"]:
      days = generate_days(N_DAYS, SEED, scenario)
      for fixed in range(2, 6):
        for k in range(0, 3):
            for extra in itertools.combinations_with_replacement(starts, k):
                shifts = roster(fixed, *[(s, s + 4) for s in extra])
                if max_concurrent(shifts) > MAX_COUNTERS:
                    continue                      # needs more than six counters: not a valid roster
                ms = run_many(days, shifts, "FCFS")
                mw = np.array([m["mean_wait"] for m in ms])
                label = f"{fixed} all day" + "".join(f" + {s}-{s + 4}" for s in extra)
                search.append({"scenario": scenario, "roster": label, "tellers_all_day": fixed, "extra_shifts": k,
                               "mean_wait": mw.mean(), "days_target_met_pct": 100 * np.mean(mw <= TARGET),
                               "worst_hour_mean": np.mean([m["worst_hour_mean"] for m in ms]),
                               "pct_over_10": np.mean([m["pct_over_10"] for m in ms]),
                               "cost": np.mean([m["cost"] for m in ms])})
    search = fmt(pd.DataFrame(search).sort_values(["scenario", "cost"]))
    search.to_csv(f"{OUT}/roster_search.csv", index=False)

    # ---- figures
    plt.figure(figsize=(8, 4.5))
    hours = [f"{9 + h}:00" for h in range(7)]
    for name in ["S0 Baseline: 3 all day", "S2 3 + extra 11-15", "S3 3 + extra 12-16",
                 "S6 3 + extras 10-14 & 12-16", "S1 4 all day"]:
        plt.plot(hours, [hourly[name][h] for h in range(7)], marker="o", label=name)
    plt.axhline(TARGET, color="grey", linestyle="--", label="5-min target")
    plt.ylabel("Mean wait (min), by arrival hour")
    plt.title("Core day: mean wait by hour of arrival (FCFS)")
    plt.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(f"{OUT}/fig1_wait_by_hour_core.png", dpi=150)
    plt.close()

    plt.figure(figsize=(8, 4.5))
    names = list(per_day)
    plt.boxplot([per_day[n] for n in names], orientation="horizontal", tick_labels=[n.split(" ", 1)[0] for n in names])
    plt.axvline(TARGET, color="grey", linestyle="--")
    plt.xlabel("Daily mean wait (min) across 100 simulated days")
    plt.title("Spread of daily mean wait by strategy (FCFS, seed 42)")
    plt.tight_layout()
    plt.savefig(f"{OUT}/fig2_spread_100_days.png", dpi=150)
    plt.close()

    sub = sim[(sim.scenario == "Core") & (sim.rule == "FCFS")]
    plt.figure(figsize=(7, 4.5))
    for _, r in sub.iterrows():
        plt.scatter(r.cost, r.mean_wait)
        plt.annotate(r.strategy.split(" ", 1)[0], (r.cost, r.mean_wait), xytext=(5, 3),
                     textcoords="offset points")
    plt.axhline(TARGET, color="grey", linestyle="--")
    plt.xlabel("Average daily staff cost ($, incl. overtime)")
    plt.ylabel("Mean wait (min), average of 100 days")
    plt.title("Cost versus waiting time (Core, FCFS)")
    plt.tight_layout()
    plt.savefig(f"{OUT}/fig3_cost_vs_wait.png", dpi=150)
    plt.close()

    pd.set_option("display.width", 250, "display.max_columns", 30)
    print(sheets.to_string(index=False))
    print(sim.to_string(index=False))
    print(search.to_string(index=False))


if __name__ == "__main__":
    main()
