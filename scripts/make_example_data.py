"""Generate the synthetic readings used by the worked example. Seeded, so output is stable."""

import csv
import datetime
import pathlib
import random

ROOT = pathlib.Path(__file__).resolve().parent.parent
rng = random.Random(42)


def daily(start, n, mean, sd, lo=0.0):
    day = datetime.date.fromisoformat(start)
    rows = []
    for i in range(n):
        rows.append(((day + datetime.timedelta(days=i)).isoformat(), round(max(lo, rng.gauss(mean, sd)), 2)))
    return rows


def write(path, rows):
    path = ROOT / path
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as handle:
        out = csv.writer(handle, lineterminator="\n")
        out.writerow(["date", "value"])
        out.writerows(rows)


# flow: 60 baseline days, then 14 days after the AI-assisted review process was introduced
flow = daily("2026-09-28", 60, 6.0, 1.0) + daily("2026-11-27", 14, 3.4, 0.6)
escapes_base = daily("2026-09-28", 60, 2.0, 0.5)
escapes_now = daily("2026-11-27", 14, 2.0, 0.5)
latency = daily("2026-09-28", 74, 310, 18)

write("data/readings/flow.time_to_first_review_hours.csv", flow)
write("data/readings/health.escaped_defects.csv", escapes_base + escapes_now)
write("data/readings/health.p95_latency_ms.csv", latency)

base_months = ["2025-09", "2025-10", "2025-11", "2025-12", "2026-01", "2026-02", "2026-03", "2026-04", "2026-05", "2026-06", "2026-07", "2026-08"]
outcome = [(m + "-28", round(rng.gauss(4000, 120))) for m in base_months] + [("2026-09-28", 3550), ("2026-10-28", 2850)]
write("data/readings/outcome.address_change_contacts.csv", outcome)

# scenario: gaming. Flow still improves, but escapes drift up while staying inside 3 sigma.
gaming = [3.0, 2.6, 3.2, 1.8, 3.1, 2.9, 3.3, 1.7, 3.0, 3.2, 2.8, 3.4, 3.1, 3.0]
day = datetime.date.fromisoformat("2026-11-27")
write("scenarios/gaming/data/readings/health.escaped_defects.csv",
      escapes_base + [((day + datetime.timedelta(days=i)).isoformat(), v) for i, v in enumerate(gaming)])


# ---------------------------------------------------------------------------------------------
# Behaviour readings for MOD-0001. A separate generator keeps the readings above unchanged.
# ---------------------------------------------------------------------------------------------
rng2 = random.Random(7)
dates = [d for d, _ in outcome]  # 12 baseline months, then the two months after release


def by_circumstance(means, sds, after, lo=0.0, hi=100.0):
    rows = []
    for circ in means:
        for i, d in enumerate(dates):
            value = rng2.gauss(means[circ], sds[circ]) if i < 12 else after[circ][i - 12]
            rows.append((d, circ, round(min(hi, max(lo, value)), 1)))
    return rows


def write3(path, rows):
    path = ROOT / path
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as handle:
        out = csv.writer(handle, lineterminator="\n")
        out.writerow(["date", "circumstance", "value"])
        out.writerows(rows)


completed = by_circumstance(
    {"CIR-1": 71, "CIR-2": 58, "CIR-3": 72},
    {"CIR-1": 2, "CIR-2": 3, "CIR-3": 2},
    {"CIR-1": [87.5, 89.0], "CIR-2": [81.0, 84.0], "CIR-3": [75.5, 77.0]},
)
repeats = by_circumstance({"CIR-4": 26}, {"CIR-4": 1.5}, {"CIR-4": [17.0, 15.0]})

# Demand: the contacts counted above, split by what the customer was trying to do. Totals match the outcome reading.
SHARES = [("CIR-1", 0.49), ("CIR-2", 0.30), ("CIR-3", 0.15), ("unmapped", 0.06)]


def demand_rows(total_by_date, shares):
    rows = []
    for d, total in total_by_date:
        counts = [round(total * s) for _, s in shares[:-1]]
        counts.append(total - sum(counts))
        rows += [(d, name, c) for (name, _), c in zip(shares, counts)]
    return rows


write3("data/readings/behaviour.change_completed.csv", completed)
write3("data/readings/behaviour.repeat_requests.csv", repeats)
write3("data/readings/model.demand.csv", demand_rows(outcome, SHARES))

# scenario: hidden-group. The headline outcome is still met, but a month later people who fail the checks are being left behind.
hidden = [r for r in completed] + [("2026-11-28", "CIR-1", 90.0), ("2026-11-28", "CIR-2", 85.0), ("2026-11-28", "CIR-3", 58.0)]
write3("scenarios/hidden-group/data/readings/behaviour.change_completed.csv", hidden)

# scenario: unmodelled-demand. A new kind of contact appears that no circumstance in the model accounts for.
shifted = demand_rows(outcome[:-1], SHARES) + demand_rows([outcome[-1]], [("CIR-1", 0.38), ("CIR-2", 0.24), ("CIR-3", 0.14), ("unmapped", 0.24)])
write3("scenarios/unmodelled-demand/data/readings/model.demand.csv", shifted)
