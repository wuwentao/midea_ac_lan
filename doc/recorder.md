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

- **Control entities** (climate, water heater, fan, light, humidifier) no longer
  copy the appliance's full telemetry block (outdoor temperature, compressor,
  power, energy, ...) into their attributes, so most background refreshes no
  longer write a row. They still expose a few live readings as state attributes —
  for example climate `current_temperature` and humidifier `current_humidity` and
  `tank` — so a change in one of those still writes a row for that entity, though
  far less often and with much smaller rows than before.
- **Sensor entities** are the main driver now. Frequently changing numeric
  sensors — power (W/kW), current, voltage, temperature, and energy counters —
  legitimately change often, and every change is one row. The more such sensors
  you enable, the faster the database grows.

Extra sensors and switches are opt-in (see README section
[8.3 Extra sensor and switch entities](../README.md#83-extra-sensor-and-switch-entities)).
Enabling only the ones you actually use is the simplest way to limit growth.

## Restore legacy climate attributes (opt-in)

Starting with midea_ac_lan v2026.12.0, climate entities backed by the shared
`MideaClimate` base (including AC, CC, CF, C3, C1, and FB) no longer expose the
complete Midea telemetry dictionary by default. Before v2026.12.0, these climate
entities returned the full `device.attributes` dictionary as
`extra_state_attributes`. PR [#1298](https://github.com/wuwentao/midea_ac_lan/pull/1298)
changed that getter to return `{}` to stop changing telemetry (such as fan RPM,
compressor frequency, power, and outdoor temperature) from creating a new
Recorder row on every refresh. Control attributes such as current/target
temperature, HVAC mode, fan mode, swing, and preset remain available through
Home Assistant's native climate state. Other readings can be exposed through
the corresponding optional sensor entities when the device supports them.
The ED tea-bar climate entity is separate and retains its own protocol-backed
extra attributes; this compatibility option does not change that entity.

This is a **BREAKING CHANGE** for dashboards, templates, and automations that
read those values directly from a climate entity with `state_attr()`. Migrate
those references to the dedicated sensor entity where possible. Enable the
sensor under the integration's extra sensor options before changing the
reference. For example, replace a template that reads a climate attribute:

```jinja
{{ state_attr('climate.living_room_ac', 'outdoor_temperature') }}
```

with the corresponding sensor state (replace the example entity ID with the
sensor created for your device). `states()` returns text, so convert it before
using it as a number and handle an unavailable sensor explicitly:

```jinja
{% set outdoor_temperature = states('sensor.living_room_ac_outdoor_temperature') | float(default=none) %}
{{ outdoor_temperature if outdoor_temperature is not none else 'unknown' }}
```

For an automation threshold, compare the converted value separately and choose
the fallback behavior that fits the automation:

```jinja
{% set outdoor_temperature = states('sensor.living_room_ac_outdoor_temperature') | float(default=none) %}
{{ outdoor_temperature > 30 if outdoor_temperature is not none else false }}
```

Sensor states use Home Assistant's configured temperature unit. If it is set to
°F, convert any thresholds before comparing; the legacy climate attribute may
have been a raw °C value.

Likewise, change a dashboard card's entity from the climate entity to that
sensor entity for telemetry-based values or coloring. Keep the climate entity
for native climate controls and readings. Sensor entity IDs depend on the
device and selected entities; find the actual IDs under **Settings → Devices &
services → Entities** or **Developer Tools → States**. Update and test each
template, automation, and dashboard card against those entities after upgrading.

If a legacy card or automation cannot be migrated, the previous behavior can be
restored for one device with the integration's **Customize** JSON option:

```json
{ "extra_climate_attributes": true }
```

The option is disabled by default. It restores the full attribute dictionary
exactly as it was exposed before v2026.12.0 and therefore also restores the
additional Recorder writes and database growth. We recommend migrating
templates, automations, and dashboards to the latest integration's dedicated
sensor entities instead of enabling this compatibility option. Use it only as
a temporary or device-specific fallback when a consumer cannot yet be migrated.
After changing the device's Customize value, reload the integration entry or
restart Home Assistant so the climate entity is set up with the new option.

## Reduce what gets recorded

Configure the `recorder` integration in `configuration.yaml`. The example below
keeps 10 days of history, batches writes every 30 seconds, and stops recording
the noisiest Midea sensors:

```yaml
recorder:
  purge_keep_days: 10
  commit_interval: 30
  exclude:
    # Replace these with your own Midea sensor entity IDs (Developer Tools →
    # States). List only the entities you want to stop recording.
    entities:
      - sensor.living_room_ac_power
      - sensor.living_room_ac_current
      - sensor.living_room_ac_voltage
      - sensor.living_room_ac_outdoor_temperature
```

Notes:

- `purge_keep_days` is how long history is kept (default `10`). A smaller value
  means a smaller database.
- `commit_interval` batches writes (default `5` seconds). A larger value reduces
  write frequency and disk wear at the cost of slightly older history on disk.
- `exclude` with `entities` lists exact entity IDs (safest). `entity_globs`
  matches by pattern across **every** integration, so a broad pattern such as
  `sensor.*_power` also drops unrelated entities — scope any glob narrowly. Use
  `include` instead of `exclude` only if you want an allow-list where
  **everything else** is dropped — that is much stricter and easy to get wrong.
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

> **Back up first.** Purging permanently deletes history. Take a full Home
> Assistant backup before running these actions. Do not rely on copying only
> `home-assistant_v2.db` while Home Assistant is running, because committed
> changes can still be held in its `-wal` file.

If you changed the `recorder` filters in `configuration.yaml`, **restart Home
Assistant first** so the new filter is loaded. `apply_filter: true` applies the
filter that is currently active, so running it before the restart would purge
against the old filter.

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

Drop the history of specific noisy entities immediately. List the exact entities
you want to clear — avoid broad `entity_globs` patterns here, because
`keep_days: 0` permanently deletes **all** matching history, including unrelated
entities that happen to match the pattern:

```yaml
action: recorder.purge_entities
target:
  entity_id:
    - sensor.living_room_ac_power
data:
  keep_days: 0
```

## Measure the impact

Check the current database size in **Settings → System → Storage**, or inspect
`/config/home-assistant_v2.db` (plus the `-wal` and `-shm` side files) on disk.

To see which entities write the most rows, run a read-only query with `sqlite3`.
Stop Home Assistant first, or query a full backup, rather than copying only the
running `home-assistant_v2.db` — a copy taken while Home Assistant is running can
lock the live database or miss committed changes still held in its `-wal` file:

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
