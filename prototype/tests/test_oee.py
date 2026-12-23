import unittest
from datetime import date

import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from oee import data, sample
from oee.metrics import losses, summarise


def rec(**kw):
    base = dict(planned_min=420, downtime_min=47, ideal_cycle_sec=1.0,
                total_count=19271, good_count=18848, machine="A")
    return {**base, **kw}


class Metrics(unittest.TestCase):
    def test_textbook_example(self):
        r = summarise(pd.DataFrame([rec()])).iloc[0]
        self.assertAlmostEqual(r.availability, 0.8881, 4)
        self.assertAlmostEqual(r.performance, 0.8611, 4)
        self.assertAlmostEqual(r.quality, 0.9780, 4)
        self.assertAlmostEqual(r.oee, 0.7479, 4)

    def test_factors_multiply_to_oee_across_machines(self):
        df = pd.DataFrame([rec(), rec(machine="B", ideal_cycle_sec=30, total_count=600, good_count=400)])
        r = summarise(df).iloc[0]
        self.assertAlmostEqual(r.availability * r.performance * r.quality, r.oee)

    def test_fully_stopped_shift_is_zero(self):
        r = summarise(pd.DataFrame([rec(downtime_min=420, total_count=0, good_count=0)])).iloc[0]
        self.assertEqual(r.oee, 0)
        self.assertTrue(pd.isna(r.performance))

    def test_losses_explain_all_lost_time(self):
        df = pd.DataFrame([rec()])
        r = summarise(df).iloc[0]
        self.assertAlmostEqual(losses(df).sum(), r.planned_min - r.good_min)


class Database(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", poolclass=StaticPool)
        data.meta.create_all(self.engine)
        self.addCleanup(self.engine.dispose)

    def save(self, **kw):
        args = dict(date=date(2026, 1, 5), shift="Morning", machine="M1", planned_min=450,
                    total_count=100, good_count=95, stops={"Breakdown": 30, "Changeover": 20})
        data.add_record(self.engine, **{**args, **kw})

    def test_save_and_load(self):
        data.add_machine(self.engine, "M1", 30)
        self.save()
        row = data.load_production(self.engine).iloc[0]
        self.assertEqual((row.downtime_min, row.ideal_cycle_sec, row.source), (50, 30, "entered"))

    def test_rejects_bad_records(self):
        data.add_machine(self.engine, "M1", 30)
        self.save()
        for bad in ({}, {"shift": "Night", "good_count": 101},
                    {"shift": "Night", "stops": {"Breakdown": 451}}):
            with self.assertRaises(ValueError):
                self.save(**bad)
        self.assertEqual(len(data.load_production(self.engine)), 1)

    def test_clear_sample_keeps_entered_records(self):
        sample.seed(self.engine, days=7, end=date(2026, 1, 10))
        self.save(machine="CNC-01", date=date(2026, 2, 1))
        data.clear_sample(self.engine)
        left = data.load_production(self.engine)
        self.assertEqual(left["source"].tolist(), ["entered"])
        self.assertEqual(len(data.load_downtime(self.engine)), 2)
        self.assertEqual(len(data.load_machines(self.engine)), 5)


if __name__ == "__main__":
    unittest.main()
