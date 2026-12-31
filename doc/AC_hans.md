# 家用空调

## 特性

- 支持目标温度设定
- 支持运行模式设定
- 支持风扇模式设定
- 支持摆风模式设定
- 支持预设模式设定
- 支持出风角度设定
- 支持内置新风系统

### 支持的模式

- 舒适模式
- 节能模式
- 强力模式

## 自定义

### 温度调整步长

默认值：`0.5`

```json
{ "temperature_step": 1 }
```

### 温度范围

温控实体显示的最低/最高目标温度。默认情况下，若设备上报了温度能力（B5 报文）
则按其取值，否则回退为 16~30 °C。当设备未上报温度范围，或上报的范围不正确时，
可用以下选项手动覆盖（请通过美的 App 或遥控器确认正确的取值）。两个值均为可选。

```json
{ "min_temperature": 16, "max_temperature": 30 }
```

### 能力配置

设备支持的能力默认会从 B5 能力报文中自动识别。自定义配置可以从两个层面覆盖
自动识别的结果：第一类是强制开启或关闭某个能力的总开关，第二类是定义某些
能力对应的取值或范围，决定 Home Assistant 中显示哪些控制项。

#### 能力总开关

使用 `capabilities` 自定义键可以强制开启 B5 能力报文中没有上报的功能，或强制
关闭设备错误上报的功能。这些值会合并到 `midea-lan` 的能力表中，并且会强制
覆盖设备回复的结果：优先级为 自定义 > B5 能力 > 默认值。

```json
{ "capabilities": { "self_clean": true, "rate_select": 2 } }
```

普通开关类能力使用 `true` 或 `false` 开启/关闭。像 `rate_select` 这样表示档位
或级别数量的能力使用整数；使用 `false` 或 `0` 可关闭该能力。

示例：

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

建议只在已经通过美的 App 或遥控器确认设备确实支持该功能时开启能力。若物理
设备并不支持，被强制开启的相关实体可能保持不可用、未知，或无法更新。

#### 能力取值和范围

运行模式、风速、摆风和预设会根据设备的 B5 能力上报自动识别（例如仅制冷的移动空调
只显示 `cool`/`dry`/`fan_only`、`low`/`high`/`auto` 风速，无摆风，并保留
`comfort`/`sleep` 预设以及 B5 上报的其它预设）。如果尚未解析到能力映射，默认会显示
全部预设。

部分能力无法推断（旧版库，或协议本身不声明的功能，如 `comfort`/`sleep` 预设），
可通过自定义覆盖（请通过美的 App 或遥控器确认真实取值）：

```json
{
  "swing": false,
  "hvac_modes": ["off", "cool", "dry", "fan_only"],
  "preset_modes": ["none"],
  "fan_modes": ["silent", "low", "medium", "high", "auto"]
}
```

- `swing`（布尔）：强制开启/关闭摆风控制。
- `hvac_modes`（列表）：限制显示的模式，`off` 始终保留。可选值：`off`、`auto`、`cool`、`dry`、`heat`、`fan_only`。
- `preset_modes`（列表）：限制预设，`none` 始终保留；用 `["none"]` 可完全移除预设控制。可选值：`none`、`comfort`、`eco`、`boost`、`sleep`、`away`。
- `fan_modes`（列表）：限制显示的风速。可选值：`silent`、`low`、`medium`、`high`、`full`、`auto`。

优先级为 自定义 > B5 能力 > 默认值。所有键均为可选；省略则使用自动识别的集合。

### 空调功耗分析方法

> **需要硬件支持：** 这些功耗属性依赖空调内置的额外计量硬件，并不是纯软件
> 功能，也不是所有型号都支持。启用前请确认你的空调硬件和美的美居/云端应用
> 确实能上报这些数据。如果这些属性始终为 `0`、不可用，或美的美居/云端应用
> 也不提供对应功能，请在 `midea_ac_lan` 中移除或禁用该设备的这些属性。

空调功耗数据有 5 种不同的解析方式，但无法预先判断哪一种适合你的设备。如果
解析方式只会改变已上报字节的解码方式，无法为不具备计量硬件的设备增加功耗支持。
请先确认硬件和美的美居/云端应用支持，再尝试切换其它方法。

默认值：`1`

下面的方法仅适用于 C1 分组 `0x44` 的能耗和实时功率字段，不适用于 AC A5
通知报文。库会直接将 A5 的 `realtime_power` 解码为瓦特，且不会对其使用
`power_analysis_method`。

|    值 | 能耗解码                            | 实时功率解码 |
| ----: | ----------------------------------- | ------------ |
|   `1` | BCD（每个解码单位 `0.01 kWh`）      | BCD          |
|   `2` | 二进制（每个解码单位 `0.1 kWh`）    | 二进制       |
|   `3` | 100 进制（每个解码单位 `0.01 kWh`） | 100 进制     |
|  `12` | 二进制（每个解码单位 `0.01 kWh`）   | 二进制       |
| `101` | BCD（每个解码单位 `0.01 kWh`）      | 二进制       |

模式 `12` 与模式 `2` 一样使用二进制解码，但最终能耗单位为每个解码单位
`0.01 kWh`，是模式 `2` 的 `0.1 kWh` 的十分之一。实时功率单位为每个解码
单位 `0.1 W`。

```json
{ "power_analysis_method": 2 }
```

已知设置：

| 设备                       | 模式 |
| :------------------------- | ---: |
| Midea PortaSplit           |   12 |
| Midea 00000Q1D subtype 524 |  101 |

## 生成实体

### 默认生成实体

| 实体ID                      | 类型    | 描述       |
| --------------------------- | ------- | ---------- |
| climate.{DEVICEID}\_climate | climate | 恒温器实体 |

### 额外生成实体

| EntityID                                       | 类型          | 名称                                      | 描述                         |
| ---------------------------------------------- | ------------- | ----------------------------------------- | ---------------------------- |
| sensor.{DEVICEID}\_full_dust                   | binary_sensor | Full of Dust                              | 尘满                         |
| sensor.{DEVICEID}\_indoor_co2                  | sensor        | CO₂                                       | CO₂（BB 中央空调和分体机）   |
| sensor.{DEVICEID}\_indoor_pm25                 | sensor        | PM2.5                                     | PM2.5（BB 中央空调和分体机） |
| sensor.{DEVICEID}\_indoor_tvoc                 | sensor        | TVOC                                      | TVOC（BB 中央空调和分体机）  |
| sensor.{DEVICEID}\_indoor_humidity             | sensor        | Indoor humidity                           | 湿度                         |
| binary_sensor.{DEVICEID}\_humidify             | binary_sensor | Humidify                                  | 加湿                         |
| sensor.{DEVICEID}\_target_humidity             | sensor        | Target Humidity                           | 目标湿度                     |
| sensor.{DEVICEID}\_indoor_temperature          | sensor        | Indoor Temperature                        | 室内温度                     |
| sensor.{DEVICEID}\_outdoor_temperature         | sensor        | Outdoor Temperature                       | 室外机温度                   |
| sensor.{DEVICEID}\_total_energy_consumption    | sensor        | Total Energy Consumption                  | 总能耗                       |
| sensor.{DEVICEID}\_current_energy_consumption  | sensor        | Current Energy Consumption                | 当前能耗                     |
| sensor.{DEVICEID}\_realtime_power              | sensor        | Realtime Power                            | 实时功率                     |
| sensor.{DEVICEID}\_pmv                         | sensor        | PMV (Predicted Mean Vote)                 | PMV（预测平均投票）          |
| sensor.{DEVICEID}\_error_code                  | sensor        | Error Code                                | 错误代码                     |
| sensor.{DEVICEID}\_compressor_frequency        | sensor        | Compressor Frequency                      | 压缩机频率                   |
| sensor.{DEVICEID}\_target_compressor_frequency | sensor        | Target Compressor Frequency               | 压缩机目标频率               |
| sensor.{DEVICEID}\_compressor_current          | sensor        | Compressor Current                        | 压缩机电流                   |
| sensor.{DEVICEID}\_compressor_voltage          | sensor        | Compressor Voltage                        | 压缩机电压                   |
| sensor.{DEVICEID}\_compressor_power            | sensor        | Compressor Power                          | 压缩机实时功率               |
| sensor.{DEVICEID}\_indoor_ambient_temperature  | sensor        | Indoor Ambient Temperature (T1)           | 室内环境温度 (T1)            |
| sensor.{DEVICEID}\_indoor_coil_temperature     | sensor        | Indoor Coil Temperature (T2)              | 室内盘管温度 (T2)            |
| sensor.{DEVICEID}\_outdoor_coil_temperature    | sensor        | Outdoor Coil Temperature (T3)             | 室外盘管温度 (T3)            |
| sensor.{DEVICEID}\_outdoor_ambient_temperature | sensor        | Outdoor Ambient Temperature (T4)          | 室外环境温度 (T4)            |
| sensor.{DEVICEID}\_discharge_pipe_temperature  | sensor        | Discharge Pipe Temperature (TP)           | 排气管温度 (TP)              |
| sensor.{DEVICEID}\_indoor_fan_speed            | sensor        | Indoor Fan Speed                          | 内风机转速                   |
| sensor.{DEVICEID}\_target_indoor_fan_speed     | sensor        | Target Indoor Fan Speed                   | 内风机目标转速               |
| sensor.{DEVICEID}\_water_pump_running          | binary_sensor | Water Pump Running                        | 水泵运行                     |
| binary_sensor.{DEVICEID}\_defrosting           | binary_sensor | Defrosting                                | 除霜                         |
| sensor.{DEVICEID}\_defrost_phase               | sensor        | Defrost Phase                             | 化霜阶段                     |
| sensor.{DEVICEID}\_compressor_cumulative_hours | sensor        | Cumulative Compressor Runtime             | 压缩机累计运行时间           |
| sensor.{DEVICEID}\_outdoor_fan_target_speed    | sensor        | Outdoor Fan Target Speed                  | 室外风机目标转速             |
| sensor.{DEVICEID}\_outdoor_fan_actual_speed    | sensor        | Outdoor Fan Actual Speed (optional)       | 室外风机实际转速（可选）     |
| sensor.{DEVICEID}\_compressor_current_runtime  | sensor        | Current Compressor Runtime (Device Value) | 压缩机当前运行时间（设备值） |
| fan.{DEVICEID}\_fresh_air                      | fan           | Fresh Air                                 | 新风                         |
| fan.{DEVICEID}\_fresh_air_exhaust              | fan           | Fresh Air Exhaust                         | 排风                         |
| select.{DEVICEID}\_auxiliary_fan_mode          | select        | Auxiliary Fan Speed                       | 辅助风机风速                 |
| switch.{DEVICEID}\_humidify                    | switch        | Humidify                                  | 加湿                         |
| switch.{DEVICEID}\_fresh_air_link              | switch        | Fresh Air Link                            | 新风联动                     |
| switch.{DEVICEID}\_fresh_air_remove_odor       | switch        | Fresh Air Sterilization                   | 新风除菌                     |
| switch.{DEVICEID}\_purify                      | switch        | Purify                                    | 净化                         |
| select.{DEVICEID}\_fresh_air_mode              | select        | Fresh Air Speed                           | 新风风速                     |
| select.{DEVICEID}\_fresh_air_ventilation_mode  | select        | Fresh Air Mode                            | 新风模式                     |
| select.{DEVICEID}\_fresh_air_exhaust_mode      | select        | Fresh Air Exhaust Speed                   | 排风风速                     |
| select.{DEVICEID}\_aux_heat_mode               | select        | Aux Heat Mode                             | 电辅热模式                   |
| switch.{DEVICEID}\_anion                       | switch        | Anion (Ionizer, Air Magic)                | 负离子（Air Magic）          |
| switch.{DEVICEID}\_aux_heating                 | switch        | Aux Heating                               | 电辅热                       |
| switch.{DEVICEID}\_boost_mode                  | switch        | Boost Mode                                | 强劲模式                     |
| switch.{DEVICEID}\_cool_hot_sense              | switch        | Thermal Sensing                           | 知冷暖（中央空调 BB）        |
| switch.{DEVICEID}\_nobody_energy_save          | switch        | Unoccupied Energy Saving                  | 无人节能（中央空调 BB）      |
| switch.{DEVICEID}\_wind_straight               | switch        | Follow Occupant                           | 风吹人（中央空调 BB）        |
| switch.{DEVICEID}\_wind_avoid                  | switch        | Avoid Occupant                            | 风避人（中央空调 BB）        |
| select.{DEVICEID}\_dry_mode                    | select        | Dry Mode                                  | 除湿模式（中央空调 BB）      |
| select.{DEVICEID}\_breeze_mode                 | select        | Breeze Mode                               | 风感模式                     |
| switch.{DEVICEID}\_breezeless                  | switch        | Breezeless                                | 无风感                       |
| switch.{DEVICEID}\_comfort_mode                | switch        | Comfort Mode                              | 舒省模式                     |
| switch.{DEVICEID}\_degerming                   | switch        | Degerming                                 | 除菌                         |
| switch.{DEVICEID}\_dry                         | switch        | Dry                                       | 干燥                         |
| switch.{DEVICEID}\_eco_mode                    | switch        | ECO Mode                                  | ECO模式                      |
| switch.{DEVICEID}\_ieco                        | switch        | iECO                                      | iECO 节能                    |
| switch.{DEVICEID}\_cool_power_saving           | switch        | Cool Power Saving (supported models only) | 酷省电（仅支持该功能的机型） |
| switch.{DEVICEID}\_follow_me                   | switch        | Follow Me                                 | 随身感                       |
| switch.{DEVICEID}\_indirect_wind               | switch        | Indirect Wind                             | 防直吹                       |
| switch.{DEVICEID}\_natural_wind                | switch        | Natural Wind                              | 自然风                       |
| switch.{DEVICEID}\_prompt_tone                 | switch        | Prompt Tone                               | 提示音                       |
| switch.{DEVICEID}\_power                       | switch        | Power                                     | 电源开关                     |
| switch.{DEVICEID}\_screen_display              | switch        | Screen Display                            | 屏幕显示                     |
| switch.{DEVICEID}\_screen_display_alternate    | switch        | Screen Display Alternate                  | 屏幕显示备用开关             |
| switch.{DEVICEID}\_self_clean                  | switch        | Self Clean                                | 自清洁                       |
| switch.{DEVICEID}\_smart_eye                   | switch        | Smart Eye                                 | 智慧眼                       |
| switch.{DEVICEID}\_sound                       | switch        | Sound                                     | 声音                         |
| switch.{DEVICEID}\_swing_horizontal            | switch        | Swing Horizontal                          | 水平摆风                     |
| switch.{DEVICEID}\_swing_vertical              | switch        | Swing Vertical                            | 垂直摆风                     |
| switch.{DEVICEID}\_wind_lr_angle               | select        | Airflow Horizontal                        | 水平出风                     |
| switch.{DEVICEID}\_wind_ud_angle               | select        | Airflow Vertical                          | 垂直出风                     |
| switch.{DEVICEID}\_rate_select                 | select        | Power Rate Limit                          | 功率限制                     |
| switch.{DEVICEID}\_fan_speed                   | number        | Fan Speed Percent                         | 风速百分比                   |

> **注意：** 设备不会上报提示音（蜂鸣器）设置，该设置由集成在本地保存，并在支持该设置的空调控制指令中发送。BB 新风风机指令不包含此设置。仅在已启用可选的提示音开关时，Home Assistant 重启或集成重新加载后才会恢复最后的 on/off 状态；如果保存的实体状态为 unavailable 或其他非 on/off 状态，则使用恢复数据中的布尔 `is_on` 偏好作为备用值；其他保存数据不会恢复。

服务诊断实体为可选实体。如果设备不返回相应的美的分组数据，这些实体可能保持未知状态。

可选的除霜传感器会在设备通过第 5 组数据报告有效的除霜状态后出现在集成选项中，
包括设备报告未在除霜时。启用后，如果设备离线或尚未获得除霜状态，传感器将显示为不可用。
设备在线时，如果后续第 5 组数据缺失或不完整，传感器可能保留上一次报告的状态，
该状态不会自动过期。

### 可选空气调节功能

加湿开关、净化开关和辅助风机风速选择器默认均不启用。请在集成选项中按需启用并测试，设备不支持的功能请禁用。新风仍通过已有的新风风扇实体控制。

加湿二进制传感器和可选的加湿开关都读取 `humidify` 属性。部分机型只能上报加湿状态，无法通过局域网控制加湿。此时可保留传感器，禁用开关。

在共用风机的设备上，请先开启加湿、净化或新风，再选择低速、中速、高速或强劲。辅助风机风速对所有已开启的功能生效。全部关闭时，风速显示为未知，更改风速不会启动风机。

### 可选 C1 第 5 组诊断传感器

在设备库提供相应属性时，可在传感器选项中启用以下诊断：

- 化霜阶段显示为未运行、启动中、运行中或结束中；对应的协议原始值分别为 0、1、2 和 3。
- 压缩机累计运行时间：设备计数值，单位为小时。
- 当前压缩机运行时间：每步 64 秒，16,384 秒后回绕到零。计数下降本身不表示压缩机停机。
- 室外风机目标转速：单位为转/分钟。

未收到新数据时，化霜阶段、当前运行时间和目标转速会过期。

这些选项不限制型号或子类型。数值需要设备返回匹配的紧凑型 C1 第 5 组响应；
不返回该格式的设备将保持未知状态。目前仅在 Q11 设备上完成了硬件验证。
其他型号即使返回相同格式，字段含义仍可能不同；如果设备不支持某个传感器
或报告的数值不正确，请在选项中禁用该传感器。

## 内置新风系统

部分美的的"中央新风机"产品，其实使用了空调的协议。如果你的新风机被识别为空调，则只用在选项中勾选"Fresh Air"的fan实体，然后使用该fan实体控制新风机即可。

## 服务

### midea_ac_lan.set_attribute

[![Service](https://my.home-assistant.io/badges/developer_call_service.svg)](https://my.home-assistant.io/redirect/developer_call_service/?service=midea_ac_lan.set_attribute)

设置设备属性, 服务数据:

| 名称      | 描述                                                                                                                                                                                                                                                                                                                                                               |
| --------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| device_id | 设备的编号(Device ID)                                                                                                                                                                                                                                                                                                                                              |
| attribute | "anion"<br/>"aux_heating"<br/>"aux_heat_mode"<br/>"breeze_mode"<br/>"breezeless"<br/>"comfort_mode"<br/>"cool_power_saving"<br/>"dry"<br/>"eco_mode"<br/>"follow_me"<br/>"indirect_wind"<br/>"natural_wind"<br/>"prompt_tone"<br/>"power"<br/>"screen_display"<br/>"screen_display_2"<br/>"smart_eye"<br/>"swing_horizontal"<br/>"swing_vertical"<br/>"turbo_mode" |
| value     | 开关类（含 "cool_power_saving"）为 true 或 false；"aux_heat_mode" 取值为 "off" / "aux_heat" / "aux_only"<br/>"breeze_mode" — "off" / "breeze_away" / "breeze_mild" / "breezeless"                                                                                                                                                                                  |

| 名称      | 描述                  |
| --------- | --------------------- |
| device_id | 设备的编号(Device ID) |
| attribute | fan_speed             |
| value     | 范围为1-100, 或者auto |

新增空气调节功能的服务参数如下。集成会将 `humidify_switch` 映射到设备属性 `humidify`。

| `attribute`                  | `value`                                                                                                                                                                                                                                                                                                            |
| ---------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `humidify_switch`、`purify`  | `true` 或 `false`                                                                                                                                                                                                                                                                                                  |
| `auxiliary_fan_mode`         | `low`、`medium`、`high` 或 `full`（需先开启至少一个功能）                                                                                                                                                                                                                                                          |
| `fresh_air_ventilation_mode` | `heat_exchange`（热交换）、`gentle_intake`（舒缓进风）、`rapid_intake`（快速进风）、`gentle_exhaust`（舒缓排风）、`rapid_exhaust`（快速排风）、`auto`（自动）或 `recirculation`（内循环，仅支持该功能的设备可选）。部分机型仅支持 `heat_exchange`（热交换）、`boost`（强劲）、`holiday`（度假）和 `auto`（自动）。 |
| `cool_hot_sense`             | `true`、`false`                                                                                                                                                                                                                                                                                                    |
| `nobody_energy_save`         | `true`、`false`                                                                                                                                                                                                                                                                                                    |
| `wind_straight`              | `true`、`false`                                                                                                                                                                                                                                                                                                    |
| `wind_avoid`                 | `true`、`false`                                                                                                                                                                                                                                                                                                    |
| `dry_mode`                   | `dry`、`dryconstant`（恒温恒湿）、`dryauto`（自动抽湿）                                                                                                                                                                                                                                                            |
| `fresh_air_link`             | `true`、`false`（开启新风后可用，开关联动都会切换到自动模式）                                                                                                                                                                                                                                                      |
| `fresh_air_remove_odor`      | `true`、`false`（开启新风后可用，仅支持除菌的设备显示）                                                                                                                                                                                                                                                            |

示例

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
  value: 65
```
