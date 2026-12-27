"""Discrete-event simulation of a single-queue, multi-teller bank counter.

Implements FUNCTION SIMULATE from docs/pseudocode_v3.md.
Time is measured in minutes after 09:00. Doors close at 420 (16:00).
"""
import heapq
import math

CLOSING = 420.0          # 16:00 – no new arrivals; everyone inside is served
TELLER_COST = 48.0       # $ per paid hour (Branch Parameters)
MAX_COUNTERS = 6         # at most six tellers can serve at once (workbook rule 4)
MIN_SHIFT = 240.0        # minimum shift length: 4 hours (Branch Parameters)
RULES = ("FCFS", "PRIORITY")


def max_concurrent(shifts):
    """Largest number of tellers on duty at the same moment."""
    points = sorted({s for s, _ in shifts})
    return max(sum(1 for s, e in shifts if s <= t < e) for t in points) if points else 0


def validate_inputs(customers, shifts, rule):
    """Reject inputs that break the business rules, instead of producing a misleading result."""
    if rule not in RULES:
        raise ValueError(f"Unknown queue rule {rule!r}; use one of {RULES}")
    if not shifts:
        raise ValueError("Roster has no shifts")
    for start, end in shifts:
        if not (0 <= start < end <= CLOSING):
            raise ValueError(f"Shift {start}-{end} is outside opening hours (0-{CLOSING:.0f} min)")
        if end - start < MIN_SHIFT:
            raise ValueError(f"Shift {start}-{end} is shorter than the 4-hour minimum")
    if max_concurrent(shifts) > MAX_COUNTERS:
        raise ValueError(f"Roster needs {max_concurrent(shifts)} counters; the branch has {MAX_COUNTERS}")
    ids = [c["id"] for c in customers]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate customer IDs")
    for c in customers:
        if not (0 <= c["arrival"] <= CLOSING) or c["service"] <= 0:
            raise ValueError(f"Invalid customer {c['id']}: arrival {c['arrival']}, service {c['service']}")

# Event types. Events at the same clock time are ALL processed before any
# customer is assigned, so the order here only matters for readability.
SERVICE_DONE, SHIFT_END, SHIFT_START, ARRIVAL = 0, 1, 2, 3


def simulate(customers, shifts, rule="FCFS"):
    """Simulate one day.

    customers: list of dicts {id, arrival, service, assist}
    shifts:    list of (start, end) in minutes after 09:00, one per teller
    rule:      "FCFS" or "PRIORITY" (non-pre-emptive priority for assist=True)
    """
    validate_inputs(customers, shifts, rule)
    events = []   # heap of (time, type, seq, payload)
    seq = 0

    def push(time, etype, payload):
        nonlocal seq
        heapq.heappush(events, (time, etype, seq, payload))
        seq += 1

    for c in customers:
        push(c["arrival"], ARRIVAL, c)
    for t, (start, end) in enumerate(shifts):
        push(start, SHIFT_START, t)
        push(end, SHIFT_END, t)

    n = len(shifts)
    state = ["OFF"] * n          # OFF / IDLE / BUSY
    leaving = [False] * n        # shift ended mid-service -> go home after this customer
    busy_time = [0.0] * n
    off_time = [None] * n        # when each teller actually went home
    queue = []                   # heap of (priority_key, arrival, seq, customer)
    closed = False
    records = []                 # one per served customer

    while events:
        clock = events[0][0]
        # 1) process every event that happens at this exact time
        while events and events[0][0] == clock:
            _, etype, _, payload = heapq.heappop(events)
            if etype == ARRIVAL:
                c = payload
                key = (0 if (rule == "PRIORITY" and c["assist"]) else 1, c["arrival"])
                heapq.heappush(queue, (key, seq, c))
                seq += 1
            elif etype == SHIFT_START:
                state[payload] = "IDLE"
            elif etype == SHIFT_END:
                t = payload
                if clock >= CLOSING:
                    closed = True            # closing: on-duty tellers stay until queue is empty
                elif state[t] == "IDLE":
                    state[t] = "OFF"
                    off_time[t] = clock
                else:
                    leaving[t] = True        # finish current customer, then go home
            elif etype == SERVICE_DONE:
                t, c, start = payload
                busy_time[t] += clock - start
                if leaving[t]:
                    state[t] = "OFF"
                    off_time[t] = clock
                else:
                    state[t] = "IDLE"

        # 2) assign waiting customers to idle tellers (lowest teller number first)
        while queue and "IDLE" in state:
            _, _, c = heapq.heappop(queue)
            t = state.index("IDLE")
            state[t] = "BUSY"
            wait = clock - c["arrival"]
            records.append({"id": c["id"], "arrival": c["arrival"], "start": clock,
                            "end": clock + c["service"], "wait": wait,
                            "assist": c["assist"], "teller": t})
            push(clock + c["service"], SERVICE_DONE, (t, c, clock))

        # 3) after closing, idle tellers go home once the queue is empty
        if closed and not queue:
            for t in range(n):
                if state[t] == "IDLE":
                    state[t] = "OFF"
                    off_time[t] = clock

    # Safety checks: every customer served exactly once, and no negative waits
    if sorted(map(str, (r["id"] for r in records))) != sorted(map(str, (c["id"] for c in customers))):
        raise RuntimeError("A customer was lost or served twice")
    if any(r["wait"] < -1e-9 for r in records):
        raise RuntimeError("Negative waiting time")

    paid_minutes = []
    for t, (start, end) in enumerate(shifts):
        went_home = off_time[t] if off_time[t] is not None else end
        paid_minutes.append(max(end, went_home) - start)

    return {"records": records, "busy": busy_time, "paid": paid_minutes}


def percentile(values, p):
    """Linear-interpolation percentile (same method as numpy's default)."""
    s = sorted(values)
    if not s:
        return float("nan")
    k = (len(s) - 1) * p / 100
    lo, hi = math.floor(k), math.ceil(k)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def metrics(result):
    """Summary measures for one simulated day."""
    recs = result["records"]
    waits = [r["wait"] for r in recs]
    n = len(waits)
    if n == 0:   # empty day: report cost, no waiting measures (instead of crashing)
        paid_h = sum(result["paid"]) / 60
        nan = float("nan")
        return {"customers": 0, "mean_wait": nan, "max_wait": nan, "p95_wait": nan, "pct_over_10": nan,
                "mean_wait_assist": nan, "mean_wait_other": nan, "worst_hour_mean": nan,
                "per_hour": {h: nan for h in range(7)}, "utilisation": 0.0,
                "paid_hours": paid_h, "cost": paid_h * TELLER_COST, "last_finish": nan}
    assist = [r["wait"] for r in recs if r["assist"]]
    other = [r["wait"] for r in recs if not r["assist"]]
    per_hour = {}
    for h in range(7):
        hw = [r["wait"] for r in recs if h * 60 <= r["arrival"] < (h + 1) * 60]
        per_hour[h] = sum(hw) / len(hw) if hw else float("nan")
    paid_h = sum(result["paid"]) / 60
    return {
        "customers": n,
        "mean_wait": sum(waits) / n,
        "max_wait": max(waits),
        "p95_wait": percentile(waits, 95),
        "pct_over_10": 100 * sum(w > 10 for w in waits) / n,
        "mean_wait_assist": sum(assist) / len(assist) if assist else float("nan"),
        "mean_wait_other": sum(other) / len(other) if other else float("nan"),
        "worst_hour_mean": max(v for v in per_hour.values() if v == v),
        "per_hour": per_hour,
        "utilisation": 100 * sum(result["busy"]) / sum(result["paid"]),
        "paid_hours": paid_h,
        "cost": paid_h * TELLER_COST,
        "last_finish": max(r["end"] for r in recs),
    }
