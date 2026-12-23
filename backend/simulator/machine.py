"""A pretend machine that runs, stops, breaks down and rejects parts."""

import random

from app.plc.oee_db import OeeData, Status

# State -> average seconds spent in it
AVERAGE_SECONDS = {Status.RUNNING: 600, Status.IDLE: 45, Status.BREAKDOWN: 120, Status.SHUTDOWN: 300}


class SimulatedMachine:
    def __init__(self, name: str, ideal_cycle_sec: float, speed: float = 0.92,
                 reject_rate: float = 0.03, sends_reasons: bool = True, seed: int | None = None):
        self.name = name
        self.speed = speed
        self.reject_rate = reject_rate
        self.sends_reasons = sends_reasons
        self.random = random.Random(seed)
        self.data = OeeData(status=Status.RUNNING, ideal_cycle_sec=ideal_cycle_sec)
        self._left = self._duration(Status.RUNNING)
        self._part = 0.0
        self._clock = 0.0

    def step(self, seconds: float) -> None:
        """Move the machine forward in time."""
        self._clock += seconds
        self.data.heartbeat = int(self._clock) % 32768
        while seconds > 0:
            used = min(seconds, self._left)
            if self.data.status == Status.RUNNING:
                self._produce(used)
            seconds -= used
            self._left -= used
            if self._left <= 0:
                self._change_state()

    def _produce(self, seconds: float) -> None:
        self._part += seconds * self.speed / self.data.ideal_cycle_sec
        while self._part >= 1:
            self._part -= 1
            self.data.total_count += 1
            if self.random.random() < self.reject_rate:
                self.data.reject_count += 1
                if self.sends_reasons:
                    self.data.rejects_by_reason[self.random.choice([0, 0, 0, 1, 1, 2, 3])] += 1

    def _change_state(self) -> None:
        if self.data.status == Status.RUNNING:
            self.data.status = self.random.choices(
                [Status.IDLE, Status.BREAKDOWN, Status.SHUTDOWN], [6, 3, 1])[0]
        else:
            self.data.status = Status.RUNNING
        broken = self.data.status == Status.BREAKDOWN
        self.data.breakdown_reason = self.random.randint(1, 5) if broken and self.sends_reasons else 0
        self._left = self._duration(self.data.status)

    def _duration(self, status: int) -> float:
        return max(5.0, self.random.expovariate(1 / AVERAGE_SECONDS[status]))
