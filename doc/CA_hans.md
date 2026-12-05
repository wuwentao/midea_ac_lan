# 冰箱

## 生成实体

### 默认实体

无默认实体

### 额外生成实体

| EntityID                                             | 类型          | 名称                                | 描述             |
| ---------------------------------------------------- | ------------- | ----------------------------------- | ---------------- |
| binary_sensor.{DEVICEID}\_bar_door                   | binary_sensor | Bar Door                            | 吧台门状态       |
| binary_sensor.{DEVICEID}\_bar_door_overtime          | binary_sensor | Bar Door Overtime                   | 吧台门超时       |
| binary_sensor.{DEVICEID}\_flex_zone_door             | binary_sensor | Flex-zone Door                      | 变温区门状态     |
| binary_sensor.{DEVICEID}\_flex_zone_door_overtime    | binary_sensor | Flex-zone Door Overtime             | 变温区门超时     |
| binary_sensor.{DEVICEID}\_freezer_door               | binary_sensor | Freezer Door                        | 冷冻室门状态     |
| binary_sensor.{DEVICEID}\_freezer_door_overtime      | binary_sensor | Freezer Door Overtime               | 冷冻室门超时     |
| binary_sensor.{DEVICEID}\_refrigerator_door          | binary_sensor | Refrigerator Door                   | 冷藏室门状态     |
| binary_sensor.{DEVICEID}\_refrigerator_door_overtime | binary_sensor | Refrigerator Door Overtime          | 冷藏室门超时     |
| binary_sensor.{DEVICEID}\_microcrystal_fresh         | binary_sensor | Microcrystal Fresh                  | 微晶一周鲜       |
| binary_sensor.{DEVICEID}\_electronic_smell           | binary_sensor | Deodorizing sterilizing             | 净味除菌         |
| sensor.{DEVICEID}\_flex_zone_actual_temp             | sensor        | Flex-zone Actual Temperature        | 变温区实际温度   |
| sensor.{DEVICEID}\_flex_zone_setting_temp            | sensor        | Flex-zone Setting Temperature       | 变温区设置温度   |
| sensor.{DEVICEID}\_freezer_actual_temp               | sensor        | Freezer Actual Temperature          | 冷冻室实际温度   |
| sensor.{DEVICEID}\_freezer_setting_temp              | sensor        | Freezer Setting Temperature         | 冷冻室设置温度   |
| sensor.{DEVICEID}\_energy_consumption                | sensor        | Energy Consumption                  | 能耗             |
| sensor.{DEVICEID}\_refrigerator_actual_temp          | sensor        | Refrigerator Actual Temperature     | 冷藏室实际温度   |
| sensor.{DEVICEID}\_refrigerator_setting_temp         | sensor        | Refrigerator setting Temperature    | 冷藏室设置温度   |
| sensor.{DEVICEID}\_right_flex_zone_actual_temp       | sensor        | Right Flex-zone Actual Temperature  | 右变温区实际温度 |
| sensor.{DEVICEID}\_right_flex_zone_setting_temp      | sensor        | Right Flex-zone Setting Temperature | 右变温区设置温度 |
| sensor.{DEVICEID}\_humidity                          | sensor        | Humidity                            | 湿度             |
| sensor.{DEVICEID}\_variable_mode                     | sensor        | Variable Mode                       | 变温区模式       |
| switch.{DEVICEID}\_storage_mode                      | switch        | Fast Cool                           | 快速冷藏         |
| switch.{DEVICEID}\_freezing_mode                     | switch        | Fast Freeze                         | 快速冷冻         |
| switch.{DEVICEID}\_holiday_mode                      | switch        | Holiday Mode                        | 假日模式         |

### 美的冰箱模式

标准美的 CA 冰箱可在额外开关选项中启用“快速冷藏”、“快速冷冻”和“假日模式”。
现有美的 `0000` CA Lua 版本均在相同的 X00 mode byte 中定义这三个模式；写入时，
库会保留设备实际上报的完整 X00 body 长度。东芝 `0008` CA 冰箱使用不同协议，
仍保持只读。

型号 `310Z999Z`、subtype `56` 已完成三个模式的实体机 ON/OFF 验证。其他标准
美的 CA 型号已有协议依据，但在正式依赖这些控制前仍建议完成实体机测试。表中
canonical entity key 可保持 unique ID 稳定；预览版本使用过的旧选项名会自动识别。

### 310A2111 变温区模式

`midea-lan` 库对型号 `310A2111`、subtype `56` 根据设备上报的
变温区**设置**温度推导 App 模式：6°C 为母婴（`baby`），2°C 为珍品
（`treasure`），0°C 为零度（`zero`）。其他温度、缺失值和非数值均显示未知。
该功能只读，不发送控制命令；其他冰箱型号和 subtype 保留原有模式行为。

在集成的额外传感器选项中启用“变温区模式”。实体 ID 仍为
`sensor.{DEVICEID}_variable_mode`。

HA 只通过翻译文件展示库返回的模式键，不处理型号或温度映射。
当前固定依赖 `midea-lan==2026.10.0` 已包含 310A2111 映射，集成提供的
所有语言文件也都包含全部变温区模式键的标签。

## 服务

无服务
