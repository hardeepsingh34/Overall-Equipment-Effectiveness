import json
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from datetime import date, timedelta
from pathlib import Path

import uvicorn

from oee import data, sample
from oee.api import create_app


class Api(unittest.TestCase):
    """Runs the real server on a free port with a temporary database."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.engine = data.connect(f"sqlite:///{Path(tmp.name).as_posix()}/test.db")
        self.addCleanup(self.engine.dispose)
        sample.seed(self.engine, days=60, end=date(2026, 3, 31))
        self.server = uvicorn.Server(uvicorn.Config(
            create_app(self.engine), host="127.0.0.1", port=0, log_level="error"))
        thread = threading.Thread(target=self.server.run)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(setattr, self.server, "should_exit", True)
        deadline = time.time() + 15
        while not self.server.started and time.time() < deadline:
            time.sleep(0.02)
        port = self.server.servers[0].sockets[0].getsockname()[1]
        self.base = f"http://127.0.0.1:{port}/api/"

    def call(self, path, method="GET", body=None):
        req = urllib.request.Request(self.base + path, method=method,
                                     data=json.dumps(body).encode() if body else None,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as res:
                raw, status = res.read().decode(), res.status
        except urllib.error.HTTPError as err:
            raw, status = err.read().decode(), err.code
            err.close()
        return status, json.loads(raw) if raw[:1] in "{[" else raw

    def record(self, **kw):
        return {"date": "2026-04-01", "shift": "Morning", "machine": "CNC-01", "planned_min": 450,
                "total_count": 500, "good_count": 490, "stops": {"Breakdown": 30}, **kw}

    def test_dashboard(self):
        status, d = self.call("dashboard?days=30")
        self.assertEqual((status, d["start"], d["end"]), (200, "2026-03-02", "2026-03-31"))
        k = d["kpis"]
        self.assertAlmostEqual(k["availability"] * k["performance"] * k["quality"], k["oee"])
        self.assertIsNotNone(d["change"])
        self.assertEqual(len(d["machines"]), 5)
        self.assertAlmostEqual(d["reasons"][-1]["cumulative"], 1)

    def test_filters(self):
        _, d = self.call("dashboard?days=7&machine=CNC-01&machine=CNC-02&shift=Night")
        self.assertEqual({m["machine"] for m in d["machines"]}, {"CNC-01", "CNC-02"})
        self.assertEqual(d["shifts"], ["Night"])
        self.assertEqual(self.call("dashboard?start=2026-03-05&end=2026-03-01")[0], 400)
        self.assertTrue(self.call("dashboard?start=2020-01-01&end=2020-01-02")[1]["empty"])
        _, csv = self.call("records.csv?start=2026-03-02&end=2026-03-02&machine=CNC-01")
        self.assertEqual(len(csv.strip().split("\n")), 4)

    def test_stopped_shift_is_valid_json(self):
        self.call("records", "POST", self.record(total_count=0, good_count=0, stops={"Breakdown": 450}))
        status, d = self.call("dashboard?start=2026-04-01&end=2026-04-01")
        self.assertEqual((status, d["kpis"]["oee"], d["kpis"]["performance"]), (200, 0, None))

    def test_saving_and_rejecting(self):
        self.assertEqual(self.call("records", "POST", self.record())[0], 201)
        future = str(date.today() + timedelta(days=2))
        for bad in (self.record(), self.record(shift="Night", good_count=501),
                    self.record(shift="Noon"), self.record(machine="Nope"),
                    self.record(shift="Night", date=future)):
            self.assertEqual(self.call("records", "POST", bad)[0], 400, bad)
        self.assertEqual(self.call("records", "POST", self.record(total_count=-1))[0], 422)

    def test_clear_sample(self):
        self.call("machines", "POST", {"name": "New-01", "ideal_cycle_sec": 20})
        self.call("records", "POST", self.record(machine="New-01"))
        self.assertEqual(self.call("sample", "DELETE")[0], 200)
        _, o = self.call("options")
        self.assertEqual((o["sample_count"], o["first"], o["last"]), (0, "2026-04-01", "2026-04-01"))
        self.assertIn("New-01", o["machines"])


if __name__ == "__main__":
    unittest.main()
