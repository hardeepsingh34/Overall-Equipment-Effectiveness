# OEE dashboard

Reads four Siemens S7-1200 PLCs and shows their OEE on five LED screens: one per
machine and one for all four. Python (FastAPI, snap7), PostgreSQL and React.

## Progress

- [x] Phase 1: structure, database, login, PLC simulator
- [x] Phase 2: PLC scan, connection and field mapping
- [x] Phase 3: OEE, shifts, breaks and reasons
- [x] Phase 4: LED screens and operator page
- [x] Phase 5: dashboard editor
- [x] Phase 6: reports, Windows auto-start, backups
- [ ] Testing on the real PLCs and LEDs: see `docs/site-test.md`

## Set up (once)

Needs Python 3.12 or later, Node.js and PostgreSQL. In PowerShell, from this folder:

    npm --prefix frontend install
    npm --prefix frontend run build
    cd backend
    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements-dev.txt
    .venv\Scripts\python -m app.cli setup

Setup asks for your PostgreSQL `postgres` password, then for a new website password.
It creates a database called `oee` with its own limited user `oee_app`, and saves the
settings in `backend/.env`. That file holds passwords, so never commit it.

## Run

From the `backend` folder:

    .venv\Scripts\python -m app.cli run        # website and collector: http://localhost:8000
    .venv\Scripts\python -m simulator          # four pretend PLCs, in a second terminal

After updating the code, first run `.venv\Scripts\python -m app.cli migrate`.

The collector reads each PLC once a second and must keep running to record production.
`app.cli serve` and `app.cli collect` start the website and the collector separately.

The simulated PLCs are at 127.0.0.1 to 127.0.0.4, each with the OEE data in DB10.

## Connect a PLC

1. Open **PLCs** and scan the network, such as 192.168.0.0/24 (127.0.0.0/29 for the simulator).
   A PLC that the scan misses can be added by IP address.
2. Press **Add**, name the machine, and press **Test connection**.
3. Fill in the addresses with **Search the PLC**, **Import from TIA Portal**, or by hand.
4. Check the live values against the machine, then press **Save addresses**.

### Machines with Modbus TCP

For an HMI, another make of PLC, or a gateway, choose **Modbus TCP** as the connection, set the unit ID and
type the addresses from the device's register list:

| Kind | Write | Or, counted from 1 |
|---|---|---|
| Holding register | `HR0` | `40001` |
| Input register | `IR0` | `30001` |
| Coil | `CO0` | `00001` |
| Discrete input | `DI0` | `10001` |
| One bit of a register | `HR5.3` | `40006.3` |

A 32-bit count uses two registers: choose DINT and give the first one. If it shows a far too large number, change the
order of 32-bit values under **Connection details**. The app only reads. The simulated machines also answer over
Modbus on port 502: total count `HR0` and reject count `HR2` (DINT), status `HR4`, breakdown reason `HR5`.

## Connect the LED screens

1. In `backend/.env`, change `OEE_HOST=127.0.0.1` to `OEE_HOST=0.0.0.0`, then restart the app.
2. If Windows Firewall asks, allow Python on **private** networks only.
3. Give this PC a fixed IP address, so the screen addresses never change.
4. Open the address shown on the **Screens** page in each LED's browser. It needs no login.

Anyone on the plant network can then open the screens and the login page. The site uses plain HTTP,
so keep it on a trusted network and never open it to the internet.

## Design the screens

Open **Screens** and press **Edit design**. Drag a component to move it, pull any side or corner to resize it, and
click it to change its data, colours and text size. **PLC value** shows any DB address you type. **Line graph** shows a figure for
each hour of the shift, and **Pie chart** shows how time, parts or reasons are divided.

Changes are saved as a draft. The LED only changes when you press **Publish**. The last 20 earlier versions
are kept, and can be loaded again. Deleting a component never stops data being recorded.

A published design for the screen showing all machines does not change when a PLC is added later. Add the new
machine by hand, or press **Use the default design**.

## Targets and parts

On the **Plan** page, enter the good parts each line should make in each shift. **Copy the last plan** saves typing.
If you change a shift's start time, enter the plans for that shift again. The page also holds the part list with ideal cycle times.
Operators choose the part they are running. Until they do, the ideal cycle time of the PLC is used.

## Lines that only send a count

If a PLC has no machine status, map only the total count. The line is **running** while parts arrive and
**stopped** when none arrive for the time set on the PLC page (60 seconds by default, and at least two cycles).
The stop is counted from the last part. When an operator gives it a Machine reason, it becomes a breakdown.

## Operators

Add operators on the **Users** page. They log in on a phone or PC, choose a machine, and pick the
reason for each breakdown, stop, or idle time over a minute in this shift or the last one. They can enter rejects for machines whose
reject reasons are set to come from the operator (PLC settings).

## Andon: calls for help

On the operator page, press **Maintenance**, **Material**, **Quality** or **Supervisor** to call for help. A flashing red
bar appears on the machine's LED and on the combined screen. It turns yellow when somebody presses **I am coming**
and goes away with **Solved**. A machine that is stopped or broken down for 5 minutes raises an alert by itself; change
the time on the **Shifts** page. **Reports** shows how long calls took to be answered and solved. Nothing is sent to a
machine, so a real light or buzzer needs separate hardware.

## Losses

On the **Reasons** page, give each loss reason a category: Machine, Material, Method or Manpower. **Reports** then shows
the lost time by category (level 1) and by reason (level 2), a waterfall from planned time to good parts, and scrap by day.
Changing a reason's category also changes it in reports about the past.

## How OEE is calculated

- Planned time = shift less breaks
- Availability = running time / planned time
- Performance = ideal cycle time x parts / running time
- Quality = good parts / all parts
- OEE = Availability x Performance x Quality

- **No data:** time when a PLC cannot be read for more than 5 seconds, or this PC is off, is left out
  of OEE and shown as "no data". Parts made in that time are not counted.
- **Shutdowns** lower Availability, unless this is switched off on the Shifts page.
- **Breaks:** parts made during a break count as parts, but not towards Performance.
- **Stops** lower Availability, with or without a reason.
- **Finished shifts** are saved a few minutes after they end. Later changes to shifts or settings do not alter them.

## Reports

**Reports** covers finished shifts, for up to a year at a time, and downloads as PDF or Excel. Trends can be
shown by day, week or month, and a report of one day also lists every hour. Percentages for a period
are worked out from its total times and parts. They are not averages of the daily percentages.

## Review meetings

**Meeting** has two views, with a **Full screen** button. **Tier 3: daily** shows the last day with production for each line,
today's plan, and the trends of the last 14 days. **Tier 4: monthly** shows a month, its losses, and the last 12 months.

## Daily email

The app can email yesterday's production, with a PDF and an Excel file, every morning. This sends production figures
outside this PC, so get the IT team's approval first. Ask them for the mail server, and add its details to `backend/.env`:

    OEE_SMTP_HOST=mail.example.com
    OEE_SMTP_PORT=587
    OEE_SMTP_SECURITY=starttls
    OEE_SMTP_USER=oee@example.com
    OEE_SMTP_PASSWORD=...
    OEE_SMTP_FROM=oee@example.com

`OEE_SMTP_SECURITY` is `starttls`, `ssl` (usually port 465) or `none` (only without a user name). Restart the app, then on
the **System** page enter who gets the email, press **Send yesterday's report now** to test it, and tick **Send every day**.
If sending fails, the app tries again every 10 minutes, and the reason is shown there.

## Start with Windows

After setup, open PowerShell **as administrator** in this folder:

    powershell -ExecutionPolicy Bypass -File scripts\autostart.ps1 -AllowScreens

The app then starts with the PC, before anyone logs in, and restarts itself after a problem. `-AllowScreens` also
opens the website's port in Windows Firewall, for the local private network only. Use `-Remove` to undo both.
Turn off sleep in the Windows power settings: nothing is recorded while the PC sleeps.

To restart the app, for example after changing `.env`:

    Stop-ScheduledTask 'OEE dashboard'; Start-ScheduledTask 'OEE dashboard'

Messages and errors are saved in `backend/logs`.

## Backups

`app.cli run` makes a backup every day and keeps the last 30, in `backups`. To keep them on another disk, add a line
such as `OEE_BACKUP_DIR=E:/OEE backups` to `backend/.env`. Backups contain the website's users and hashed passwords.

    .venv\Scripts\python -m app.cli backup                    # make one now
    .venv\Scripts\python -m app.cli restore <file.dump>       # stop the app first

Restoring replaces all data, asks you to confirm, and first saves a copy of what was there.
`backend/.env` is not in the backups. Keep a copy of it somewhere safe.

## Test

From the `backend` folder:

    .venv\Scripts\python -m pytest

The tests start their own temporary PostgreSQL server and never use your real database.

## Structure (MVC)

| Part | Folder |
|---|---|
| Model: database tables | `backend/app/models` |
| View: React pages | `frontend/src` |
| Controller: API routes | `backend/app/controllers` |
| Business rules | `backend/app/services` |
| Collector | `backend/app/workers` |
| Live data for the screens | `backend/app/websocket` |
| Database queries | `backend/app/repositories` |
| Request and response checks | `backend/app/schemas` |
| PLC reading, scanning, TIA import | `backend/app/plc` |
| Settings, database, login security | `backend/app/core` |
| Database changes (Alembic) | `backend/migrations` |
| Simulated PLCs | `backend/simulator` |
| For the PLC team | `docs/plc` |

React -> Controller -> Service -> Repository -> Database

To change a table: edit the model, then from `backend` run
`.venv\Scripts\python -m alembic revision --autogenerate -m "what changed"`, check the new file,
and run `.venv\Scripts\python -m app.cli migrate`.

`prototype/` holds the first version with sample data, kept for reference.
