# 电热水器

## 特性

- 支持温度设定
- 支持杀菌(sterilization)和 Memo U(记忆模式)开关

## 自定义

- 设置设备控制协议 (默认为"auto").
  美的使用了两种不同的协议来控制电热水器，"旧协议" 或 "新协议".
  如果你无法控制你的热水器，可以尝试改变此项的值试试看。
  可选值包括true,false,"auto"

```json
{ "old_protocol": true }
```

- 设置热水器温度基数为整度还是半度 (false 为整度 true 为半度, 默认为 false)

  如果你的热水器显示的温度为实际温度的两倍，请将该值设为true。

```json
{ "precision_halves": true }
```

- 设置温度调整步长(默认为1).

```json
{ "temperature_step": 0.5 }
```

- 设置加热功率倍率(默认为1).

  部分电热水器型号上报的是额定加热功率，可能与实际测量功耗不一致。可以使用 `heating_power_multiplier` 校准 `sensor.{DEVICEID}_heating_power` 的数值；未配置时保持默认行为不变。

  例如，如果设备上报 `2000 W`，但实际测量功耗为 `1500 W`，可以使用 `0.75` 作为倍率：

```json
{ "heating_power_multiplier": 0.75 }
```

- 为型号 `510003BJ`、子类型 `255` 报告的固件状态问题提供 workaround。
  启用后，设备从关闭切换到开启时，会发送与插件一致的开机命令，将目标温度调整一个步长后再恢复原值。默认关闭，且只对该型号/子类型的新协议实际开机生效；其他 E2 设备及重复开机不会触发。
  SmartHome 插件将此型号映射到 `ed3` 配置，温度范围为 30--75 °C，步长为 1 °C。

```json
{ "old_protocol": false, "power_on_temperature_refresh": true }
```

这是针对 [midea_ac_lan issue 1292](https://github.com/wuwentao/midea_ac_lan/issues/1292) 的可选 workaround。
SmartHome 官方插件本身没有实现自动刷新；仅在设备出现该问题时启用。

## 生成实体

### 默认生成实体

| 实体ID                                | 类型         | 描述       |
| ------------------------------------- | ------------ | ---------- |
| water_heater.{DEVICEID}\_water_heater | water_heater | 热水器实体 |

### 额外生成实体

| EntityID                                  | 类型          | 名称                | 描述     |
| ----------------------------------------- | ------------- | ------------------- | -------- |
| binary_sensor.{DEVICEID}\_heating         | binary_sensor | Heating             | 加热     |
| binary_sensor.{DEVICEID}\_heat_insulating | binary_sensor | Heat Insulating     | 保温     |
| binary_sensor.{DEVICEID}\_protection      | binary_sensor | Protection          | 安全防护 |
| sensor.{DEVICEID}\_heating_power          | sensor        | Heating Power       | 加热功率 |
| sensor.{DEVICEID}\_current_temperature    | sensor        | Current Temperature | 当前温度 |
| sensor.{DEVICEID}\_top_temp               | sensor        | Top Temperature     | 顶部温度 |
| switch.{DEVICEID}\_auto_cut_out           | switch        | Auto Cut-out        | 出水断电 |
| switch.{DEVICEID}\_memory                 | switch        | Memo U              | 记忆模式 |
| switch.{DEVICEID}\_power                  | switch        | Power               | 电源开关 |
| switch.{DEVICEID}\_sterilization          | switch        | Sterilization       | 杀菌     |
| switch.{DEVICEID}\_variable_heating       | switch        | Variable Heating    | 变频加热 |
| switch.{DEVICEID}\_whole_tank_heating     | switch        | Whole Tank Heating  | 全胆速热 |

## 服务

### midea_ac_lan.set_attribute

[![Service](https://my.home-assistant.io/badges/developer_call_service.svg)](https://my.home-assistant.io/redirect/developer_call_service/?service=midea_ac_lan.set_attribute)

设置设备属性, 服务数据:

| 名称      | 描述                                                                         |
| --------- | ---------------------------------------------------------------------------- |
| device_id | 设备的编号(Device ID)                                                        |
| attribute | "auto_cut_out"<br />"power"<br />"variable_heating"<br/>"whole_tank_heating" |
| value     | true 或 false                                                                |

示例

```yaml
service: midea_ac_lan.set_attribute
data:
  device_id: XXXXXXXXXXXX
  attribute: variable_heating
  value: true
```
