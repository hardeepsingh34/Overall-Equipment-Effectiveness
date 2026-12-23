"""Serves a simulated machine over the real S7 protocol, like an S7-1200 would."""

from snap7.server import Server
from snap7.type import SrvArea

from .machine import SimulatedMachine

DB_NUMBER = 10


class SimulatedPlc:
    def __init__(self, machine: SimulatedMachine, ip: str, port: int = 102):
        self.machine, self.ip, self.port = machine, ip, port
        self._memory = bytearray(machine.data.to_bytes())
        self._server = Server(log=False)
        self._server.register_area(SrvArea.DB, DB_NUMBER, self._memory, read_only=True)

    def start(self) -> None:
        self._server.start_to(self.ip, self.port)

    def step(self, seconds: float) -> None:
        self.machine.step(seconds)
        # One assignment, so a reader never sees half-updated values.
        self._memory[:] = self.machine.data.to_bytes()

    def stop(self) -> None:
        self._server.stop()
        self._server.destroy()
