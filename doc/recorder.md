# Recorder database size and performance

Home Assistant's [recorder](https://www.home-assistant.io/integrations/recorder/)
stores entity history in a database (SQLite `home-assistant_v2.db` in `/config`
by default). The database grows with the number of recorded state changes, so a
chatty integration can make it large and slow. This guide explains what
`midea_ac_lan` records, how to keep the database small, and how to reclaim space
that has already been used.

## What drives database growth

The recorder writes a new row every time an entity's state **or** its attributes
change.

- **Control entities** (climate, water heater, fan, light, humidifier) only
  record a row when their actual control state changes — target temperature,
  mode, fan speed, on/off, and so on. They do not copy the appliance's live
  telemetry (indoor/outdoor temperature, compressor, power, energy, ...) into
  their attributes, so a telemetry refresh alone no longer writes a row for the
  control entity.
- **Sensor entities** are the main driver now. Frequently changing numeric
  sensors — power (W/kW), current, voltage, temperature, and energy counters —
  legitimately change often, and every change is one row. The more such sensors
  you enable, the faster the database grows.

Extra sensors and switches are opt-in (see README section
[8.3 Extra sensor and switch entities](../README.md#83-extra-sensor-and-switch-entities)).
Enabling only the ones you actually use is the simplest way to limit growth.

## Reduce what gets recorded

Configure the `recorder` integration in `configuration.yaml`. The example below
keeps 10 days of history, batches writes every 30 seconds, and stops recording
the noisiest Midea sensors:

```yaml
recorder:
  purge_keep_days: 10
  commit_interval: 30
  exclude:
    entity_globs:
      - sensor.*_power
      - sensor.*_current
      - sensor.*_voltage
    entities:
      - sensor.living_room_ac_outdoor_temperature
```

Notes:

- `purge_keep_days` is how long history is kept (default `10`). A smaller value
  means a smaller database.
- `commit_interval` batches writes (default `1` second). A larger value reduces
  write frequency and disk wear at the cost of slightly older history on disk.
- `exclude` with `entity_globs` matches many entities with a pattern;
  `entities` lists exact entity IDs. Use `include` instead of `exclude` only if
  you want an allow-list where **everything else** is dropped — that is much
  stricter and easy to get wrong.
- Replace the example entity IDs with your own. Open **Developer Tools →
  States** to find the exact entity IDs for your appliances.

> **Energy Dashboard:** excluding an energy sensor also removes its long-term
> statistics, so it disappears from the Energy Dashboard. Keep energy sensors
> that feed that dashboard **included**; exclude only the instantaneous
> power/current/voltage sensors you do not need history for.

You can also disable an entity entirely in its entity settings, or simply not
opt into an extra sensor in the integration options — a disabled or
never-created entity records nothing.

## Reclaim space that is already used

Changing the configuration above only affects **future** rows. Existing rows
stay until they are purged, and SQLite does not shrink the database file on its
own. After installing a new version or editing the filters, reclaim space with
the built-in recorder actions.

> **Back up first.** Purging permanently deletes history. Take a Home Assistant
> backup (or copy `home-assistant_v2.db`) before running these actions.

Run these from **Developer Tools → Actions** (called **Services** on older Home
Assistant versions).

Purge old history and shrink the file on disk:

```yaml
action: recorder.purge
data:
  keep_days: 10
  repack: true
  apply_filter: true
```

- `repack: true` rewrites (VACUUMs) the database so the file actually shrinks.
  It needs temporary free disk space roughly equal to the current database size
  and briefly locks the database, so run it when the system is idle.
- `apply_filter: true` also deletes history for entities you have just added to
  the `recorder` `exclude` list.

Drop the history of specific noisy entities immediately:

```yaml
action: recorder.purge_entities
data:
  entity_globs:
    - sensor.*_power
  keep_days: 0
```

## Measure the impact

Check the current database size in **Settings → System → Storage**, or inspect
`/config/home-assistant_v2.db` (plus the `-wal` and `-shm` side files) on disk.

To see which entities write the most rows, run a read-only query with `sqlite3`.
Do this against a **copy** of the database, or with Home Assistant stopped, so
you do not lock the live database:

```sql
SELECT sm.entity_id, COUNT(*) AS rows
FROM states s
JOIN states_meta sm ON sm.metadata_id = s.metadata_id
GROUP BY sm.entity_id
ORDER BY rows DESC
LIMIT 30;
```

The entities at the top of that list are the best candidates for the `exclude`
filter and `recorder.purge_entities` above.
