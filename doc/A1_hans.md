# 家用空调

## 特性

- 支持运行模式
- 支持风扇模式设定
- 支持摆风
- 支持湿度设定

## 自定义

可以在 Home Assistant 的 **设置** -> **设备与服务** -> **Midea AC Lan** -> **配置** -> **Customize** 中，为除湿机提供格式正确的 JSON 配置。

### 湿度步进

**humidity_step** 用于设置仅接受特定目标湿度步进的机型。默认值为 1%。对于使用 5% 步进的除湿机，请配置：

```json
{ "humidity_step": 5 }
```

步进设为 5 时，发出的目标湿度会舍入到最近的有效值，例如 53% 变为 55%，52% 变为 50%。只有在设备接受 5% 目标湿度值时才应启用此选项。[issue #570](https://github.com/wuwentao/midea_ac_lan/issues/570) 中的 Midea Cube 35 除湿机已确认支持此配置。

## 生成实体

### 默认生成实体

| 实体ID                            | 类型       | 描述       |
| --------------------------------- | ---------- | ---------- |
| humidifier.{DEVICEID}\_humidifier | humidifier | 加湿器实体 |

### 额外生成实体

压缩机运行状态和蒸发器温度仅适用于协议配置支持第一组遥测查询的型号。

| EntityID                                  | 类型          | 名称                   | 描述             |
| ----------------------------------------- | ------------- | ---------------------- | ---------------- |
| sensor.{DEVICEID}\_tank_full              | binary_sensor | Tank Full              | 水箱已达设置水位 |
| binary_sensor.{DEVICEID}\_compressor      | binary_sensor | Compressor Running     | 压缩机运行状态   |
| sensor.{DEVICEID}\_tank                   | sensor        | Tank                   | 水箱水位         |
| sensor.{DEVICEID}\_current_humidity       | sensor        | Current Humidity       | 当前湿度         |
| sensor.{DEVICEID}\_current_temperature    | sensor        | Current Temperature    | 当前温度         |
| sensor.{DEVICEID}\_evaporator_temperature | sensor        | Evaporator Temperature | 蒸发器温度       |
| lock.{DEVICEID}\_child_lock               | lock          | Child Lock             | 童锁             |
| switch.{DEVICEID}\_anion                  | switch        | Anion                  | 负离子开关       |
| switch.{DEVICEID}\_prompt_tone            | switch        | Prompt Tone            | 提示音           |
| switch.{DEVICEID}\_power                  | switch        | Power                  | 电源开关         |
| switch.{DEVICEID}\_swing                  | switch        | Swing                  | 摆风开关         |
| switch.{DEVICEID}\_pump                   | switch        | Water Pump             | 水泵开关         |
| select.{DEVICEID}\_fan_speed              | select        | Fan Speed              | 风速设定         |
| select.{DEVICEID}\_water_level_set        | select        | Water Level Setting    | 水位设定         |
| button.{DEVICEID}\_filter_reset           | button        | Reset Filter Reminder  | 重置滤网清洁提醒 |

> **注意：** 设备不会上报提示音（蜂鸣器）设置，该设置由集成在本地保存，并随每条控制指令一起发送。仅在已启用可选的提示音开关时，Home Assistant 重启或集成重新加载后才会恢复最后的 on/off 状态；如果保存的实体状态为 unavailable 或其他非 on/off 状态，则使用恢复数据中的布尔 `is_on` 偏好作为备用值；其他保存数据不会恢复。

## 服务

### midea_ac_lan.set_attribute

[![Service](https://my.home-assistant.io/badges/developer_call_service.svg)](https://my.home-assistant.io/redirect/developer_call_service/?service=midea_ac_lan.set_attribute)

设置设备属性, 服务数据:

| 名称      | 描述                                                                          |
| --------- | ----------------------------------------------------------------------------- |
| device_id | 设备的编号(Device ID)                                                         |
| attribute | "child_lock"<br/>"anion"<br/>"prompt_tone"<br/>"power"<br/>"swing"<br/>"pump" |
| value     | true 或 false                                                                 |

| 名称      | 描述                                                            |
| --------- | --------------------------------------------------------------- |
| device_id | 设备的编号(Device ID)                                           |
| attribute | "fan_speed"                                                     |
| value     | "Lowest"<br/>"Low"<br/>"Medium"<br/>"High"<br/>"Auto"<br/>"Off" |

| 名称      | 描述                             |
| --------- | -------------------------------- |
| device_id | 设备的编号(Device ID)            |
| attribute | "water_level_set"                |
| value     | "25"<br/>"50"<br/>"75"<br/>"100" |

示例

```yaml
service: midea_ac_lan.set_attribute
data:
  device_id: XXXXXXXXXXXX
  attribute: prompt_tone
  value: true
```

```yaml
service: midea_ac_lan.set_attribute
data:
  device_id: XXXXXXXXXXXX
  attribute: fan_speed
  value: Medium
```
