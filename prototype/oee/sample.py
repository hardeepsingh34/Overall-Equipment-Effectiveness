"""Made-up production data, so the dashboard has something to show."""

from datetime import date, timedelta

import numpy as np
from sqlalchemy import insert

from .data import REASONS, SHIFTS, downtime, machines, production

# name: (ideal cycle seconds, average downtime minutes, speed, quality)
MACHINES = {
    "CNC-01": (45, 45, 0.94, 0.985),
    "CNC-02": (45, 75, 0.90, 0.975),
    "Press-01": (12, 60, 0.92, 0.990),
    "Moulding-01": (30, 95, 0.86, 0.955),
    "Packing-01": (6, 40, 0.89, 0.995),
}
REASON_WEIGHTS = [0.34, 0.25, 0.14, 0.13, 0.08, 0.06]
PLANNED_MIN = 450  # 8 hour shift less a 30 minute break


def seed(engine, days=90, end=None):
    rng = np.random.default_rng(42)
    end = end or date.today()
    prod, stops, key = [], [], 0
    for offset in range(days - 1, -1, -1):
        day = end - timedelta(days=offset)
        if day.weekday() == 6:  # closed on Sundays
            continue
        for name, (cycle, avg_down, speed, quality) in MACHINES.items():
            for shift in SHIFTS:
                key += 1
                factor = 1.25 if shift == "Night" else 1.0
                down = min(rng.gamma(4, avg_down * factor / 4), 300)
                split = rng.dirichlet(np.array(REASON_WEIGHTS) * 5) * down
                minutes = [round(float(m), 1) for m in split]
                run = PLANNED_MIN - sum(minutes)
                rate = float(np.clip(rng.normal(speed, 0.03), 0.6, 1.0))
                total = int(run * 60 / cycle * rate)
                good = int(rng.binomial(total, np.clip(rng.normal(quality, 0.006), 0.8, 1)))
                prod.append(dict(id=key, date=day, shift=shift, machine=name,
                                 planned_min=PLANNED_MIN, ideal_cycle_sec=cycle,
                                 total_count=total, good_count=good, source="sample"))
                stops += [dict(production_id=key, reason=r, minutes=m)
                          for r, m in zip(REASONS, minutes) if m > 0]
    with engine.begin() as con:
        con.execute(insert(machines), [dict(name=n, ideal_cycle_sec=v[0])
                                       for n, v in MACHINES.items()])
        con.execute(insert(production), prod)
        con.execute(insert(downtime), stops)
