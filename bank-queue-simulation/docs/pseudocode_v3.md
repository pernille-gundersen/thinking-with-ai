# Pseudocode v3 (v2 + input validation and integrity checks added during testing)
```
FOR each day (sheets, or days generated with a fixed seed):
    FOR each strategy (roster + queue rule):
        results <- SIMULATE(day, strategy)       # common random numbers

FUNCTION SIMULATE(customers, shifts, rule)
    reject invalid input (shift < 4 h, > 6 counters, unknown rule)
    events <- arrivals + shift starts + shift ends (sorted by time)
    WHILE events remain:
        clock <- time of next event
        FOR every event at this time:
            arrival      -> add customer to queue
            shift start  -> teller becomes IDLE
            shift end    -> IF clock = 16:00: closed (tellers stay)
                            ELSE IF idle: teller goes home
                            ELSE: leave after current customer
            service done -> teller IDLE (or goes home if leaving)
        WHILE queue not empty AND an IDLE teller exists:
            next <- FCFS, or assistance first then arrival order
            wait <- clock - arrival(next)
            teller BUSY; schedule "service done" at clock + service
        IF closed AND queue empty: idle tellers go home
    check: every customer served once, no negative waits
    RETURN waits, busy time, paid time
```
