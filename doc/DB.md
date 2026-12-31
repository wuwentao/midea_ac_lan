# Front Load Washer

## Toshiba DB24

Manufacturer `0008`, model `0000000C` or subtype `9216`. Status is read-only. Progress distinguishes washing, rinsing, spinning, drying and soft keep. Remaining time is in seconds. Optional binary sensors show door open, remaining time recalculation, drain filter cleaning, water in the drum and overload. If LAN authentication fails, select cloud control during discovery with the appliance powered on.

[T_0008_DB_24.lua](https://github.com/wuwentao/midea-lua/blob/main/lua/0xDB/T_0008_DB_24.lua)

## Find your washer

For DB24 with manufacturer `0008`, either identifier above is sufficient. For other washers, match **both** the model code (or SN8) and subtype reported by your device. The integration requires the version of `midea-lan` specified in its manifest. The library selects the profile automatically. Keep the reported identifiers. Using another model's settings can send incorrect commands.

| Profile     | Model / SN8 | Subtype | Product           | Supported controls                                                                  |
| ----------- | ----------- | ------- | ----------------- | ----------------------------------------------------------------------------------- |
| DB24        | `0000000C`  | `9216`  | Toshiba           | Read-only                                                                           |
| [v33](#v33) | `38131140`  | `13145` | —                 | Power, start/pause, 30 programs, parameter settings and finish-time reservations    |
| [v41](#v41) | `38132386`  | `0`     | MF201W110WB/GK-01 | Read-only                                                                           |
| [v41](#v41) | `38123703`  | `16695` | MF200D80WB/T-A1   | Read-only                                                                           |
| [v41](#v41) | `38131780`  | `13914` | MD10L7PRO         | Read-only                                                                           |
| [v41](#v41) | `38124206`  | `0`     | MF200DWB          | Power and start/pause only                                                          |
| [v66](#v66) | `38130798`  | `12376` | TD100MS93ILZ      | Power, start/pause, 32 programs, 18 air-wash variants and program-specific settings |
| Basic       | `38124205`  | `298`   | —                 | Power and start/pause only, without the extended v41 status fields                  |

**Other models (legacy).** Use the common entities and service below. Available readings and basic controls depend on the appliance. An unlisted model does not automatically gain parameter controls, reservations or cycle counters.

## Entities

### Default entity

No default entity

### Extra entities

Enable the entities you need in **CONFIGURE**. Common entities keep their existing IDs. Check the table above before using the power and start switches, which can still appear on read-only washers. Washers with manufacturer `0008` omit both switches.

| EntityID                                      | Class         | Description                    | Applies to      |
| --------------------------------------------- | ------------- | ------------------------------ | --------------- |
| sensor.{DEVICEID}\_status                     | sensor        | Status                         | Common          |
| sensor.{DEVICEID}\_mode                       | sensor        | Mode                           | Common          |
| sensor.{DEVICEID}\_progress                   | sensor        | Progress                       | Common          |
| sensor.{DEVICEID}\_program                    | sensor        | Program                        | Common          |
| sensor.{DEVICEID}\_water_level                | sensor        | Water Level                    | Common          |
| sensor.{DEVICEID}\_temperature                | sensor        | Temperature                    | Common          |
| sensor.{DEVICEID}\_dehydration_speed          | sensor        | Dehydration Speed              | Common          |
| sensor.{DEVICEID}\_dehydration_time           | sensor        | dehydration Time Level         | Common          |
| sensor.{DEVICEID}\_dehydration_time_value     | sensor        | Dehydration Time Value         | Common          |
| sensor.{DEVICEID}\_wash_time                  | sensor        | Wash Time Level                | Common          |
| sensor.{DEVICEID}\_wash_time_value            | sensor        | Wash Time Value                | Common          |
| sensor.{DEVICEID}\_time_remaining             | sensor        | Time remaining (Toshiba in s)  | Common          |
| binary_sensor.{DEVICEID}\_door_open           | binary_sensor | Door open                      | DB24            |
| binary_sensor.{DEVICEID}\_remain_time_adjust  | binary_sensor | Recalculating remaining time   | DB24            |
| binary_sensor.{DEVICEID}\_drain_filter_clean  | binary_sensor | Clean drain filter             | DB24            |
| binary_sensor.{DEVICEID}\_tub_water_exist     | binary_sensor | Water in drum                  | DB24            |
| binary_sensor.{DEVICEID}\_over_capacity       | binary_sensor | Overloaded                     | DB24            |
| sensor.{DEVICEID}\_detergent                  | sensor        | Detergent                      | Common          |
| sensor.{DEVICEID}\_softener                   | sensor        | Softener                       | Common          |
| sensor.{DEVICEID}\_stains                     | sensor        | Stains                         | Common          |
| sensor.{DEVICEID}\_dirty_degree               | sensor        | Dirty Degree                   | Common          |
| switch.{DEVICEID}\_power                      | switch        | Power                          | See model table |
| switch.{DEVICEID}\_start                      | switch        | Start                          | See model table |
| select.{DEVICEID}\_program_control            | select        | Washer program                 | v33 / v66       |
| select.{DEVICEID}\_temperature_control        | select        | Water temperature              | v33 / v66       |
| select.{DEVICEID}\_spin_speed_control         | select        | Spin speed                     | v33 / v66       |
| select.{DEVICEID}\_rinse_count                | select        | Rinse count                    | v33 / v66       |
| select.{DEVICEID}\_water_level_control        | select        | Water level                    | v33 / v66       |
| select.{DEVICEID}\_detergent_control          | select        | Detergent dosing               | v33 / v66       |
| select.{DEVICEID}\_fresh_air_time             | select        | Forget-free duration (h)       | v66             |
| select.{DEVICEID}\_softener_control           | select        | Fabric softener                | v66             |
| select.{DEVICEID}\_drying_control             | select        | Drying setting                 | v66             |
| select.{DEVICEID}\_stain_control              | select        | Stain type                     | v66             |
| select.{DEVICEID}\_wash_time_control          | select        | Wash time (min)                | v33 / v66       |
| select.{DEVICEID}\_spin_time_control          | select        | Spin time (min)                | v33 / v66       |
| switch.{DEVICEID}\_forget_free                | switch        | Forget-free care               | v33 / v66       |
| time.{DEVICEID}\_appointment_finish           | time          | Finish time (sets reservation) | v33             |
| button.{DEVICEID}\_cancel_appointment         | button        | Cancel reservation             | v33             |
| binary_sensor.{DEVICEID}\_appointment         | binary_sensor | Reservation                    | v33             |
| sensor.{DEVICEID}\_dryer                      | sensor        | Drying level                   | v41 / v66       |
| sensor.{DEVICEID}\_soak_count                 | sensor        | Soak count                     | v41 / v66       |
| sensor.{DEVICEID}\_appointment_time           | sensor        | Delay start time               | v41 / v66       |
| sensor.{DEVICEID}\_error_code                 | sensor        | Error code                     | v41, v66, DB24  |
| sensor.{DEVICEID}\_water_consumption          | sensor        | Last cycle water (raw)         | v41             |
| sensor.{DEVICEID}\_power_consumption          | sensor        | Last cycle power (raw)         | v41             |
| sensor.{DEVICEID}\_wash_count                 | sensor        | Wash count                     | v41             |
| binary_sensor.{DEVICEID}\_speedy              | binary_sensor | Speedy                         | v41             |
| binary_sensor.{DEVICEID}\_lock                | binary_sensor | Child lock                     | v41 / v66       |
| binary_sensor.{DEVICEID}\_beforehand_wash     | binary_sensor | Pre-wash                       | v41             |
| binary_sensor.{DEVICEID}\_steam_wash          | binary_sensor | Steam wash                     | v41             |
| binary_sensor.{DEVICEID}\_add_rinse           | binary_sensor | Extra rinse                    | v41             |
| binary_sensor.{DEVICEID}\_wind_dispel         | binary_sensor | Fresh air                      | v41             |
| binary_sensor.{DEVICEID}\_remote_control_flag | binary_sensor | Remote control                 | v41             |

## Service

### midea_ac_lan.set_attribute

[![Service](https://my.home-assistant.io/badges/developer_call_service.svg)](https://my.home-assistant.io/redirect/developer_call_service/?service=midea_ac_lan.set_attribute)

Use these fields to set a supported appliance attribute.

| Name      | Description                                |
| --------- | ------------------------------------------ |
| device_id | Appliance ID                               |
| attribute | A writable attribute listed below          |
| value     | The value for that attribute, listed below |

| Writable attribute    | Accepted value                                                                                         | Applies to      |
| --------------------- | ------------------------------------------------------------------------------------------------------ | --------------- |
| `power`, `start`      | `true` or `false`                                                                                      | See model table |
| `appointment_finish`  | ISO completion date and time with time zone, to the minute, within 24 hours. Saving schedules a cycle. | v33             |
| `program_control`     | Program option key from the program select entity's current `options`                                  | v33 / v66       |
| `temperature_control` | `"cold"`, `"20"`, `"30"`, `"40"`, `"60"`, `"95"`                                                       | v33 / v66       |
| `spin_speed_control`  | `"0"`, `"400"`, `"600"`, `"800"`, `"1000"`, `"1200"`, `"1400"`                                         | v33 / v66       |
| `rinse_count`         | `"1"`, `"2"`, `"3"`, `"4"`                                                                             | v33 / v66       |
| `water_level_control` | `"auto"`, `"l1"`, `"l2"`, `"l3"`, `"l4"`                                                               | v33 / v66       |
| `detergent_control`   | `"smart"`, `"off"`, `"l1"`, `"l2"`, `"l3"`, `"l4"`                                                     | v33 / v66       |
| `fresh_air_time`      | `"2"`, `"4"`, `"6"`, `"8"`                                                                             | v66             |
| `softener_control`    | `"smart"`, `"off"`, `"l1"`, `"l2"`, `"l3"`, `"l4"`                                                     | v66             |
| `drying_control`      | `"off"`, `"auto_low"`, `"auto_high"`, `"30"`, `"60"`, `"90"`, `"120"`, `"180"`                         | v66             |
| `stain_control`       | Current stain option key from the v66 list below                                                       | v66             |
| `wash_time_control`   | Actual minutes as a string from the select entity's current `options`                                  | v33 / v66       |
| `spin_time_control`   | Actual minutes as a string from the select entity's current `options`                                  | v33 / v66       |
| `forget_free`         | `true` or `false`                                                                                      | v33 / v66       |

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

## Features by protocol

### v33

- **Programs and settings.** Choose from 30 programs, including deep tub clean, yoga clothes and quick-drying clothes. In powered standby, adjust temperature, spin speed, rinse count, water level, detergent dosing, wash time and spin time. Changing a parameter does not start the washer. The controls are unavailable during a cycle, a reservation, a fault or service mode.
- **Wash and spin times.** Select actual minutes. For mixed wash, cold water offers 42/45/50/55/60 minutes and 30°C offers 11/14/19/24/29. The library maps 8/9/10/11/12 spin minutes to codes 3/4/0/1/2 and distinguishes smart detergent (4) from L4 (5).
- **Forget-free care.** The V2 fresh-air switch preserves the current settings, including custom wash and spin times. These controls work over the LAN and reflect confirmed device replies.

#### Completion-time reservations

Enable the `appointment_finish` time entity, `cancel_appointment` button and `appointment` binary sensor in the integration options. In powered-on standby, use `time.set_value` to choose the completion clock time in one-minute steps. A past clock time means tomorrow; the window is the next 24 hours. One atomic command sets the reservation rather than separate hour/minute writes.

**Setting the completion time registers a future automatic cycle.** The protocol wait is the target deadline minus the current time minus the device-reported program duration. Targets that leave no positive wait, missing durations and running appliances are rejected. Completion remains an estimate that the appliance can adjust.

Use `button.press` on the cancel button to pause and clear both the reservation flag and wait while retaining other program parameters. State changes require real device replies. Ordinary parameters remain unavailable while queued, but reservation editing and cancellation remain available. The binary sensor independently reports the actual reservation flag.

When daylight saving time ends, repeated local times select the earliest valid future occurrence within 24 hours, including the second occurrence in the current repeated hour. Nonexistent times during a spring-forward gap and next occurrences beyond 24 hours are rejected.

### v41

- **Status.** All four models report drying level, soak count, delay start time, error code, speedy, child lock, pre-wash, steam wash, extra rinse, fresh air (`wind_dispel`) and remote control status. The library also decodes program names and temperatures. See [PR #273](https://github.com/wuwentao/midea-lan/pull/273) and [PR #274](https://github.com/wuwentao/midea-lan/pull/274).
- **Cycle counters.** Enable last-cycle water use, last-cycle power use and wash count before the first cycle ends. Each sensor restores its last saved value or stays unknown until the first cycle-end report. Water and power are raw counts because `T_0000_DB_41.lua` specifies no units. The official app plugin reads the wash count.
- **Controls.** Only MF200DWB supports power and start/pause ([PR #404](https://github.com/wuwentao/midea-lan/pull/404)). The other three models reject writes. None of the four supports parameter changes, forget-free care or reservations.

### v66

- **Programs.** The Meiju protocol `T_0000_DB_12376_2023092001.lua` supports 32 regular programs and 18 air-wash variants. The library sends both the program and subprogram for air wash. Changing programs can reset other settings. Wait for confirmation before editing another parameter or starting the washer.
- **Status.** Drying level, soak count, delay start time, error code and child lock are available. Reading the delay does not enable reservations. The three v41 cycle counters are unavailable.
- **Standby controls.** In normal powered standby, adjust temperature, spin speed, rinse count, water level, detergent dosing, wash and spin times, and forget-free care. Changing a setting leaves the washer in standby. You can enable the four additional selects below before the first report. Each becomes usable when the current program reports a value and offers choices.

| Entity suffix      | Options                                                                 |
| ------------------ | ----------------------------------------------------------------------- |
| `fresh_air_time`   | 2, 4, 6 or 8 hours while forget-free care is on                         |
| `softener_control` | Smart, off or L1–L4                                                     |
| `drying_control`   | Off, automatic low or high heat, or 30, 60, 90, 120 or 180 minutes      |
| `stain_control`    | 30 stain types on stain wash, or off and three types on selected cycles |

Use a `stain_control` key offered by the current program. Possible keys include `off`, `sauce`, `makeup`, `fruit`, `milk`, `tea`, `wine`, `grass`, `mud`, `blood`, `coffee`, `sweat`, `oil`, `ketchup`, `marker`, `dragon_fruit`, `bean_paste`, `pastel`, `egg`, `curry`, `strawberry`, `hot_pot`, `chili`, `watermelon`, `carrot`, `iodine`, `cola`, `vinegar`, `milk_tea`, `urine`, `baby_food`.

Selecting a stain locks temperature and wash time. Rinse count and drying share a protocol byte but can be adjusted independently. Available times depend on the program and temperature.
