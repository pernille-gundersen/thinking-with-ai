# Bank Queue Simulation

**Operations analysis · Staffing costs · Customer service · Python**

Academic capstone project, *Thinking with AI*, Bond Business School (2026).

## Business problem

How can a bank branch allocate staff efficiently while maintaining a reliable level of customer service? This project uses discrete-event simulation to compare staffing strategies for a fictional bank branch, targeting a daily average wait of no more than five minutes on at least 90% of days.

## Results and recommendation

The main experiment compared 50 feasible staffing rosters, accounting for a four-hour minimum shift, six available counters and paid overtime. Each roster was tested on the same 100 generated days to make comparisons fair. A second set of 100 independently generated core-demand days tested the final candidates.

| Staffing strategy | Mean wait (min) | Days meeting target | Average daily staff cost (AUD) |
| --- | ---: | ---: | ---: |
| S0 — 3 tellers all day (baseline) | 19.65 | 5% | $1,073 |
| S1 — 4 tellers all day | 3.64 | 76% | $1,360 |
| S4 — 3 tellers + two extra shifts | 1.91 | 95% | $1,409 |
| **S6 — 3 tellers + 10:00–14:00 and 12:00–16:00** | **1.53** | **98%** | **$1,410** |

*Core-demand experiment, seed 42, first-come-first-served (FCFS). Costs are simulated and include overtime, rounded to the nearest AUD.*

**Recommendation:** S6 directs additional staffing to peak demand. Compared with the three-teller baseline, it reduces simulated waiting considerably at a higher staff cost. Compared with S4, it achieves a lower mean wait at almost the same daily cost. On the independent 100-day hold-out set, S6 averaged 1.50 minutes and met the target on 99% of days. S4 also met the target on 99% of those days, so the recommendation is based on lower waiting time at similar cost, not a proven difference in reliability.

The project also evaluates peak-demand and longer-service scenarios, as well as non-pre-emptive priority for customers requiring assistance. These analyses illustrate why a single average is insufficient for operational decisions.

[Staffing search](results/roster_search.csv) · [Hold-out results](results/holdout_and_spread.csv) · [Priority analysis](results/priority_customer_level.csv)

## Method and validation

- Event-driven queue model with arrivals, service completion and shift changes.
- Cost, staff utilisation, service levels, tail waiting times and comparisons by customer group.
- Fixed random seeds and common random numbers; an independent hold-out set and paired comparisons to assess robustness.
- Independent hand-calculated checks, input validation and integrity tests. All 13 original coursework tests passed.

I defined the business problem, pseudocode, decision criteria and recommendation. Generative AI (Claude and Claude Code) supported implementation and testing; I checked the code against my pseudocode and independently calculated expected results, and reviewed claims against the output tables.

[Simulation code](simulation.py) · [Pseudocode](docs/pseudocode_v3.md) · [Original test results](results/test_results.csv)

## Run the public demo

The portfolio edition includes a workbook-free demonstration and 11 public tests. The demonstration uses the documented core-demand assumptions and reproduces the principal results without accessing customer records.

From this project folder:

```bash
python -m venv .venv
# Activate the virtual environment, then:
python -m pip install -r requirements.txt
python demo.py
python -m unittest discover -s tests -v
```

The original academic implementation is also included: [data loader](load_data.py), [day generator](generate.py), [experiments](experiments.py), [robustness analysis](analysis.py) and [original tests](academic_tests/test_simulation.py). Those original workflow commands require the course workbook, which is not publicly distributed here.

## Scope and limitations

This is a rule-based, AI-assisted academic model, not an AI prediction system or a deployed bank solution. It assumes identical tellers and does not model breaks, absences or customers leaving the queue. The search is limited to the specified shift combinations. Results are illustrative, not forecasts of real bank performance. Peak-demand recommendations were not independently hold-out tested.

Source: ENAI11-100 Teaching Team (2026), *Skills Assignment 3 test dataset: Case 4 service-counter queue* (synthetic coursework dataset). The workbook and private assessment submission are excluded; the published results are aggregate outputs.
