# Water Drinking Appliance

## Entities

### Default entity

The following entities are created for tea bar appliance model 63000622 subtype 395:

| EntityID                                       | Class         | Description                                                                                                                                 |
| ---------------------------------------------- | ------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| sensor.{DEVICEID}\_current_temperature         | sensor        | Current water temperature                                                                                                                   |
| sensor.{DEVICEID}\_target_temperature          | sensor        | Native target temperature                                                                                                                   |
| binary_sensor.{DEVICEID}\_heating              | binary_sensor | Water is heating                                                                                                                            |
| binary_sensor.{DEVICEID}\_dispensing           | binary_sensor | Water is being dispensed                                                                                                                    |
| switch.{DEVICEID}\_tea_bar                     | switch        | Boil Water Switch. Turning it on starts the appliance's automatic fill-and-boil cycle to 100 °C; turning it off stops boiling.              |
| climate.{DEVICEID}\_tea_bar_temperature        | climate       | Primary “Tea Bar” control. Turning it on starts the official 100 °C cycle; explicit targets use the supported 40–100 °C whole-degree range. |
| switch.{DEVICEID}\_tea_bar_child_lock          | switch        | Child lock with on/off semantics, using the official model 63000622 command.                                                                |
| switch.{DEVICEID}\_keep_warm                   | switch        | Keep-warm control using the official model 63000622 command.                                                                                |
| switch.{DEVICEID}\_cooling                     | switch        | Signal-cooling control using the official model 63000622 command.                                                                           |
| switch.{DEVICEID}\_screen_display              | switch        | Screen display; on lights the display and off sends the official sleep command.                                                             |
| number.{DEVICEID}\_keep_warm_time              | number        | Keep-warm duration from 1 to 12 hours in 0.5-hour steps.                                                                                    |
| sensor.{DEVICEID}\_keep_warm_remaining         | sensor        | Remaining keep-warm time; displayed as hours and minutes, with the exact source minutes retained as an attribute.                           |
| binary_sensor.{DEVICEID}\_lack_water           | binary_sensor | The appliance reports a lack-water condition.                                                                                               |
| binary_sensor.{DEVICEID}\_standby              | binary_sensor | The appliance reports standby state.                                                                                                        |
| binary_sensor.{DEVICEID}\_hot_water_dispensing | binary_sensor | Hot water is being dispensed.                                                                                                               |
| binary_sensor.{DEVICEID}\_fault                | binary_sensor | The appliance reports a non-zero fault code.                                                                                                |
| sensor.{DEVICEID}\_fault_code                  | sensor        | Raw model fault code reported by the appliance.                                                                                             |

### Extra entities

#### Non-soft-water sensors

| EntityID                             | Class  | Description                                     |
| ------------------------------------ | ------ | ----------------------------------------------- |
| sensor.{DEVICEID}\_water_consumption | sensor | Water Consumption (for non-soft-water subtypes) |

#### Water-softener entities

Water-softener controls and status entities listed below are exposed only for
subtype 703. They are not offered to tea bar appliance subtype 395.

#### Switches

| EntityID                                 | Class  | Description                |
| ---------------------------------------- | ------ | -------------------------- |
| switch.{DEVICEID}\_power                 | switch | Power                      |
| switch.{DEVICEID}\_soften                | switch | Softening (water softener) |
| switch.{DEVICEID}\_cl_sterilization      | switch | CL Sterilization           |
| switch.{DEVICEID}\_leak_water_protection | switch | Leak Water Protection      |
| switch.{DEVICEID}\_water_way             | switch | Water Way                  |
| switch.{DEVICEID}\_regeneration          | switch | Regeneration               |

#### Binary sensors

| EntityID                               | Class         | Description        |
| -------------------------------------- | ------------- | ------------------ |
| binary_sensor.{DEVICEID}\_leak_water   | binary_sensor | Leak Water (alarm) |
| binary_sensor.{DEVICEID}\_rsj_stand_by | binary_sensor | Stand By           |

#### Number

| EntityID                                       | Class  | Description                              |
| ---------------------------------------------- | ------ | ---------------------------------------- |
| number.{DEVICEID}\_water_hardness              | number | Water Hardness (raw value)               |
| number.{DEVICEID}\_flushing_days               | number | Flushing Days (regeneration cycle, days) |
| number.{DEVICEID}\_leak_water_protection_value | number | Leak Water Protection Value (L, step 50) |

#### Time

| EntityID                                  | Class | Description                                            |
| ----------------------------------------- | ----- | ------------------------------------------------------ |
| time.{DEVICEID}\_timing_regeneration_hour | time  | Timing Regeneration (scheduled regen time, e.g. 02:30) |

#### Sensors

| EntityID                                     | Class  | Description                                                |
| -------------------------------------------- | ------ | ---------------------------------------------------------- |
| sensor.{DEVICEID}\_filter1                   | sensor | Filter1 Available Days                                     |
| sensor.{DEVICEID}\_filter2                   | sensor | Filter2 Available Days                                     |
| sensor.{DEVICEID}\_filter3                   | sensor | Filter3 Available Days                                     |
| sensor.{DEVICEID}\_life1                     | sensor | Filter1 Life Level                                         |
| sensor.{DEVICEID}\_life2                     | sensor | Filter2 Life Level                                         |
| sensor.{DEVICEID}\_life3                     | sensor | Filter3 Life Level                                         |
| sensor.{DEVICEID}\_in_tds                    | sensor | In TDS                                                     |
| sensor.{DEVICEID}\_out_tds                   | sensor | Out TDS                                                    |
| sensor.{DEVICEID}\_velocity                  | sensor | Velocity (current flow rate)                               |
| sensor.{DEVICEID}\_soft_available            | sensor | Soft Water Available (L)                                   |
| sensor.{DEVICEID}\_left_salt                 | sensor | Left Salt (%)                                              |
| sensor.{DEVICEID}\_remaining_days            | sensor | Remaining Days (until regeneration)                        |
| sensor.{DEVICEID}\_regeneration_left_seconds | sensor | Regeneration Left Seconds (0 = no active regeneration)     |
| sensor.{DEVICEID}\_use_days                  | sensor | Use Days                                                   |
| sensor.{DEVICEID}\_salt_setting              | sensor | Salt Setting (total salt capacity in KG; 0 = fixed)        |
| sensor.{DEVICEID}\_water_consumption_big     | sensor | Water Consumption (L, 2-decimal precision, soft water)     |
| sensor.{DEVICEID}\_water_consumption_average | sensor | Water Consumption Average (L)                              |
| sensor.{DEVICEID}\_error                     | sensor | Error (enum: 0=none, 1=E1 position, 230=E6 salt sensor...) |

#### Water-purifier entities (FF body)

The entities below are reported by water purifiers that answer with the FF
status body. They are extra (opt-in) entities and are only populated on models
that report the matching records.

##### Sensors

| EntityID                                     | Class  | Description                                                                                                                        |
| -------------------------------------------- | ------ | ---------------------------------------------------------------------------------------------------------------------------------- |
| sensor.{DEVICEID}\_filter4_life              | sensor | Filter4 Life Level (%)                                                                                                             |
| sensor.{DEVICEID}\_filter5_life              | sensor | Filter5 Life Level (%)                                                                                                             |
| sensor.{DEVICEID}\_filter1_maxlife           | sensor | Filter1 lifetime limit (months)                                                                                                    |
| sensor.{DEVICEID}\_filter2_maxlife           | sensor | Filter2 lifetime limit (months)                                                                                                    |
| sensor.{DEVICEID}\_filter3_maxlife           | sensor | Filter3 lifetime limit (months)                                                                                                    |
| sensor.{DEVICEID}\_filter4_maxlife           | sensor | Filter4 lifetime limit (months)                                                                                                    |
| sensor.{DEVICEID}\_filter5_maxlife           | sensor | Filter5 lifetime limit (months)                                                                                                    |
| sensor.{DEVICEID}\_hot_pot_temperature       | sensor | Hot pot / hot water temperature (°C)                                                                                               |
| sensor.{DEVICEID}\_ice_gall_status           | sensor | Ice gall status byte (vendor-defined)                                                                                              |
| sensor.{DEVICEID}\_water_kind                | sensor | Water kind (enum: idle, warm, cold); `idle` (value 0) may also indicate boiling, so do not treat it as proof the appliance is idle |
| sensor.{DEVICEID}\_heat_start                | sensor | Heat start (enum: heating, keep_warm)                                                                                              |
| sensor.{DEVICEID}\_input_temperature_sensing | sensor | Input Temperature (°C)                                                                                                             |
| sensor.{DEVICEID}\_no_obsolete_water_mode    | sensor | No Obsolete Water Mode (enum: water_quality_priority, water_saving_priority, custom)                                               |

The No Obsolete Water Mode sensor is read-only. Flags are evaluated in
configuration order: water_quality_priority, water_saving_priority, custom.
If several flags are set, the first wins; if none is set, the state is unknown.
This is a display priority, not a guarantee that device flags are exclusive.

##### Binary sensors

| EntityID                                 | Class         | Description                          |
| ---------------------------------------- | ------------- | ------------------------------------ |
| binary_sensor.{DEVICEID}\_filter_status  | binary_sensor | Filter alarm (a filter needs action) |
| binary_sensor.{DEVICEID}\_standby_status | binary_sensor | Appliance is in standby              |
| binary_sensor.{DEVICEID}\_out_water      | binary_sensor | Water is being dispensed             |
| binary_sensor.{DEVICEID}\_out_hot_water  | binary_sensor | Hot water is being dispensed         |
| binary_sensor.{DEVICEID}\_backflow       | binary_sensor | Backflow is active                   |
| binary_sensor.{DEVICEID}\_sleep_status   | binary_sensor | Appliance is in sleep mode           |

##### Switches

| EntityID                        | Class  | Description                                      |
| ------------------------------- | ------ | ------------------------------------------------ |
| switch.{DEVICEID}\_wash         | switch | Start a filter wash cycle (fixed 60 s duration). |
| switch.{DEVICEID}\_antifreeze   | switch | Toggle antifreeze protection.                    |
| switch.{DEVICEID}\_heat         | switch | Turn the heating on or off.                      |
| switch.{DEVICEID}\_water_output | switch | Start or stop water output.                      |

The current library supports water output control only on
[model 632009GC, subtype 0](https://github.com/wuwentao/midea-lua/blob/main/lua/0xED/T_0000_ED_632009GC_2025090401.lua).
The entity is disabled by default. Select **Water Output** under **Extra controls**
in the integration options to enable it. Clear the selection to disable it.
The option is hidden when the library does not expose `water_output`.
Test with a container under the outlet and stay nearby to stop dispensing
manually if needed. The `out_water` binary sensor remains read-only.

##### Select

| EntityID                        | Class  | Description                                  |
| ------------------------------- | ------ | -------------------------------------------- |
| select.{DEVICEID}\_cur_quantify | select | Current Quantity Preset: None or Preset 1–5. |

The raw values are 0 (None) and 21–25 (Preset 1–5). They select the
`quantify_21`–`quantify_25` presets, not their volumes. Writes are ignored until
the device reports `cur_quantify`; the state follows reports, not requests.
The verified tea bar model 63000622/subtype 395 and water-softener subtype 703
are excluded.

## Service

### midea_ac_lan.set_attribute

[![Service](https://my.home-assistant.io/badges/developer_call_service.svg)](https://my.home-assistant.io/redirect/developer_call_service/?service=midea_ac_lan.set_attribute)

Set a writable appliance attribute. The following values document the two new
purifier controls above; other writable ED control entities can also be set by
their attribute name and native value.

| Name      | Description                                              |
| --------- | -------------------------------------------------------- |
| device_id | The appliance code (Device ID)                           |
| attribute | New purifier example: `heat` or `cur_quantify`           |
| value     | `true`/`false` for heat; `0` or `21`–`25` for the preset |

Examples:

```yaml
service: midea_ac_lan.set_attribute
data:
  device_id: XXXXXXXXXXXX
  attribute: heat
  value: true
```

```yaml
service: midea_ac_lan.set_attribute
data:
  device_id: XXXXXXXXXXXX
  attribute: cur_quantify
  value: 21
```
