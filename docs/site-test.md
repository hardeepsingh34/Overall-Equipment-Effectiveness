# Testing on the real machines

Start with one PLC and one LED. Add the others only when everything below works.

## 1. One PLC

- [ ] The PLC team has added the OEE data block (`docs/plc`), or you have the DB addresses.
- [ ] This PC reaches the PLC: `Test-NetConnection <PLC address> -Port 102` shows `TcpTestSucceeded : True`.
- [ ] **PLCs** > scan finds it, and **Test connection** works.
- [ ] **Search the PLC** finds the block, and the live values match TIA Portal's watch table.

| Problem | Likely cause |
|---|---|
| Scan finds nothing | Wrong network, cable, or a firewall between the PC and the PLC |
| Connects, but no block is found | Optimized block access is on, or PUT/GET is not allowed |
| Values are clearly wrong | Wrong offset or data type. Compile the block and compare the offsets |
| "The PLC heartbeat has stopped" | The CPU is in STOP, or the program does not change the heartbeat |

For a Modbus device, test port 502 instead and compare the values with the device's own screen:

| Problem | Likely cause |
|---|---|
| Connects, but does not answer in time | Wrong unit ID |
| "The device does not have this address" | The register list counts from 1: try one address lower |
| The count is far too large | The two registers are in the other order: see **Connection details** |

## 2. Compare with the machine

- [ ] Run, stop and fault the machine. The **Live** page follows within 2 seconds each time.
- [ ] Note the PLC's total count, wait 30 minutes, and compare the change with the app. They must be equal.
- [ ] Make a known number of rejects and check the count and the reason.
- [ ] Unplug the PLC's network cable for a minute. The app shows "No data", then recovers by itself.
- [ ] Performance stays at or below about 100%. If not, correct the ideal cycle time.

## 3. One LED

- [ ] Open the address from **Screens** in the LED's browser. It is readable from the shop floor.
- [ ] Leave it on for a day. It still updates, and does not go to sleep.
- [ ] Restart the PC. The LED recovers without anyone touching it.

## 4. Before relying on the figures

- [ ] Shifts, breaks and working days are right.
- [ ] Reasons have proper names.
- [ ] One full shift in **Reports** matches the paper record.
- [ ] Automatic start works after a PC restart, and a backup appears the next day.
- [ ] The PC and every PLC have fixed IP addresses.
- [ ] The simulator is not running, and its PLCs are deleted.
