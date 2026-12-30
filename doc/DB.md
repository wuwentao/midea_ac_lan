# Front Load Washer

## Entities

### Default entity

No default entity

### Extra entities

| EntityID                                      | Class         | Description                    |
| --------------------------------------------- | ------------- | ------------------------------ |
| sensor.{DEVICEID}\_status                     | sensor        | Status                         |
| sensor.{DEVICEID}\_mode                       | sensor        | Mode                           |
| sensor.{DEVICEID}\_progress                   | sensor        | Progress                       |
| sensor.{DEVICEID}\_program                    | sensor        | Program                        |
| sensor.{DEVICEID}\_water_level                | sensor        | Water Level                    |
| sensor.{DEVICEID}\_temperature                | sensor        | Temperature                    |
| sensor.{DEVICEID}\_dehydration_speed          | sensor        | Dehydration Speed              |
| sensor.{DEVICEID}\_dehydration_time           | sensor        | dehydration Time Level         |
| sensor.{DEVICEID}\_dehydration_time_value     | sensor        | Dehydration Time Value         |
| sensor.{DEVICEID}\_wash_time                  | sensor        | Wash Time Level                |
| sensor.{DEVICEID}\_wash_time_value            | sensor        | Wash Time Value                |
| sensor.{DEVICEID}\_time_remaining             | sensor        | Time Remaining                 |
| sensor.{DEVICEID}\_detergent                  | sensor        | Detergent                      |
| sensor.{DEVICEID}\_softener                   | sensor        | Softener                       |
| sensor.{DEVICEID}\_stains                     | sensor        | Stains                         |
| sensor.{DEVICEID}\_dirty_degree               | sensor        | Dirty Degree                   |
| switch.{DEVICEID}\_power                      | switch        | Power                          |
| switch.{DEVICEID}\_start                      | switch        | Start                          |
| select.{DEVICEID}\_program_control            | select        | Washer program                 |
| select.{DEVICEID}\_temperature_control        | select        | Water temperature              |
| select.{DEVICEID}\_spin_speed_control         | select        | Spin speed                     |
| select.{DEVICEID}\_rinse_count                | select        | Rinse count                    |
| select.{DEVICEID}\_water_level_control        | select        | Water level                    |
| select.{DEVICEID}\_detergent_control          | select        | Detergent dosing               |
| select.{DEVICEID}\_fresh_air_time             | select        | Forget-free duration (h)       |
| select.{DEVICEID}\_softener_control           | select        | Fabric softener                |
| select.{DEVICEID}\_drying_control             | select        | Drying setting                 |
| select.{DEVICEID}\_stain_control              | select        | Stain type                     |
| select.{DEVICEID}\_wash_time_control          | select        | Wash time (min)                |
| select.{DEVICEID}\_spin_time_control          | select        | Spin time (min)                |
| switch.{DEVICEID}\_forget_free                | switch        | Forget-free care               |
| time.{DEVICEID}\_appointment_finish           | time          | Finish time (sets reservation) |
| button.{DEVICEID}\_cancel_appointment         | button        | Cancel reservation             |
| binary_sensor.{DEVICEID}\_appointment         | binary_sensor | Reservation                    |
| sensor.{DEVICEID}\_dryer                      | sensor        | Drying level (v41/v66)         |
| sensor.{DEVICEID}\_soak_count                 | sensor        | Soak count (v41/v66)           |
| sensor.{DEVICEID}\_appointment_time           | sensor        | Delay start time (v41/v66)     |
| sensor.{DEVICEID}\_error_code                 | sensor        | Error code (v41/v66)           |
| sensor.{DEVICEID}\_water_consumption          | sensor        | Last cycle water (v41, raw)    |
| sensor.{DEVICEID}\_power_consumption          | sensor        | Last cycle power (v41, raw)    |
| sensor.{DEVICEID}\_wash_count                 | sensor        | Wash count (v41)               |
| binary_sensor.{DEVICEID}\_speedy              | binary_sensor | Speedy (v41)                   |
| binary_sensor.{DEVICEID}\_lock                | binary_sensor | Child lock (v41/v66)           |
| binary_sensor.{DEVICEID}\_beforehand_wash     | binary_sensor | Pre-wash (v41)                 |
| binary_sensor.{DEVICEID}\_steam_wash          | binary_sensor | Steam wash (v41)               |
| binary_sensor.{DEVICEID}\_add_rinse           | binary_sensor | Extra rinse (v41)              |
| binary_sensor.{DEVICEID}\_wind_dispel         | binary_sensor | Fresh air (v41)                |
| binary_sensor.{DEVICEID}\_remote_control_flag | binary_sensor | Remote control (v41)           |

Parameter entities require the verified model/subtype and a supporting SDK.
Availability also depends on the current program and appliance state; see the
verified parameter controls section below.

## Service

### midea_ac_lan.set_attribute

[![Service](https://my.home-assistant.io/badges/developer_call_service.svg)](https://my.home-assistant.io/redirect/developer_call_service/?service=midea_ac_lan.set_attribute)

Set the attribute of appliance. Service data:

| Name      | Description                                 |
| --------- | ------------------------------------------- |
| device_id | The Appliance code (Device ID) of appliance |
| attribute | A writable attribute listed below           |
| value     | The value for that attribute, listed below  |

| Writable attribute    | Accepted value                                                                                                     |
| --------------------- | ------------------------------------------------------------------------------------------------------------------ |
| `power`, `start`      | `true` or `false`                                                                                                  |
| `appointment_finish`  | Timezone-bearing ISO completion datetime, whole minutes, within the next 24 hours; saving registers a future cycle |
| `program_control`     | Program option key from the program select entity's current `options`                                              |
| `temperature_control` | `"cold"`, `"20"`, `"30"`, `"40"`, `"60"`, `"95"`                                                                   |
| `spin_speed_control`  | `"0"`, `"400"`, `"600"`, `"800"`, `"1000"`, `"1200"`, `"1400"`                                                     |
| `rinse_count`         | `"1"`, `"2"`, `"3"`, `"4"`                                                                                         |
| `water_level_control` | `"auto"`, `"l1"`, `"l2"`, `"l3"`, `"l4"`                                                                           |
| `detergent_control`   | `"smart"`, `"off"`, `"l1"`, `"l2"`, `"l3"`, `"l4"`                                                                 |
| `fresh_air_time`      | `"2"`, `"4"`, `"6"`, `"8"`                                                                                         |
| `softener_control`    | `"smart"`, `"off"`, `"l1"`, `"l2"`, `"l3"`, `"l4"`                                                                 |
| `drying_control`      | `"off"`, `"auto_low"`, `"auto_high"`, `"30"`, `"60"`, `"90"`, `"120"`, `"180"`                                     |
| `stain_control`       | Current stain option key from the TD100MS93ILZ list below                                                          |
| `wash_time_control`   | Actual minutes as a string from the select entity's current `options`                                              |
| `spin_time_control`   | Actual minutes as a string from the select entity's current `options`                                              |
| `forget_free`         | `true` or `false`                                                                                                  |

Select values use option keys, not translated UI labels. Use an option currently
offered by the corresponding entity. For example, `wash_time_control: "45"`
selects 45 actual minutes; it does not write request code 45. Parameter writes
have the same model, SDK, program and state restrictions as the entities.

Example

```yaml
service: midea_ac_lan.set_attribute
data:
  device_id: XXXXXXXXXXXX
  attribute: power
  value: true
```

## Verified parameter controls: 38131140 / subtype 13145

In **CONFIGURE**, enable the additional select entities for program, water
temperature, spin speed, rinse count, water level, detergent dosing, wash time
and spin time, plus the **Forget-free care** switch. These entities are exposed
only when the protocol library identifies this verified model/subtype pair.
Existing sensor, power and start entity identifiers are unchanged.

The program selector contains 30 confirmed cycles, including deep tub clean,
yoga clothes and quick-drying clothes. Keep the washer powered on and in standby
before adjusting parameters; running, delayed, fault and service-mode states are
not editable. Parameter changes never start the washer.

Wash/spin selections display actual minutes, with the unit in the entity name.
Options derive from the current effective time and request level. For example,
mixed wash with cold water offers 42/45/50/55/60 minutes; at 30°C it offers
11/14/19/24/29. Spin 8/9/10/11/12 minutes has request codes 3/4/0/1/2, rather than
being a linear 8–12 write. Smart detergent and L4 use distinct codes 4 and 5.
Unavailable fields remain unavailable; the integration does not invent defaults.

Forget-free care uses the model's V2 fresh-air switch and preserves the full
current program settings, including custom wash/spin time selections. Displayed
state always follows the appliance's real reply. No cloud connection is needed
for these parameter writes.

Older protocol-library versions skip these controls safely.

## Completion-time reservations

Enable the `appointment_finish` time entity, `cancel_appointment` button and `appointment` binary sensor in the integration options. These require the verified model/subtype above and the companion SDK. In powered-on standby, use `time.set_value` to choose the completion clock time in one-minute steps. A past clock time means tomorrow; the window is the next 24 hours. One atomic command sets the reservation rather than separate hour/minute writes.

**Setting the completion time registers a future automatic cycle.** The protocol wait is the target deadline minus the current time minus the device-reported program duration. Targets that leave no positive wait, missing durations and running appliances are rejected. Completion remains an estimate that the appliance can adjust.

Use `button.press` on the cancel button to pause and clear both the reservation flag and wait while retaining other program parameters. State changes require real device replies. Ordinary parameters remain unavailable while queued, but reservation editing and cancellation remain available. The binary sensor independently reports the actual reservation flag.

When daylight saving time ends, repeated local times select the earliest valid future occurrence within 24 hours, including the second occurrence in the current repeated hour. Nonexistent times during a spring-forward gap and next occurrences beyond 24 hours are rejected.

## TD100MS93ILZ (38130798 / subtype 12376)

The Meiju protocol `T_0000_DB_12376_2023092001.lua` identifies this model
as v66. Standby controls require a matching model or SN8 and subtype.
The three read-only v41 models below retain their restrictions.

You can enable the four additional selects in **CONFIGURE** before the first
report. Each becomes usable in editable standby when the current program
reports a value and offers choices. The TD100 reports drying level, soak
count, delay start time, error code and child lock. It does not expose
last-cycle water or power consumption or the wash count.

The program selector offers
32 cycles and 18 air-wash variants. Each variant uses the washer's local
two-part program selector. A program change can reset the other settings.
Wait for the washer to report the new program before setting parameters.

This model supports water temperature, spin speed, rinse count, water level,
detergent, wash and spin minutes and forget-free care. Four additional
selects are available on compatible cycles.

| Entity suffix      | Options                                                                 |
| ------------------ | ----------------------------------------------------------------------- |
| `fresh_air_time`   | 2, 4, 6 or 8 hours while forget-free care is on                         |
| `softener_control` | Smart, off or L1–L4                                                     |
| `drying_control`   | Off, automatic low or high heat, or 30, 60, 90, 120 or 180 minutes      |
| `stain_control`    | 30 stain types on stain wash, or off and three types on selected cycles |

Use a `stain_control` key offered by the current program. Possible keys include `off`, `sauce`, `makeup`, `fruit`, `milk`, `tea`, `wine`, `grass`, `mud`, `blood`, `coffee`, `sweat`, `oil`, `ketchup`, `marker`, `dragon_fruit`, `bean_paste`, `pastel`, `egg`, `curry`, `strawberry`, `hot_pot`, `chili`, `watermelon`, `carrot`, `iodine`, `cola`, `vinegar`, `milk_tea`, `urine`, `baby_food`.

Use the options reported by each entity. A stain selection locks temperature
and wash time. Rinse count and drying share a byte and can be changed
independently. Minute settings depend on the reported program and temperature.
Only normal powered standby accepts edits. The washer confirms each change.
Reservation controls are unavailable for this model. Selecting a cycle or
a setting leaves the machine in standby.

## Other DB models

Model `38132386 / subtype 0` (MF201W110WB/GK-01) uses a separate read-only v41
status profile. The protocol library recognizes it by model or SN8 and decodes
its program names and temperature codes, but does not enable the verified v33
controls.

This profile exposes no parameter or reservation capabilities, so the new
selectors, forget-free switch and reservation entities are skipped. Power and
start writes are also rejected for it, so the existing power/start switches
cannot control it. Keep the real model/subtype; impersonating the verified model
can send incorrect commands.

Model `38123703 / subtype 16695` (MF200D80WB/T-A1 washer-dryer) uses the same
read-only v41 profile.

Model `38131780 / subtype 13914` (MD10L7PRO washer-dryer) is the third device
using this profile, as added by
[`midea-lan` PR #274](https://github.com/wuwentao/midea-lan/pull/274).

Model `38124206 / subtype 0` (MF200DWB) also uses v41 status decoding and
retains power and start/pause controls through
[`midea-lan` PR #404](https://github.com/wuwentao/midea-lan/pull/404).

All four v41 models expose the read-only status fields of
`T_0000_DB_41.lua`, marked "(v41)" in the table above: drying level, soak
count, delay start minutes, error code, and the speedy, child lock, pre-wash,
steam wash, extra rinse, fresh air (`wind_dispel`) and remote control flags.
These fields are decoded by
[`midea-lan` PR #273](https://github.com/wuwentao/midea-lan/pull/273).
The end-of-cycle report adds the water and power consumption of the last
cycle as raw counters; the Lua file defines no unit for them. It also carries
the appliance wash count (read by the official app plugin, not the Lua file).
You can enable these three counters in **CONFIGURE** before the first cycle
ends. Without a saved value to restore, each remains unknown until its first
cycle-end report. The `midea-lan` version pinned by this
integration is required; older releases do not define these attributes and are
not supported for these entities.
