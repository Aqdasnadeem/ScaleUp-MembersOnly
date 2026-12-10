# scale-up-backend

## Backend setup

The production Python dependencies are listed in
`backend\requirements.txt`. From the repository root, install them with:

```powershell
python -m pip install -r backend\requirements.txt
```

Run the API and worker in separate terminals from `backend\`:

```powershell
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
python -m app.worker
```

There is currently no deployment manifest or automatic migration runner in
this repository; these are the documented manual install, startup, and
migration paths.

## PostgreSQL schema

The schema targets PostgreSQL. Set the standard libpq connection variables
(`PGHOST`, `PGPORT`, `PGUSER`, `PGPASSWORD`, and `PGDATABASE`) for a dedicated
development or test database. For a new database, apply migrations 001–005 in
order, then the seed script, from the repository root:

```powershell
psql -X -v ON_ERROR_STOP=1 -d $env:PGDATABASE -f db\001_create_core_tables.up.sql
psql -X -v ON_ERROR_STOP=1 -d $env:PGDATABASE -f db\002_create_data_tables.up.sql
psql -X -v ON_ERROR_STOP=1 -d $env:PGDATABASE -f db\003_create_indexes.up.sql
psql -X -v ON_ERROR_STOP=1 -d $env:PGDATABASE -f db\004_constraints.up.sql
psql -X -v ON_ERROR_STOP=1 -d $env:PGDATABASE -f db\005_add_feedback_sentiment.up.sql
psql -X -v ON_ERROR_STOP=1 -d $env:PGDATABASE -f db\seed.sql
```

For an existing database already at 004, apply only pending forward migrations
in order; do not rerun earlier migrations. These migrations are not
idempotent. `db\002_create_data_tables.up.sql` is the authoritative P2-07
schema for the current application.

The seed script is safe to rerun for its sample businesses and uploaded data.
It creates two development-only users, both with password `DemoOnly!2026`:
`demo.cedar@scaleup.local` and `demo.coffee@scaleup.local`. Do not use these
credentials outside local testing.

`db\000_drop_all.down.sql` drops all schema tables; only run it against a
disposable database. The P2-07 database contract is documented in
[docs/CONTRACT.md](docs/CONTRACT.md).

## Tests

From `backend\`, install test dependencies and run the complete suite with:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

The complete suite uses `backend\tests\conftest.py`, which creates and drops a
uniquely named disposable database using the PostgreSQL server and credentials
in the `PG*` environment variables. It clears `PGDATABASE`, connects to the
`postgres` database, and drops only the exact generated test database. The
`PGHOST` and `PGUSER` still select the server and role, so run it only with a
test-safe PostgreSQL server and role. The PostgreSQL-free sentiment unit tests
can be run without that fixture using `python -m pytest --noconftest unit_tests`.
