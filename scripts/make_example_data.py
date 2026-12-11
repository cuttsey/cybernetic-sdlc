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
