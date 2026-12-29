# 除湿机

## 特性

- 支持运行模式
- 支持风扇模式设定
- 支持摆风
- 支持湿度设定

## 自定义

可以在 Home Assistant 的 **设置** -> **设备与服务** -> **Midea AC Lan** -> **配置** -> **Customize** 中，为除湿机提供格式正确的 JSON 配置。

### 可用的设备自定义选项

除湿机支持 **speeds**、**modes** 和 **humidity_step** 三个自定义选项。**speeds** 和 **modes** 使用 JSON 字典格式，键是发送给除湿机的数据，值是在 Home Assistant 中显示的文本。

- **speeds**：设置特定除湿机支持的风速档位。如果未设置，默认使用以下风速档位：

  ```json
  {
    "speeds": {
      "1": "最低",
      "40": "低",
      "60": "中",
      "80": "高",
      "102": "自动",
      "127": "关闭"
    }
  }
  ```

- **modes**：设置特定除湿机支持的运行模式。如果未设置，默认使用以下模式：

  ```json
  {
    "modes": {
      "1": "手动",
      "2": "连续",
      "3": "自动",
      "4": "衣物烘干",
      "5": "鞋类烘干"
    }
  }
  ```

- **humidity_step**：设置仅接受特定目标湿度步进的机型所使用的目标湿度增量。默认值为 1%。对于使用 5% 步进的除湿机，请配置：

  ```json
  { "humidity_step": 5 }
  ```

  步进设为 5 时，发出的目标湿度会舍入到最近的有效值，例如 53% 变为 55%，52% 变为 50%。只有在设备接受 5% 目标湿度值时才应启用此选项。[issue #570](https://github.com/wuwentao/midea_ac_lan/issues/570) 中的 Midea Cube 35 除湿机已确认支持此配置。

### 自定义配置示例

以下是 Midea 50 品脱带内置水泵 Cube 除湿机（MAD50PS1QWT）的自定义配置。该配置截至 2025 年已在此设备上测试并确认可以正常工作，其他 Midea Cube 除湿机可能使用类似配置。

```json
{
  "speeds": { "40": "低", "80": "高" },
  "modes": { "1": "手动", "2": "连续", "4": "最大" }
}
```

如果此配置与您的 Midea Cube 除湿机不匹配，或者您使用的是需要自定义这些选项的其他除湿机：

1. 按照调试文档中的说明，为 HA 的 midea_ac_lan 和 midealan 自定义组件启用调试日志。
2. 使用 Midea 应用，在除湿机上切换相关设置的不同选项。
3. 查看 HA 日志，确定每个设置选项对应的正确键值。
4. 使用 Midea 应用中的选项 ID 作为对应值。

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
