# OEE data block for the PLC team

Add the same data block to all four S7-1200 PLCs and copy the machine's values
into it. The app only reads this block and never writes to the PLC.

## Add it

1. In TIA Portal, add `OEE_Data.db` under **External source files**.
2. Right-click it and choose **Generate blocks from source**.
3. Give it the same number in every PLC. The simulator uses **DB10**.
4. In the block's **Properties > Attributes**, check that **Optimized block access** is off.
5. In the CPU's **Properties > Protection**, allow **PUT/GET communication** from remote partners,
   where the CPU has that option.
6. Compile and check that the offsets match the table below, then download.

PUT/GET has no password. Keep the PLCs on their own wired network, not on the Wi-Fi.

## Layout (60 bytes)

| Offset | Name | Type | Meaning |
|---|---|---|---|
| 0.0 | Identification | Word | Always `16#0EE1` |
| 2.0 | Status | Int | 1 running, 2 idle, 3 breakdown, 4 shutdown |
| 4.0 | BreakdownReason | Int | Reason code during a breakdown, otherwise 0 |
| 6.0 | TotalCount | DInt | All parts made, good and rejected |
| 10.0 | RejectCount | DInt | Rejected parts |
| 14.0 to 50.0 | RejectByReason[1..10] | DInt each | Rejected parts for each reason |
| 54.0 | Heartbeat | Int | Must change every second |
| 56.0 | IdealCycleTime | Real | Fastest time for one part, in seconds |

## Notes

- **Heartbeat:** add 1 every second and go back to 0 after 32000. Without it, a PLC in STOP looks
  like a running machine, because its last values can still be read.
- **Counters:** let them keep counting up. The app works from the differences, so a reset is fine.
- **No reasons available?** Leave BreakdownReason and RejectByReason at 0. An operator can then enter
  reasons in the app.
