"""Generate extra simulated days from the distributions stated in the workbook README.

Arrivals: Poisson process, constant rate within each hour (Arrival Rates sheet).
Service type: drawn from the scenario's shares (Service Types sheet).
Service time: exponential with the stated mean; loans/complex: lognormal, mean 15, sigma 0.5 (log scale).
Minimum service time 0.5 min. About 5% of customers require assistance.
"""
import math

import numpy as np

from load_data import load_parameters

ASSIST_SHARE = 0.05
MIN_SERVICE = 0.5
LOGNORMAL_SIGMA = 0.5


def generate_day(rng, scenario="Core", rates=None, types=None):
    if rates is None or types is None:
        rates, types = load_parameters()
    rate_col = f"Rate_{scenario}_per_hr"
    share_col = "Share_LongService" if scenario == "LongService" else "Share_Core"
    shares = types[share_col].to_numpy(dtype=float)
    shares = shares / shares.sum()

    customers = []
    for h, lam in enumerate(rates[rate_col]):
        t = h * 60.0
        while True:
            t += rng.exponential(60.0 / lam)
            if t >= (h + 1) * 60.0:
                break
            k = rng.choice(len(types), p=shares)
            mean = float(types["MeanServiceTime_min"].iloc[k])
            if "lognormal" in str(types["Distribution"].iloc[k]):
                mu = math.log(mean) - LOGNORMAL_SIGMA ** 2 / 2   # so that the MEAN is 15 min
                s = rng.lognormal(mu, LOGNORMAL_SIGMA)
            else:
                s = rng.exponential(mean)
            customers.append({"id": f"G{len(customers) + 1:03d}", "arrival": round(t, 2),
                              "service": max(MIN_SERVICE, round(s, 2)),
                              "assist": bool(rng.random() < ASSIST_SHARE)})
    return customers


def generate_days(n_days, seed=42, scenario="Core"):
    rng = np.random.default_rng(seed)
    rates, types = load_parameters()
    return [generate_day(rng, scenario, rates, types) for _ in range(n_days)]


if __name__ == "__main__":
    days = generate_days(100)
    n = [len(d) for d in days]
    s = [c["service"] for d in days for c in d]
    a = [c["assist"] for d in days for c in d]
    print(f"100 days: customers/day mean {np.mean(n):.1f} (expected 196), "
          f"mean service {np.mean(s):.2f} (expected 5.775), assistance {100 * np.mean(a):.1f}%")
