"""Workbook-free tests for the public portfolio edition."""
import math
import unittest

from demo import core_days
from experiments import STRATEGIES, run_many, summarise
from simulation import metrics, simulate

ALL_DAY = (0, 420)
CUSTOMERS = [
    {"id": name, "arrival": i, "service": 5, "assist": name == "D"}
    for i, name in enumerate("ABCD")
]


def waits(result):
    return {r["id"]: r["wait"] for r in result["records"]}


class PortfolioTests(unittest.TestCase):
    def test_fcfs(self):
        self.assertEqual(waits(simulate(CUSTOMERS, [ALL_DAY])),
                         {"A": 0, "B": 4, "C": 8, "D": 12})

    def test_nonpreemptive_priority(self):
        self.assertEqual(waits(simulate(CUSTOMERS, [ALL_DAY], "PRIORITY")),
                         {"A": 0, "D": 2, "B": 9, "C": 13})

    def test_midday_shift_finishes_customer(self):
        customers = [
            {"id": "X", "arrival": 0, "service": 300, "assist": False},
            {"id": "Y", "arrival": 236, "service": 6, "assist": False},
        ]
        self.assertEqual(simulate(customers, [ALL_DAY, (0, 240)])["paid"][1], 242)

    def test_closing_overtime(self):
        customers = [
            {"id": i, "arrival": 419, "service": 10, "assist": False}
            for i in range(3)
        ]
        result = simulate(customers, [ALL_DAY])
        self.assertEqual(len(result["records"]), 3)
        self.assertEqual(result["paid"][0], 449)

    def test_new_shift_serves_waiting_customer(self):
        customers = [{"id": "Z", "arrival": 30, "service": 5, "assist": False}]
        self.assertEqual(simulate(customers, [(60, 420)])["records"][0]["wait"], 30)

    def test_rejects_short_shift(self):
        with self.assertRaises(ValueError):
            simulate(CUSTOMERS, [(0, 180)])

    def test_rejects_too_many_tellers(self):
        with self.assertRaises(ValueError):
            simulate(CUSTOMERS, [ALL_DAY] * 7)

    def test_rejects_unknown_rule(self):
        with self.assertRaises(ValueError):
            simulate(CUSTOMERS, [ALL_DAY], "VIP")

    def test_empty_day_cost(self):
        m = metrics(simulate([], [ALL_DAY]))
        self.assertEqual(m["customers"], 0)
        self.assertEqual(m["cost"], 336)
        self.assertTrue(math.isnan(m["mean_wait"]))

    def test_integrity_on_generated_days(self):
        for day in core_days(3):
            for shifts in STRATEGIES.values():
                for rule in ("FCFS", "PRIORITY"):
                    records = simulate(day, shifts, rule)["records"]
                    self.assertCountEqual([r["id"] for r in records],
                                          [c["id"] for c in day])
                    self.assertTrue(all(r["wait"] >= 0 for r in records))

    def test_core_result_reproduction(self):
        expected = {42: (1.53, 98.0, 1410.43), 123: (1.50, 99.0, 1411.55)}
        s6 = next(v for k, v in STRATEGIES.items() if k.startswith("S6 "))
        for seed, values in expected.items():
            m = summarise("S6", "FCFS", run_many(core_days(100, seed), s6, "FCFS"))
            observed = (round(m["mean_wait"], 2), m["days_target_met_pct"],
                        round(m["cost"], 2))
            self.assertEqual(observed, values)


if __name__ == "__main__":
    unittest.main()
