# Air Conditioner

## Features

- Supports target temperature
- Supports run mode
- Supports fan mode
- Supports swing mode
- Supports preset mode
- Supports built-in fresh air system

### Supported Run-Modes

- Comfort Mode
- ECO Mode
- Boost Mode

## Customize

### Temperature setting step of AC

Default step: 0.5

```json
{ "temperature_step": 1 }
```

### Temperature range of AC

The min/max target temperature shown by the climate entity. By default it is
read from the device capability (B5 message) when available, otherwise it falls
back to 16–30 °C. Set these options to override the range manually, for example
when your device reports a wrong range or does not report one at all (confirm the
expected values via the Midea app or the remote control). Each value is optional.

```json
{ "min_temperature": 16, "max_temperature": 30 }
```

### Capabilities

Capabilities are detected automatically from the device's B5 capability report
when the device provides one. Customize can override that detected result in two
ways: first by forcing a capability switch on/off, then by defining the values or
ranges that Home Assistant should expose for some capability-backed controls.

#### Capability switches

Use the `capabilities` customize key to force-enable a feature that is missing
from the B5 capability report, or to force-disable one that the device reports
incorrectly. These values are merged into the `midea-lan` capability map and
always override the device reply: priority is customize > B5 capabilities >
defaults.

```json
{ "capabilities": { "self_clean": true, "rate_select": 2 } }
```

Use `true` or `false` for normal on/off capability flags. Use an integer where
the capability carries a level/count instead of a boolean, such as
`rate_select`; use `false` or `0` to disable it.

Examples:

```json
{ "capabilities": { "self_clean": true } }
```

```json
{ "capabilities": { "self_clean": false } }
```

```json
{ "capabilities": { "rate_select": 2 } }
```

```json
{ "capabilities": { "rate_select": false } }
```

```json
{ "capabilities": { "error_code": true, "out_silent": true, "sound": true } }
```

```json
{ "capabilities": { "error_code": false, "out_silent": false, "sound": false } }
```

Only enable a capability after confirming the feature exists in the Midea app or
remote control. If the physical device does not support the feature, the related
entity may stay unavailable, unknown, or fail to update.

#### Capability values and ranges

The available run-modes, fan speeds, swing support and presets are detected
automatically from the device's B5 capability report. A cooling-only portable
AC, for example, then exposes only `cool`/`dry`/`fan_only`, the `low`/`high`/
`auto` fan speeds, no swing, and the `comfort`/`sleep` presets plus any
B5-advertised presets. If no capability map has been decoded yet, the default
behavior exposes all presets.

Some capability details cannot be derived (older library, or features the
protocol does not declare such as the `comfort` and `sleep` presets). You can
define them via customize (confirm the real values via the Midea app or remote):

```json
{
  "swing": false,
  "hvac_modes": ["off", "cool", "dry", "fan_only"],
  "preset_modes": ["none"],
  "fan_modes": ["silent", "low", "medium", "high", "auto"]
}
```

- `swing` (bool): force the swing control on/off.
- `hvac_modes` (list): restrict the modes shown. `off` is always kept. Valid
  values: `off`, `auto`, `cool`, `dry`, `heat`, `fan_only`.
- `preset_modes` (list): restrict the presets. `none` is always kept; use
  `["none"]` to remove the preset control entirely. Valid values: `none`,
  `comfort`, `eco`, `boost`, `sleep`, `away`.
- `fan_modes` (list): restrict the fan modes shown. Valid values: `silent`,
  `low`, `medium`, `high`, `full`, `auto`.

Priority is customize > B5 capabilities > defaults. All keys are optional; omit
them to use the auto-detected set.

### Power consumption analysis method

> **Hardware support required:** These power-consumption attributes depend on
> additional metering hardware in the AC. They are not software-only features
> and are not supported by every model. Confirm that your appliance and the
> Midea Cloud app report these values before enabling them. If the attributes
> always report `0`, remain unavailable, or are not available in the Midea Cloud
> app, remove or disable them in `midea_ac_lan` for that appliance.

There are 5 different methods to decode the consumption of an AC, but we don't
know which is right for your device. The method only changes how reported bytes
are decoded; it cannot add metering support that the hardware does not provide.
If the power and/or energy consumption data looks incorrect, first confirm
hardware and Midea Cloud support, then try another method.

Default mode: `1`

The methods below apply to the C1 group `0x44` energy and real-time power
fields. They do not apply to AC A5 notification frames: the library decodes an
A5 `realtime_power` value directly in watts and does not use
`power_analysis_method` for it.

| Value | Energy decoding                  | Real-time power decoding |
| ----: | -------------------------------- | ------------------------ |
|   `1` | BCD (`0.01 kWh/unit`)            | BCD                      |
|   `2` | Binary (`0.1 kWh/unit`)          | Binary                   |
|   `3` | Base/radix 100 (`0.01 kWh/unit`) | Base/radix 100           |
|  `12` | Binary (`0.01 kWh/unit`)         | Binary                   |
| `101` | BCD (`0.01 kWh/unit`)            | Binary                   |

Mode `12` uses the binary decoder like mode `2`, but its final energy scale is
`0.01 kWh` per decoded unit, one tenth of mode `2`'s `0.1 kWh` scale. Real-time
power uses `0.1 W` per decoded unit.

```json
{ "power_analysis_method": 2 }
```

Known settings:

| Device                     | Mode |
| :------------------------- | ---: |
| Midea PortaSplit           |   12 |
| Midea 00000Q1D subtype 524 |  101 |

## Entities

### Default entity

| EntityID                    | Class   | Description    |
| --------------------------- | ------- | -------------- |
| climate.{DEVICEID}\_climate | climate | Climate entity |

### Extra entities

| EntityID                                       | Class         | Description                               |
| ---------------------------------------------- | ------------- | ----------------------------------------- |
| sensor.{DEVICEID}\_full_dust                   | binary_sensor | Full of Dust                              |
| sensor.{DEVICEID}\_indoor_co2                  | sensor        | CO₂ (ppm) (BB central and split AC)       |
| sensor.{DEVICEID}\_indoor_pm25                 | sensor        | PM2.5 (µg/m³) (BB central and split AC)   |
| sensor.{DEVICEID}\_indoor_tvoc                 | sensor        | TVOC (BB central and split AC)            |
| sensor.{DEVICEID}\_indoor_humidity             | sensor        | Indoor humidity                           |
| binary_sensor.{DEVICEID}\_humidify             | binary_sensor | Humidify                                  |
| sensor.{DEVICEID}\_target_humidity             | sensor        | Target Humidity                           |
| sensor.{DEVICEID}\_indoor_temperature          | sensor        | Indoor Temperature                        |
| sensor.{DEVICEID}\_outdoor_temperature         | sensor        | Outdoor Temperature                       |
| sensor.{DEVICEID}\_total_energy_consumption    | sensor        | Total Energy Consumption                  |
| sensor.{DEVICEID}\_current_energy_consumption  | sensor        | Current Energy Consumption                |
| sensor.{DEVICEID}\_realtime_power              | sensor        | Realtime Power                            |
| sensor.{DEVICEID}\_pmv                         | sensor        | PMV (Predicted Mean Vote)                 |
| sensor.{DEVICEID}\_error_code                  | sensor        | Error Code                                |
| sensor.{DEVICEID}\_compressor_frequency        | sensor        | Compressor Frequency                      |
| sensor.{DEVICEID}\_target_compressor_frequency | sensor        | Target Compressor Frequency               |
| sensor.{DEVICEID}\_compressor_current          | sensor        | Compressor Current                        |
| sensor.{DEVICEID}\_compressor_voltage          | sensor        | Compressor Voltage                        |
| sensor.{DEVICEID}\_compressor_power            | sensor        | Compressor Power                          |
| sensor.{DEVICEID}\_indoor_ambient_temperature  | sensor        | Indoor Ambient Temperature (T1)           |
| sensor.{DEVICEID}\_indoor_coil_temperature     | sensor        | Indoor Coil Temperature (T2)              |
| sensor.{DEVICEID}\_outdoor_coil_temperature    | sensor        | Outdoor Coil Temperature (T3)             |
| sensor.{DEVICEID}\_outdoor_ambient_temperature | sensor        | Outdoor Ambient Temperature (T4)          |
| sensor.{DEVICEID}\_discharge_pipe_temperature  | sensor        | Discharge Pipe Temperature (TP)           |
| sensor.{DEVICEID}\_indoor_fan_speed            | sensor        | Indoor Fan Speed                          |
| sensor.{DEVICEID}\_target_indoor_fan_speed     | sensor        | Target Indoor Fan Speed                   |
| sensor.{DEVICEID}\_water_pump_running          | binary_sensor | Water Pump Running                        |
| binary_sensor.{DEVICEID}\_defrosting           | binary_sensor | Defrosting                                |
| sensor.{DEVICEID}\_defrost_phase               | sensor        | Defrost Phase                             |
| sensor.{DEVICEID}\_compressor_cumulative_hours | sensor        | Cumulative Compressor Runtime             |
| sensor.{DEVICEID}\_outdoor_fan_target_speed    | sensor        | Outdoor Fan Target Speed                  |
| sensor.{DEVICEID}\_outdoor_fan_actual_speed    | sensor        | Outdoor Fan Actual Speed (optional)       |
| sensor.{DEVICEID}\_compressor_current_runtime  | sensor        | Current Compressor Runtime (Device Value) |
| fan.{DEVICEID}\_fresh_air                      | fan           | Fresh Air Fan                             |
| fan.{DEVICEID}\_fresh_air_exhaust              | fan           | Fresh Air Exhaust                         |
| select.{DEVICEID}\_auxiliary_fan_mode          | select        | Auxiliary Fan Speed                       |
| switch.{DEVICEID}\_humidify                    | switch        | Humidify                                  |
| switch.{DEVICEID}\_fresh_air_link              | switch        | Fresh Air Link                            |
| switch.{DEVICEID}\_fresh_air_remove_odor       | switch        | Fresh Air Sterilization                   |
| switch.{DEVICEID}\_purify                      | switch        | Purify                                    |
| select.{DEVICEID}\_fresh_air_mode              | select        | Fresh Air Speed                           |
| select.{DEVICEID}\_fresh_air_ventilation_mode  | select        | Fresh Air Mode                            |
| select.{DEVICEID}\_fresh_air_exhaust_mode      | select        | Fresh Air Exhaust Speed                   |
| select.{DEVICEID}\_aux_heat_mode               | select        | Aux Heat Mode                             |
| switch.{DEVICEID}\_anion                       | switch        | Anion (Ionizer, Air Magic)                |
| switch.{DEVICEID}\_aux_heating                 | switch        | Aux Heating                               |
| switch.{DEVICEID}\_boost_mode                  | switch        | Boost Mode                                |
| switch.{DEVICEID}\_cool_hot_sense              | switch        | Thermal sensing (BB central AC)           |
| switch.{DEVICEID}\_nobody_energy_save          | switch        | Unoccupied energy saving (BB central AC)  |
| switch.{DEVICEID}\_wind_straight               | switch        | Follow occupant (BB central AC)           |
| switch.{DEVICEID}\_wind_avoid                  | switch        | Avoid occupant (BB central AC)            |
| select.{DEVICEID}\_dry_mode                    | select        | Dry Mode (BB central AC)                  |
| select.{DEVICEID}\_breeze_mode                 | select        | Breeze Mode                               |
| switch.{DEVICEID}\_breezeless                  | switch        | Breezeless                                |
| switch.{DEVICEID}\_comfort_mode                | switch        | Comfort Mode                              |
| switch.{DEVICEID}\_degerming                   | switch        | Degerming                                 |
| switch.{DEVICEID}\_dry                         | switch        | Dry                                       |
| switch.{DEVICEID}\_eco_mode                    | switch        | ECO Mode                                  |
| switch.{DEVICEID}\_ieco                        | switch        | iECO                                      |
| switch.{DEVICEID}\_cool_power_saving           | switch        | Cool Power Saving (supported models only) |
| switch.{DEVICEID}\_follow_me                   | switch        | Follow Me                                 |
| switch.{DEVICEID}\_indirect_wind               | switch        | Indirect Wind                             |
| switch.{DEVICEID}\_natural_wind                | switch        | Natural Wind                              |
| switch.{DEVICEID}\_prompt_tone                 | switch        | Prompt Tone                               |
| switch.{DEVICEID}\_power                       | switch        | Power                                     |
| switch.{DEVICEID}\_screen_display              | switch        | Screen Display                            |
| switch.{DEVICEID}\_screen_display_alternate    | switch        | Screen Display Alternate                  |
| switch.{DEVICEID}\_self_clean                  | switch        | Self Clean                                |
| switch.{DEVICEID}\_smart_eye                   | switch        | Smart Eye                                 |
| switch.{DEVICEID}\_sound                       | switch        | Sound                                     |
| switch.{DEVICEID}\_swing_horizontal            | switch        | Swing Horizontal                          |
| switch.{DEVICEID}\_swing_vertical              | switch        | Swing Vertical                            |
| switch.{DEVICEID}\_wind_lr_angle               | select        | Airflow Horizontal                        |
| switch.{DEVICEID}\_wind_ud_angle               | select        | Airflow Vertical                          |
| switch.{DEVICEID}\_rate_select                 | select        | Power Rate Limit                          |
| switch.{DEVICEID}\_fan_speed                   | number        | Fan Speed Percent                         |

> **Note:** The appliance does not report the Prompt Tone (buzzer) setting; the integration keeps it locally and includes it in AC control commands that support the setting. BB fresh-air fan commands do not carry this setting. Its last on/off state is restored after a Home Assistant restart or an integration reload only while the optional Prompt Tone switch is enabled. If the saved entity state is unavailable or otherwise not on/off, a saved boolean `is_on` preference in the restore data is used as a fallback; other saved data is not restored.

Service diagnostic entities are optional. Devices that do not return the
corresponding Midea group data may leave these entities in an unknown state.

The optional Defrosting sensor appears in the integration options after the
device reports a valid Group 5 defrost value, including an inactive report.
Once enabled, the sensor is unavailable when the device is offline or no
defrost value is known. While the device remains online, the last reported value
can persist if subsequent Group 5 reports are missing or incomplete. The sensor
does not expire that value automatically.

### Optional air controls

The new Humidify and Purify switches and the Auxiliary Fan Speed select are
disabled by default. Enable the controls you want in the integration options.
Test each one on your AC and disable any that your model does not support.
Use the existing Fresh Air fan entity to control fresh air.

The Humidify binary sensor and the optional switch both read `humidify`.
Some models report the state but cannot change it over the LAN. On those
models, keep the sensor and leave the switch disabled.

On units with a shared fan, turn on Humidify, Purify or Fresh Air before
selecting Low, Medium, High or Full. Auxiliary Fan Speed applies to all active
functions. When all three are off, the speed shows as unknown and changing it
does not start the fan.

### Optional C1 group 5 diagnostics

The sensor selector offers these diagnostics on devices whose library exposes the
corresponding attributes:

- Defrost Phase reports Inactive, Starting, Active, or Ending. The raw protocol
  values are 0, 1, 2, and 3 respectively.
- Cumulative Compressor Runtime reports the appliance counter in hours.
- Current Compressor Runtime reports the device counter in 64-second steps.
  It wraps to zero after 16,384 seconds. A decrease alone does not indicate
  a compressor stop.
- Outdoor Fan Target Speed reports the commanded speed in rpm.

Phase, current runtime, and target speed expire when no fresh report arrives.

These options have no model or subtype restriction. Values require a matching
compact C1 group 5 reply; devices that do not return that format remain unknown.
Hardware verification currently covers Q11 units. Other models may use different
field meanings even with the same reply format, so disable any sensor that your
device does not support or reports incorrectly.

## Built-in fresh air system

Some Midea appliance be named "Fresh Air Appliance", the protocol that actually uses the air conditioner. If your fresh air appliance is identified as an air conditioner, you should check the Fresh Air Fan entity in CONFIGURE, and use this fan entity to control your fresh air appliance.\*\*\*

## Services

### midea_ac_lan.set_attribute

[![Service](https://my.home-assistant.io/badges/developer_call_service.svg)](https://my.home-assistant.io/redirect/developer_call_service/?service=midea_ac_lan.set_attribute)

Set the attribute of appliance. Service data:

| Name      | Description                                                                                                                                                                                                                                                                                                                                                        |
| --------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| device_id | The Appliance code (Device ID) of appliance                                                                                                                                                                                                                                                                                                                        |
| attribute | "anion"<br/>"aux_heating"<br/>"aux_heat_mode"<br/>"breeze_mode"<br/>"breezeless"<br/>"comfort_mode"<br/>"cool_power_saving"<br/>"dry"<br/>"eco_mode"<br/>"follow_me"<br/>"indirect_wind"<br/>"natural_wind"<br/>"prompt_tone"<br/>"power"<br/>"screen_display"<br/>"screen_display_2"<br/>"smart_eye"<br/>"swing_horizontal"<br/>"swing_vertical"<br/>"turbo_mode" |
| value     | true or false for switches including "cool_power_saving". For "aux_heat_mode" one of "off" / "aux_heat" / "aux_only"<br/>"breeze_mode" — "off" / "breeze_away" / "breeze_mild" / "breezeless"                                                                                                                                                                      |

| Name      | Description                                 |
| --------- | ------------------------------------------- |
| device_id | The Appliance code (Device ID) of appliance |
| attribute | fan_speed                                   |
| value     | Range 1 to 100 or "auto"                    |

For the new air controls, use the following service keys and values.
The integration maps `humidify_switch` to the device attribute `humidify`.

| `attribute`                  | `value`                                                                                                                                                                                                                       |
| ---------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `humidify_switch`, `purify`  | `true` or `false`                                                                                                                                                                                                             |
| `auxiliary_fan_mode`         | `low`, `medium`, `high` or `full` (turn on at least one function first)                                                                                                                                                       |
| `fresh_air_ventilation_mode` | `heat_exchange`, `gentle_intake`, `rapid_intake`, `gentle_exhaust`, `rapid_exhaust`, `auto`, or `recirculation` (only when supported by the device). Some models accept only `heat_exchange`, `boost`, `holiday`, and `auto`. |
| `cool_hot_sense`             | `true`, `false`                                                                                                                                                                                                               |
| `nobody_energy_save`         | `true`, `false`                                                                                                                                                                                                               |
| `wind_straight`              | `true`, `false`                                                                                                                                                                                                               |
| `wind_avoid`                 | `true`, `false`                                                                                                                                                                                                               |
| `dry_mode`                   | `dry`, `dryconstant` (constant temp/humidity), `dryauto` (Auto Dry)                                                                                                                                                           |
| `fresh_air_link`             | `true`, `false` (requires fresh air on, both actions select Auto)                                                                                                                                                             |
| `fresh_air_remove_odor`      | `true`, `false` (requires fresh air on and sterilization support)                                                                                                                                                             |

Example

```yaml
service: midea_ac_lan.set_attribute
data:
  device_id: XXXXXXXXXXXX
  attribute: eco_mode
  value: true
```

```yaml
service: midea_ac_lan.set_attribute
data:
  device_id: XXXXXXXXXXXX
  attribute: fan_speed
  value: auto
```
