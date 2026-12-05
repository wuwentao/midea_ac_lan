# Refrigerator

## Entities

### Default entity

No default entity.

### Extra entities

| EntityID                                             | Class         | Description                         |
| ---------------------------------------------------- | ------------- | ----------------------------------- |
| binary_sensor.{DEVICEID}\_bar_door                   | binary_sensor | Bar Door                            |
| binary_sensor.{DEVICEID}\_bar_door_overtime          | binary_sensor | Bar Door Overtime                   |
| binary_sensor.{DEVICEID}\_flex_zone_door             | binary_sensor | Flex-zone Door                      |
| binary_sensor.{DEVICEID}\_flex_zone_door_overtime    | binary_sensor | Flex-zone Door Overtime             |
| binary_sensor.{DEVICEID}\_freezer_door               | binary_sensor | Freezer Door                        |
| binary_sensor.{DEVICEID}\_freezer_door_overtime      | binary_sensor | Freezer Door Overtime               |
| binary_sensor.{DEVICEID}\_refrigerator_door          | binary_sensor | Refrigerator Door                   |
| binary_sensor.{DEVICEID}\_refrigerator_door_overtime | binary_sensor | Refrigerator Door Overtime          |
| binary_sensor.{DEVICEID}\_microcrystal_fresh         | binary_sensor | Microcrystal Fresh                  |
| binary_sensor.{DEVICEID}\_electronic_smell           | binary_sensor | Deodorizing sterilizing             |
| sensor.{DEVICEID}\_flex_zone_actual_temp             | sensor        | Flex-zone Actual Temperature        |
| sensor.{DEVICEID}\_flex_zone_setting_temp            | sensor        | Flex-zone Setting Temperature       |
| sensor.{DEVICEID}\_freezer_actual_temp               | sensor        | Freezer Actual Temperature          |
| sensor.{DEVICEID}\_freezer_setting_temp              | sensor        | Freezer Setting Temperature         |
| sensor.{DEVICEID}\_energy_consumption                | sensor        | Energy Consumptio                   |
| sensor.{DEVICEID}\_refrigerator_actual_temp          | sensor        | Refrigerator Actual Temperature     |
| sensor.{DEVICEID}\_refrigerator_setting_temp         | sensor        | Refrigerator setting Temperature    |
| sensor.{DEVICEID}\_right_flex_zone_actual_temp       | sensor        | Right Flex-zone Actual Temperature  |
| sensor.{DEVICEID}\_right_flex_zone_setting_temp      | sensor        | Right Flex-zone Setting Temperature |
| sensor.{DEVICEID}\_humidity                          | sensor        | Humidity                            |
| sensor.{DEVICEID}\_variable_mode                     | sensor        | Variable Mode                       |
| switch.{DEVICEID}\_storage_mode                      | switch        | Fast Cool                           |
| switch.{DEVICEID}\_freezing_mode                     | switch        | Fast Freeze                         |
| switch.{DEVICEID}\_holiday_mode                      | switch        | Holiday Mode                        |

### Midea refrigerator modes

Enable the optional Fast Cool, Fast Freeze, and Holiday Mode switches to control
the corresponding modes on standard Midea CA refrigerators. The available
Midea `0000` CA Lua revisions all define these modes in the same X00 mode byte;
the library preserves each appliance's reported X00 body length when writing.
Toshiba `0008` CA refrigerators use a different protocol and remain read-only.

Model `310Z999Z`, subtype `56`, has completed physical ON/OFF verification for
all three modes. Other standard Midea CA models are protocol-backed but should
be hardware-tested before relying on the controls. The canonical entity keys
shown in the table keep unique IDs stable; legacy preview option names are
recognized automatically.

### 310A2111 flex-zone mode

For model `310A2111`, subtype `56`, the `midea-lan` library derives the App preset
for `variable_mode` from the reported flex-zone **setting** temperature: 6°C is
Mother & Infant (`baby`), 2°C is Treasure (`treasure`), and 0°C is Zero Degree
(`zero`). Other temperatures, missing values, and non-numeric values are
reported as unknown. This is a read-only interpretation; it sends no commands.
Other refrigerator models and subtypes retain their existing mode behavior.

Enable Variable Mode under the integration's extra sensor options. The entity
ID remains `sensor.{DEVICEID}_variable_mode`.

Home Assistant only displays the library's mode keys through translations.
The pinned `midea-lan==2026.10.0` release contains the 310A2111 mapping, and all
locales shipped by the integration provide labels for every variable-mode key.

## Service

No services.
