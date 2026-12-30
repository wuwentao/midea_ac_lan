# 滚筒洗衣机

## 生成实体

### 默认实体

无默认实体

### 额外生成实体

| EntityID                                      | 类型          | 描述                       |
| --------------------------------------------- | ------------- | -------------------------- |
| sensor.{DEVICEID}\_status                     | sensor        | 状态                       |
| sensor.{DEVICEID}\_mode                       | sensor        | 模式                       |
| sensor.{DEVICEID}\_progress                   | sensor        | 进度                       |
| sensor.{DEVICEID}\_program                    | sensor        | 程序                       |
| sensor.{DEVICEID}\_water_level                | sensor        | 水位                       |
| sensor.{DEVICEID}\_temperature                | sensor        | 温度                       |
| sensor.{DEVICEID}\_dehydration_speed          | sensor        | 脱水速度                   |
| sensor.{DEVICEID}\_dehydration_time           | sensor        | 脱水时间档位               |
| sensor.{DEVICEID}\_dehydration_time_value     | sensor        | 脱水时间值                 |
| sensor.{DEVICEID}\_wash_time                  | sensor        | 洗涤时间档位               |
| sensor.{DEVICEID}\_wash_time_value            | sensor        | 洗涤时间值                 |
| sensor.{DEVICEID}\_time_remaining             | sensor        | 剩余时间                   |
| sensor.{DEVICEID}\_detergent                  | sensor        | 洗涤剂                     |
| sensor.{DEVICEID}\_softener                   | sensor        | 柔顺剂                     |
| sensor.{DEVICEID}\_stains                     | sensor        | 污渍                       |
| sensor.{DEVICEID}\_dirty_degree               | sensor        | 脏度                       |
| switch.{DEVICEID}\_power                      | switch        | 电源开关                   |
| switch.{DEVICEID}\_start                      | switch        | 启动暂停                   |
| select.{DEVICEID}\_program_control            | select        | 洗衣程序                   |
| select.{DEVICEID}\_temperature_control        | select        | 水温                       |
| select.{DEVICEID}\_spin_speed_control         | select        | 转速                       |
| select.{DEVICEID}\_rinse_count                | select        | 漂洗次数                   |
| select.{DEVICEID}\_water_level_control        | select        | 水位                       |
| select.{DEVICEID}\_detergent_control          | select        | 洗衣液                     |
| select.{DEVICEID}\_fresh_air_time             | select        | 忘取无忧时长（小时）       |
| select.{DEVICEID}\_softener_control           | select        | 柔顺剂                     |
| select.{DEVICEID}\_drying_control             | select        | 烘干设置                   |
| select.{DEVICEID}\_stain_control              | select        | 污渍类型                   |
| select.{DEVICEID}\_wash_time_control          | select        | 洗涤时间（分钟）           |
| select.{DEVICEID}\_spin_time_control          | select        | 脱水时间（分钟）           |
| switch.{DEVICEID}\_forget_free                | switch        | 忘取无忧                   |
| time.{DEVICEID}\_appointment_finish           | time          | 预约完成时间（设置即预约） |
| button.{DEVICEID}\_cancel_appointment         | button        | 取消预约                   |
| binary_sensor.{DEVICEID}\_appointment         | binary_sensor | 已预约                     |
| sensor.{DEVICEID}\_dryer                      | sensor        | 烘干等级（v41/v66）        |
| sensor.{DEVICEID}\_soak_count                 | sensor        | 浸泡次数（v41/v66）        |
| sensor.{DEVICEID}\_appointment_time           | sensor        | 预约时间（v41/v66）        |
| sensor.{DEVICEID}\_error_code                 | sensor        | 故障代码（v41/v66）        |
| sensor.{DEVICEID}\_water_consumption          | sensor        | 上次用水量（v41，原始值）  |
| sensor.{DEVICEID}\_power_consumption          | sensor        | 上次耗电量（v41，原始值）  |
| sensor.{DEVICEID}\_wash_count                 | sensor        | 洗涤次数（v41）            |
| binary_sensor.{DEVICEID}\_speedy              | binary_sensor | 快洗（v41）                |
| binary_sensor.{DEVICEID}\_lock                | binary_sensor | 童锁（v41/v66）            |
| binary_sensor.{DEVICEID}\_beforehand_wash     | binary_sensor | 预洗（v41）                |
| binary_sensor.{DEVICEID}\_steam_wash          | binary_sensor | 蒸汽洗（v41）              |
| binary_sensor.{DEVICEID}\_add_rinse           | binary_sensor | 加漂洗（v41）              |
| binary_sensor.{DEVICEID}\_wind_dispel         | binary_sensor | 风除味（v41）              |
| binary_sensor.{DEVICEID}\_remote_control_flag | binary_sensor | 远程控制（v41）            |

参数实体需要已验证的型号／子类型和支持该功能的 SDK。可用性还取决于当前程序和设备状态，详见下方已验证型号的参数控制说明。

## 服务

### midea_ac_lan.set_attribute

[![Service](https://my.home-assistant.io/badges/developer_call_service.svg)](https://my.home-assistant.io/redirect/developer_call_service/?service=midea_ac_lan.set_attribute)

设置设备属性, 服务数据:

| 名称      | 描述                  |
| --------- | --------------------- |
| device_id | 设备的编号(Device ID) |
| attribute | 下表列出的可写属性    |
| value     | 下表中该属性的值      |

| 可写属性              | 可用值                                                                              |
| --------------------- | ----------------------------------------------------------------------------------- |
| `power`, `start`      | `true` 或 `false`                                                                   |
| `appointment_finish`  | 带时区的 ISO 完成日期时间（分钟精度），必须在未来 24 小时内；保存会登记未来自动运行 |
| `program_control`     | 程序选择实体当前 `options` 中的程序选项键                                           |
| `temperature_control` | `"cold"`、`"20"`、`"30"`、`"40"`、`"60"`、`"95"`                                    |
| `spin_speed_control`  | `"0"`、`"400"`、`"600"`、`"800"`、`"1000"`、`"1200"`、`"1400"`                      |
| `rinse_count`         | `"1"`、`"2"`、`"3"`、`"4"`                                                          |
| `water_level_control` | `"auto"`、`"l1"`、`"l2"`、`"l3"`、`"l4"`                                            |
| `detergent_control`   | `"smart"`、`"off"`、`"l1"`、`"l2"`、`"l3"`、`"l4"`                                  |
| `fresh_air_time`      | `"2"`、`"4"`、`"6"`、`"8"`                                                          |
| `softener_control`    | `"smart"`、`"off"`、`"l1"`、`"l2"`、`"l3"`、`"l4"`                                  |
| `drying_control`      | `"off"`、`"auto_low"`、`"auto_high"`、`"30"`、`"60"`、`"90"`、`"120"`、`"180"`      |
| `stain_control`       | 当前程序支持的污渍选项键，见下方 TD100MS93ILZ 列表                                  |
| `wash_time_control`   | 选择实体当前 `options` 中的实际分钟数，使用字符串                                   |
| `spin_time_control`   | 选择实体当前 `options` 中的实际分钟数，使用字符串                                   |
| `forget_free`         | `true` 或 `false`                                                                   |

选择参数时使用选项键，不使用界面翻译后的名称，并且只能选择对应实体当前提供的选项。例如 `wash_time_control: "45"` 表示实际洗涤 45 分钟，不是写入请求码 45。服务写入与实体有相同的型号、SDK、程序和状态限制。

示例

```yaml
service: midea_ac_lan.set_attribute
data:
  device_id: XXXXXXXXXXXX
  attribute: power
  value: true
```

## 已验证型号的参数控制：38131140 / 子类型 13145

在集成“配置”中启用程序、水温、转速、漂洗次数、水位、洗衣液、洗涤时间和脱水时间选择实体，以及“忘取无忧”开关。只有协议库识别到这个型号和子类型组合时，才提供这些控件；原有传感器、电源和启停实体 ID 保持不变。

程序菜单含本机确认的 30 个程序，包括深度筒自洁、瑜伽服和速干衣。开机并保持待机后调整参数；运行、预约、故障及维修模式不能修改。调整参数不会启动洗衣。

时间控件以实际分钟显示，选项根据当前实际时间和请求等级更新。例如混合洗冷水时为 42／45／50／55／60 分钟，30℃时为 11／14／19／24／29。脱水 8／9／10／11／12 分钟对应请求码 3／4／0／1／2，不能直接写分钟数。洗衣液智能和 L4 分别为 4 和 5。缺失或不支持的参数保持不可用，不补成默认值。

忘取无忧使用该型号 V2 新风开关，保留当前完整程序设置，包括自定义洗涤／脱水时间。显示以真实机器回报为准；这些参数控制无需云端连接。

旧版本协议库会安全跳过这些控件。

## 预约完成时间

在集成配置中启用 `appointment_finish` 时间实体、`cancel_appointment` 按钮和 `appointment` 二进制传感器。适用于上述已验证型号／子类型，并需配套协议库。开机待机后，使用 `time.set_value` 选择完成钟点，步长 1 分钟；已经过去的钟点按明天计算，范围为未来 24 小时。时间实体通过一条完整指令设置预约，不能拆成小时／分钟两次写入。

**设置完成时间即登记未来自动洗涤／烘干。** 协议等待分钟数为“目标完成时间－当前时间－当前程序预计时长”。过早的目标、零等待、缺少程序时长和运行中的机器均拒绝设置。预计时长取设备回报，实际完成时刻仍受机器调整影响。

用 `button.press` 按下取消预约，会同时暂停、清除预约标志和等待分钟数，保留其他程序参数；以真实回报确认取消，不乐观显示成功。预约等待时普通参数不可编辑，预约时间和取消入口仍可用。`binary_sensor.*_appointment` 单独显示真实预约标志。

夏令时结束时，重复钟点选择未来 24 小时内最早的有效时刻，包括当前重复小时的第二次出现；夏令时开始跳过的钟点会拒绝设置。若下次有效钟点超过 24 小时，也会拒绝设置。

## TD100MS93ILZ（38130798 / 子类型 12376）

美的美居协议 `T_0000_DB_12376_2023092001.lua` 的版本为 v66。仅当型号或 SN8 匹配 `38130798` 且子类型为 `12376` 时，才启用本机的待机参数控制。下文列出的三款只读 v41 设备仍不支持写入。

可在集成的“配置”中提前勾选四个新增的选择实体。只有洗衣机处于可编辑的待机状态，且当前程序已上报对应值并提供可选项时，才能操作。切换程序后，相关参数需等待新程序确认。TD100 支持查看烘干等级、浸泡次数、预约时间、故障代码和童锁状态，不提供上次用水量、上次耗电量和洗涤次数。

洗衣程序包含 32 个常规程序和 18 个空气洗子程序。空气洗使用程序号和子程序号在局域网内选程。换程序可能重置原有参数，建议等机器回报新程序后再调节。

可调参数包括水温、转速、漂洗次数、水位、洗衣液、洗涤时间、脱水时间和忘取无忧。部分程序还支持下列选择实体。

| 实体后缀           | 可选值                                                   |
| ------------------ | -------------------------------------------------------- |
| `fresh_air_time`   | 开启忘取无忧后可选 2、4、6、8 小时                       |
| `softener_control` | 智能、关闭、L1 至 L4                                     |
| `drying_control`   | 关闭、低温自动、高温自动或定时 30、60、90、120、180 分钟 |
| `stain_control`    | 净渍洗提供 30 种污渍，部分程序提供关闭和 3 种污渍        |

按当前程序的 `options` 选择 `stain_control` 的值。可用的选项键包括 `off`、`sauce`、`makeup`、`fruit`、`milk`、`tea`、`wine`、`grass`、`mud`、`blood`、`coffee`、`sweat`、`oil`、`ketchup`、`marker`、`dragon_fruit`、`bean_paste`、`pastel`、`egg`、`curry`、`strawberry`、`hot_pot`、`chili`、`watermelon`、`carrot`、`iodine`、`cola`、`vinegar`、`milk_tea`、`urine`、`baby_food`。

选项随机器回报变化。选定污渍后，水温和洗涤时间由机器设定。漂洗次数和烘干设置共用一个字节，可以独立调节。洗涤和脱水分钟数根据当前程序、温度和实际回报换算。

只有开机且正常待机时才允许调节。选程和调参均不会启动洗衣机。本型号未开放预约写入。

## 其他滚筒洗衣机型号

型号 `38132386 / subtype 0`（MF201W110WB/GK-01）使用独立的 v41 只读状态配置。协议库按型号或 SN8 识别它，解析其程序名称和温度编码，但不启用已验证 v33 型号的控制功能。

该配置不提供参数或预约能力，因此会跳过新增的选择实体、忘取无忧开关和预约实体。该配置的电源及启停写入也会被拒绝，现有电源／启停开关无法控制它。请保留真实型号和子类型，借用已验证型号可能发送错误指令。

型号 `38123703 / subtype 16695`（MF200D80WB/T-A1 洗烘一体机）使用同一个 v41 只读配置。

型号 `38131780 / subtype 13914`（MD10L7PRO 洗烘一体机）是第三个使用该配置的设备，支持由 [`midea-lan` PR #274](https://github.com/wuwentao/midea-lan/pull/274) 添加。

型号 `38124206 / subtype 0`（MF200DWB）也使用 v41 状态解析，保留电源和启动／暂停控制，详见 [`midea-lan` PR #404](https://github.com/wuwentao/midea-lan/pull/404)。

这四个 v41 型号都提供 `T_0000_DB_41.lua` 中的只读状态字段（上表标注“v41”）：烘干等级、浸泡次数、预约分钟数、故障代码，以及快洗、童锁、预洗、蒸汽洗、加漂洗、风除味（`wind_dispel`）和远程控制标志。这些字段由 [`midea-lan` PR #273](https://github.com/wuwentao/midea-lan/pull/273) 解析。洗涤结束报告另外提供上次用水量和耗电量的原始计数，Lua 文件未定义其单位；报告中还有洗涤次数（由官方 App 插件解析，Lua 文件未解析）。首次洗涤结束前即可在“配置”中启用这三个统计实体。若没有可恢复的历史值，首次收到洗涤结束报告前显示为未知。本集成固定的 `midea-lan` 版本是必要依赖；旧版本未定义这些属性，不支持这些实体。
