# scale-up-backend

## PostgreSQL schema

The schema targets PostgreSQL. Set the standard libpq connection variables
(`PGHOST`, `PGPORT`, `PGUSER`, `PGPASSWORD`, and `PGDATABASE`) for a dedicated
development or test database, then apply the migrations in order from the
repository root:

```powershell
psql -X -v ON_ERROR_STOP=1 -d $env:PGDATABASE -f db\001_create_core_tables.up.sql
psql -X -v ON_ERROR_STOP=1 -d $env:PGDATABASE -f db\002_create_data_tables.up.sql
psql -X -v ON_ERROR_STOP=1 -d $env:PGDATABASE -f db\003_create_indexes.up.sql
psql -X -v ON_ERROR_STOP=1 -d $env:PGDATABASE -f db\004_constraints.up.sql
psql -X -v ON_ERROR_STOP=1 -d $env:PGDATABASE -f db\seed.sql
```

`db\002_create_data_tables.up.sql` is the authoritative P2-07 schema for the
current application. Apply each migration once, in order, to an empty schema;
the migrations are not idempotent.

The seed script is safe to rerun for its sample businesses and uploaded data.
It creates two development-only users, both with password `DemoOnly!2026`:
`demo.cedar@scaleup.local` and `demo.coffee@scaleup.local`. Do not use these
credentials outside local testing.

`db\000_drop_all.down.sql` drops all schema tables; only run it against a
disposable database. The P2-07 database contract is documented in
[docs/CONTRACT.md](docs/CONTRACT.md).
