# OEE dashboard

Tracks Overall Equipment Effectiveness by machine, shift and day.
React front end, Python (FastAPI) API, SQLite or PostgreSQL database.

## Set up

Needs Python and Node.js. Do this once, from this folder:

    python -m pip install -r requirements.txt
    npm --prefix web install
    npm --prefix web run build

## Run

    python main.py

Then open http://localhost:8000. If `data/oee.db` does not exist, it is created
with 90 days of **made-up sample data**. Remove that from the Enter data page.

## Change the pages

Keep `python main.py` running, and in a second terminal run:

    npm --prefix web run dev

Open the address it prints. Edits in `web/src` show up straight away. When you
finish, run the build command again so `main.py` serves the new version.

## Formula

- Availability = run time / planned time
- Performance = ideal cycle time x total parts / run time
- Quality = good parts / total parts
- OEE = Availability x Performance x Quality

Groups are calculated from summed totals, not averaged percentages. Across
machines with different cycle times, quality is weighted by ideal cycle time.

## PostgreSQL

    python -m pip install "psycopg[binary]"
    $env:OEE_DATABASE_URL = "postgresql+psycopg://user:password@localhost:5432/oee"
    python main.py

The database must already exist. The app creates its `oee_` tables and does not
add sample data.

## Access

There is no login, so the server only accepts connections from this computer.
Add a login before opening it to a network.

## Files

- `main.py`: starts the server
- `oee/metrics.py`: OEE calculations
- `oee/report.py`: figures for the dashboard page
- `oee/api.py`: web API
- `oee/data.py`: tables, loading and saving, shift names, downtime reasons
- `oee/sample.py`: sample data
- `web/src`: React pages, charts and styles

## Test

    python -m unittest
