# 消毒碗柜

## 实体

### 默认实体

没有默认实体。所有 B3 实体均保持可选，用户可在集成选项中启用或禁用。
以下 4 个控制实体仅针对型号 `0090Q15S`、subtype `3` 标定。

| EntityID                                                | 类型          | 名称                           | 描述         |
| ------------------------------------------------------- | ------------- | ------------------------------ | ------------ |
| binary_sensor.{DEVICEID}\_top_compartment_door          | binary_sensor | Top Compartment Door Status    | 上层门状态   |
| binary_sensor.{DEVICEID}\_top_compartment_preheating    | binary_sensor | Top Compartment Preheating     | 上层预热     |
| binary_sensor.{DEVICEID}\_top_compartment_cooling       | binary_sensor | Top Compartment Cooling        | 上层冷却     |
| binary_sensor.{DEVICEID}\_bottom_compartment_door       | binary_sensor | Bottom Compartment Door Status | 下层门状态   |
| binary_sensor.{DEVICEID}\_bottom_compartment_preheating | binary_sensor | Bottom Compartment Preheating  | 下层预热     |
| binary_sensor.{DEVICEID}\_bottom_compartment_cooling    | binary_sensor | Bottom Compartment Cooling     | 下层冷却     |
| sensor.{DEVICEID}\_top_compartment_status               | sensor        | Top Compartment Status         | 上层状态     |
| sensor.{DEVICEID}\_top_compartment_temperature          | sensor        | Top Compartment Temperature    | 上层温度     |
| sensor.{DEVICEID}\_top_compartment_remaining            | sensor        | Top Compartment Remaining      | 上层剩余时间 |
| sensor.{DEVICEID}\_bottom_compartment_status            | sensor        | Bottom Compartment Status      | 下层状态     |
| sensor.{DEVICEID}\_bottom_compartment_temperature       | sensor        | Bottom Compartment Temperature | 下层温度     |
| sensor.{DEVICEID}\_bottom_compartment_remaining         | sensor        | Bottom Compartment Remaining   | 下层剩余时间 |

### 扩展实体

6 个 `middle_compartment_*` 中层实体为可选实体（默认不启用），可在集成选项中开启。型号 `0090Q15S`（subtype 3）仅有上下两层，因此这些实体对该型号没有实际用途；保留给带中层的其他 B3 型号使用。

| EntityID                                                | 类型          | 名称                           | 描述         |
| ------------------------------------------------------- | ------------- | ------------------------------ | ------------ |
| binary_sensor.{DEVICEID}\_middle_compartment_door       | binary_sensor | Middle Compartment Door Status | 中层门状态   |
| binary_sensor.{DEVICEID}\_middle_compartment_preheating | binary_sensor | Middle Compartment Preheating  | 中层预热     |
| binary_sensor.{DEVICEID}\_middle_compartment_cooling    | binary_sensor | Middle Compartment Cooling     | 中层冷却     |
| sensor.{DEVICEID}\_middle_compartment_status            | sensor        | Middle Compartment Status      | 中层状态     |
| sensor.{DEVICEID}\_middle_compartment_temperature       | sensor        | Middle Compartment Temperature | 中层温度     |
| sensor.{DEVICEID}\_middle_compartment_remaining         | sensor        | Middle Compartment Remaining   | 中层剩余时间 |

### 控制实体（型号 0090Q15S，subtype 3）

通过 `select` 实体提供本地控制，协议来自 `midea-lua/lua/0xB3/T_0000_B3_0090Q15S_2022012701.lua`（set / `0x21`）。每条指令只写入对应仓的状态/模式字节，其余字节保持 `0xFF`（不变），因此上下两层可独立控制。这些实体仅对已标定的型号 `0090Q15S`（subtype 3）启用。

| EntityID                                      | 类型   | 名称     |
| --------------------------------------------- | ------ | -------- |
| select.{DEVICEID}\_top_compartment_program    | select | 上层程序 |
| select.{DEVICEID}\_bottom_compartment_program | select | 下层程序 |
| select.{DEVICEID}\_top_compartment_power      | select | 上层电源 |
| select.{DEVICEID}\_bottom_compartment_power   | select | 下层电源 |

程序选项由型号 0090Q15S 实机帧标定：

| 选项                  | 模式字节 | 程序        |
| --------------------- | -------- | ----------- |
| `off`                 | `0x00`   | 取消/无程序 |
| `dry`                 | `0x02`   | 烘干        |
| `high_temp_disinfect` | `0x03`   | 高温消毒    |
| `clean`               | `0x17`   | 保洁        |
| `long_storage`        | `0x1A`   | 长效储存    |

电源选项为 `off`（关机，`0x00`）、`standby`（开机待机，`0x01`）与 `working`（运行中，`0x02`）。设备上报的 `delay` 与 `finished` 激活态显示为 `working`，避免运行中的仓被误显示为待机。

> **注意：** 程序码在型号 `0090Q15S`（subtype 3）上标定。其他 B3 型号可能使用不同模式码，启用控制前请对照该型号的 Lua 文件确认。

## 服务

### midea_ac_lan.set_attribute

通用服务同样支持上述 4 个控制实体键，并强制执行与选择实体相同的型号/子类型限制（仅型号 `0090Q15S`、subtype 3；其他 B3 型号的调用会被拒绝且不会发送指令）。与选择实体不同，服务会将值原样转发给协议库，不翻译 Home Assistant 的选择标签，也不校验选择实体的选项列表，因此请直接传入下表中的协议选项名。

| `attribute`                                             | 可用值                                                       |
| ------------------------------------------------------- | ------------------------------------------------------------ |
| `top_compartment_program`, `bottom_compartment_program` | `off`、`dry`、`high_temp_disinfect`、`clean`、`long_storage` |
| `top_compartment_power`, `bottom_compartment_power`     | `off`、`standby`、`working`                                  |

示例

```yaml
service: midea_ac_lan.set_attribute
data:
  device_id: XXXXXXXXXXXX
  attribute: top_compartment_program
  value: clean
```
