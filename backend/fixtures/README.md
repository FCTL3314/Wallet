# Fixtures

Seed data, one directory per fixture set. The loader lives in
`app/infrastructure/fixtures/loader.py`.

## When it runs

`dev/` is loaded by **`docker/dev/entrypoint.sh`**, after migrations and before
the server starts. Nothing loads fixtures from inside the application.

That placement is the safety property: the production image ships
`docker/entrypoint.sh`, which has no seeding step at all. A mistyped environment
variable on the server therefore cannot write seed data into real accounts —
the command is not present to be triggered. A `DEV_MODE` check inside the app
would have guarded prod with exactly the variable that could be wrong.

To reload by hand (after wiping data, or for another set):

```bash
make seed                                              # dev container
uv run python -m app.infrastructure.fixtures dev       # from /backend
```

## File format

One model per file:

```json
{
  "model": "storage_location",
  "records": [{ "name": "Chase Bank" }]
}
```

`model` must be a key of `LOADERS` in the loader — an unknown name is an error,
not a silently skipped file. The **numeric filename prefix sets the load order**,
which is how a storage account is guaranteed to arrive after the location and
currency it points at.

## Rules

- **References use natural keys, never ids.** A storage account names its
  location and currency (`{"account": ["Chase Bank", "USD"]}`); ids are assigned
  by the database and would be wrong the second time the set loaded.
- **Money is a string** (`"4200.00"`). JSON numbers are floats, and a float is
  the wrong type for money.
- **Dates are ISO strings** (`"2026-02-28"`).
- **Loading is idempotent.** It runs on every dev startup, so a record that
  already exists is left alone. Transactions and balance snapshots are all-or-
  nothing: they have no natural key, so the loader skips the whole file once the
  user has any.
- **The whole set is one transaction.** A fixture that fails halfway rolls back
  rather than leaving a half-seeded database that the next run would consider
  complete.

Exchange rates are the one exception to "fixtures say what they mean": they are
dated *today* at load time, because they stand in for the current market and a
fixed date would make every conversion report as a stale quote.

## Adding a set

Create `fixtures/<name>/` and call `load_fixture_set(db, "<name>")`. Adding a new
model means adding a loader function and registering it in `LOADERS`.
