"""Portfolio reproduction of the core-demand analysis, without the coursework workbook.

Uses the assumptions published in the student's report, not customer records.
The original workbook-dependent experiments remain available separately.
"""
import numpy as np
import pandas as pd

from experiments import STRATEGIES, run_many, summarise
from generate import generate_day

CORE_RATES = pd.DataFrame({"Rate_Core_per_hr": [18, 24, 30, 40, 34, 22, 28]})
CORE_TYPES = pd.DataFrame({
    "Share_Core": [0.35, 0.25, 0.30, 0.10],
    "MeanServiceTime_min": [3.5, 5.0, 6.0, 15.0],
    "Distribution": ["exponential", "exponential", "exponential", "lognormal"],
})


def core_days(n_days=100, seed=42):
    """Generate fictional customer arrivals from the documented core assumptions."""
    rng = np.random.default_rng(seed)
    return [generate_day(rng, "Core", CORE_RATES, CORE_TYPES) for _ in range(n_days)]


def main():
    print("Core-demand simulation | 100 synthetic days per seed | FCFS")
    print("Target: daily mean wait <= 5 minutes; costs in AUD including overtime.")
    for seed in (42, 123):
        days = core_days(seed=seed)
        print(f"\nSeed {seed}")
        print(f"{'Roster':<35} {'Mean wait':>10} {'Days met':>10} {'Cost/day':>12}")
        for name, shifts in STRATEGIES.items():
            m = summarise(name, "FCFS", run_many(days, shifts, "FCFS"))
            print(f"{name:<35} {m['mean_wait']:>9.2f}m "
                  f"{m['days_target_met_pct']:>9.0f}% {m['cost']:>11.2f}")


if __name__ == "__main__":
    main()
