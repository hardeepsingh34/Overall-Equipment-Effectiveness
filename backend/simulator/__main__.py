"""Run four simulated PLCs: python -m simulator (Ctrl+C to stop)"""

import argparse
import logging
import sys
import time

from app.plc.oee_db import Status

from .machine import SimulatedMachine
from .modbus import SimulatedModbus
from .plc import DB_NUMBER, SimulatedPlc


def machines(seed=None) -> list[SimulatedMachine]:
    seeds = [None] * 4 if seed is None else range(seed, seed + 4)
    return [
        SimulatedMachine("Machine 1", 4.0, 0.95, 0.02, seed=seeds[0]),
        SimulatedMachine("Machine 2", 6.0, 0.90, 0.04, seed=seeds[1]),
        SimulatedMachine("Machine 3", 3.0, 0.88, 0.03, seed=seeds[2]),
        # Stands in for a PLC that has no breakdown or reject reasons.
        SimulatedMachine("Machine 4", 8.0, 0.93, 0.05, sends_reasons=False, seed=seeds[3]),
    ]


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m simulator")
    parser.add_argument("--port", type=int, default=102, help="S7 port (default 102)")
    parser.add_argument("--modbus-port", type=int, default=502, help="Modbus port (default 502, 0 for none)")
    parser.add_argument("--speed", type=float, default=1, help="time multiplier, e.g. 10")
    parser.add_argument("--seed", type=int, help="repeat the same run each time")
    args = parser.parse_args()
    logging.getLogger("snap7").setLevel(logging.ERROR)

    plcs = [SimulatedPlc(m, f"127.0.0.{i}", args.port) for i, m in enumerate(machines(args.seed), 1)]
    started = []
    try:
        for plc in plcs:
            plc.start()
            started.append(plc)
            print(f"{plc.machine.name}: {plc.ip} port {plc.port}, DB{DB_NUMBER}")
        if args.modbus_port:
            try:
                for plc in plcs:
                    server = SimulatedModbus(plc.machine, plc.ip, args.modbus_port)
                    server.start()
                    started.append(server)
                print(f"The same machines also answer over Modbus TCP on port {args.modbus_port}.")
            except OSError as err:
                print(f"No Modbus, because port {args.modbus_port} cannot be used: {err}")
        print("Press Ctrl+C to stop.")
        last, seen = time.monotonic(), {}
        while True:
            time.sleep(0.5)
            now = time.monotonic()
            for plc in plcs:
                plc.step((now - last) * args.speed)
                data = plc.machine.data
                if seen.get(plc.ip) != data.status:
                    seen[plc.ip] = data.status
                    print(f"{time.strftime('%H:%M:%S')} {plc.machine.name}: "
                          f"{Status(data.status).name.lower()}, {data.total_count} parts", flush=True)
            last = now
    except KeyboardInterrupt:
        return 0
    except Exception as err:
        print(f"Could not run the simulator: {err}", file=sys.stderr)
        return 1
    finally:
        for plc in started:
            plc.stop()


if __name__ == "__main__":
    sys.exit(main())
