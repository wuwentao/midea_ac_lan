# 消毒碗柜

## 实体

### 默认实体

所有 B3 实体默认启用。型号 `0090Q15S`（subtype 3）仅有上下两层，因此排除 6 个 `middle_compartment_*` 中层实体。

| EntityID                                                | 类型          | 名称                           | 描述         |
| ------------------------------------------------------- | ------------- | ------------------------------ | ------------ |
| binary_sensor.{DEVICEID}\_top_compartment_door          | binary_sensor | Top Compartment Door Status    | 上层门状态   |
| binary_sensor.{DEVICEID}\_top_compartment_preheating    | binary_sensor | Top Compartment Preheating     | 上层预热     |
| binary_sensor.{DEVICEID}\_top_compartment_cooling       | binary_sensor | Top Compartment Cooling        | 上层冷却     |
| binary_sensor.{DEVICEID}\_middle_compartment_door       | binary_sensor | Middle Compartment Door Status | 中层门状态   |
| binary_sensor.{DEVICEID}\_middle_compartment_preheating | binary_sensor | Middle Compartment Preheating  | 中层预热     |
| binary_sensor.{DEVICEID}\_middle_compartment_cooling    | binary_sensor | Middle Compartment Cooling     | 中层冷却     |
| binary_sensor.{DEVICEID}\_bottom_compartment_door       | binary_sensor | Bottom Compartment Door Status | 下层门状态   |
| binary_sensor.{DEVICEID}\_bottom_compartment_preheating | binary_sensor | Bottom Compartment Preheating  | 下层预热     |
| binary_sensor.{DEVICEID}\_bottom_compartment_cooling    | binary_sensor | Bottom Compartment Cooling     | 下层冷却     |
| sensor.{DEVICEID}\_top_compartment_status               | sensor        | Top Compartment Status         | 上层状态     |
| sensor.{DEVICEID}\_top_compartment_temperature          | sensor        | Top Compartment Temperature    | 上层温度     |
| sensor.{DEVICEID}\_top_compartment_remaining            | sensor        | Top Compartment Remaining      | 上层剩余时间 |
| sensor.{DEVICEID}\_middle_compartment_status            | sensor        | Middle Compartment Status      | 中层状态     |
| sensor.{DEVICEID}\_middle_compartment_temperature       | sensor        | Middle Compartment Temperature | 中层温度     |
| sensor.{DEVICEID}\_middle_compartment_remaining         | sensor        | Middle Compartment Remaining   | 中层剩余时间 |
| sensor.{DEVICEID}\_bottom_compartment_status            | sensor        | Bottom Compartment Status      | 下层状态     |
| sensor.{DEVICEID}\_bottom_compartment_temperature       | sensor        | Bottom Compartment Temperature | 下层温度     |
| sensor.{DEVICEID}\_bottom_compartment_remaining         | sensor        | Bottom Compartment Remaining   | 下层剩余时间 |

### 控制实体（型号 0090Q15S，subtype 3）

通过 `select` 实体提供本地控制，协议来自 `midea-lua/lua/0xB3/T_0000_B3_0090Q15S_2022012701.lua`（set / `0x21`）。每条指令只写入对应仓的状态/模式字节，其余字节保持 `0xFF`（不变），因此上下两层可独立控制。这些实体仅对已标定的型号 `0090Q15S`（subtype 3）启用。

| EntityID                                      | 类型   | 名称       |
| --------------------------------------------- | ------ | ---------- |
| select.{DEVICEID}\_top_compartment_program    | select | 上层程序   |
| select.{DEVICEID}\_bottom_compartment_program | select | 下层程序   |
| select.{DEVICEID}\_top_compartment_power      | select | 上层电源   |
| select.{DEVICEID}\_bottom_compartment_power   | select | 下层电源   |

程序选项由型号 0090Q15S 实机帧标定：

| 选项                  | 模式字节 | 程序       |
| --------------------- | -------- | ---------- |
| `off`                 | `0x00`   | 取消/无程序 |
| `dry`                 | `0x02`   | 烘干       |
| `high_temp_disinfect` | `0x03`   | 高温消毒   |
| `clean`               | `0x17`   | 保洁       |
| `long_storage`        | `0x1A`   | 长效储存   |

电源选项为 `off`（关机，`0x00`）、`standby`（开机待机，`0x01`）与 `working`（运行中，`0x02`）。设备上报的 `delay` 与 `finished` 激活态显示为 `working`，避免运行中的仓被误显示为待机。

> **注意：** 程序码在型号 `0090Q15S`（subtype 3）上标定。其他 B3 型号可能使用不同模式码，启用控制前请对照该型号的 Lua 文件确认。

## Service

No services.
