"""Serves a simulated machine over Modbus TCP, as an HMI or gateway would.

HR0 total count and HR2 reject count (DINT), HR4 status and HR5 breakdown reason (INT),
HR6 ideal cycle time (REAL), CO0 running. It answers to every unit ID.
"""

import socketserver
import struct
import threading

from .machine import SimulatedMachine

REGISTERS = 8


class _Handler(socketserver.BaseRequestHandler):
    def _receive(self, size: int) -> bytes:
        data = b""
        while len(data) < size:
            part = self.request.recv(size - len(data))
            if not part:
                raise ConnectionError
            data += part
        return data

    def handle(self) -> None:
        try:
            while True:
                number, _, length, unit = struct.unpack(">HHHB", self._receive(7))
                answer = self.server.answer(self._receive(length - 1))
                self.request.sendall(struct.pack(">HHHB", number, 0, len(answer) + 1, unit) + answer)
        except (OSError, struct.error):
            pass  # the reader went away


class SimulatedModbus(socketserver.ThreadingTCPServer):
    daemon_threads = True

    def __init__(self, machine: SimulatedMachine, ip: str, port: int = 502):
        super().__init__((ip, port), _Handler)
        self.machine = machine

    def start(self) -> None:
        threading.Thread(target=self.serve_forever, args=(0.1,), daemon=True).start()

    def stop(self) -> None:
        self.shutdown()
        self.server_close()

    def answer(self, request: bytes) -> bytes:
        function = request[0]
        if function not in (1, 3):
            return bytes([function | 0x80, 1])  # nothing can be written
        start, quantity = struct.unpack(">HH", request[1:5])
        data = self.machine.data
        if not quantity or start + quantity > (REGISTERS if function == 3 else 1):
            return bytes([function | 0x80, 2])
        if function == 1:
            return bytes([1, 1, data.status == 1])
        raw = struct.pack(">iihhf", data.total_count, data.reject_count, data.status, data.breakdown_reason,
                          data.ideal_cycle_sec)[start * 2:(start + quantity) * 2]
        return bytes([3, len(raw)]) + raw
