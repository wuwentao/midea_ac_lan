# 酒柜

## 功能

- 支持设定温度（-4 至 18 °C）、预设模式和速冷
- 上报箱内与环境温度、压缩机、风机、化霜和内部照明状态
- 上报压缩机耗电量和估算总耗电量
- 已在型号 `MDRX150FGGGL03`（subtype 56）上测试。该设备类型没有公开的 Lua 协议。

## 行为说明

- 选择预设模式或速冷时，设备会自行改变设定温度。
- 设定温度会退出预设模式或速冷。
- 关闭速冷或选择 `none` 模式，会回到上一次的手动温度。
- 内部照明无法控制。
- `estimated_total_energy` 在压缩机耗电量上，加上另外两个负载的运行时间乘以 16.7 W 和 10.8 W
  （在一台设备上以 127 V 测得）。
- `defrost` 和 `aux_load` 由运行时间计数器推算，断电后计数器清零。

## 实体

### 默认实体

| 实体 ID                                 | 类型   | 描述     |
| --------------------------------------- | ------ | -------- |
| number.{DEVICEID}\_target\_temperature  | number | 目标温度 |
| select.{DEVICEID}\_mode                 | select | 模式     |
| switch.{DEVICEID}\_turbo                | switch | 速冷     |
| sensor.{DEVICEID}\_current\_temperature | sensor | 当前温度 |

### 额外实体

| 实体 ID                                     | 类型          | 描述                 |
| ------------------------------------------- | ------------- | -------------------- |
| sensor.{DEVICEID}\_ambient\_temperature     | sensor        | 环境温度             |
| sensor.{DEVICEID}\_compressor\_level        | sensor        | 压缩机档位           |
| binary\_sensor.{DEVICEID}\_compressor       | binary_sensor | 压缩机               |
| binary\_sensor.{DEVICEID}\_fan              | binary_sensor | 风机                 |
| binary\_sensor.{DEVICEID}\_defrost          | binary_sensor | 化霜                 |
| binary\_sensor.{DEVICEID}\_aux\_load        | binary_sensor | 辅助负载             |
| binary\_sensor.{DEVICEID}\_light            | binary_sensor | 照明（只读）         |
| sensor.{DEVICEID}\_compressor\_energy       | sensor        | 压缩机耗电量         |
| sensor.{DEVICEID}\_estimated\_total\_energy | sensor        | 估算总耗电量         |
| sensor.{DEVICEID}\_uptime                   | sensor        | 运行时间             |
| sensor.{DEVICEID}\_defrost\_time            | sensor        | 化霜时间             |
| sensor.{DEVICEID}\_aux\_load\_time          | sensor        | 辅助负载运行时间     |
| sensor.{DEVICEID}\_fan\_time                | sensor        | 风机运行时间         |
| sensor.{DEVICEID}\_light\_time              | sensor        | 照明时间             |
| sensor.{DEVICEID}\_cabinet\_sensor\_raw     | sensor        | 箱内传感器（原始值） |
| sensor.{DEVICEID}\_defrost\_sensor\_raw     | sensor        | 化霜传感器（原始值） |
| sensor.{DEVICEID}\_ambient\_sensor\_raw     | sensor        | 环境传感器（原始值） |

## 服务

### midea_ac_lan.set_attribute

[![Service](https://my.home-assistant.io/badges/developer_call_service.svg)](https://my.home-assistant.io/redirect/developer_call_service/?service=midea_ac_lan.set_attribute)

设置设备属性。服务数据：

| 名称      | 描述                                        |
| --------- | ------------------------------------------- |
| device_id | 设备编号（Device ID）                       |
| attribute | "mode"<br/>"target_temperature"<br/>"turbo" |
| value     | 属性值                                      |

示例：

```yaml
service: midea_ac_lan.set_attribute
data:
  device_id: XXXXXXXXXXXX
  attribute: mode
  value: beer
```
