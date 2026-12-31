# 滚筒洗衣机

## 东芝 DB24

厂商代码 `0008`，型号 `0000000C` 或子类型 `9216`。仅支持读取状态。进度可区分洗涤、漂洗、脱水、烘干和柔护，剩余时间单位为秒。可选二进制传感器包括门打开、重新计算剩余时间、需要清洁排水过滤器、筒内有水和超载。局域网认证失败时，请打开设备电源并在发现设备后勾选云端控制。

[T_0008_DB_24.lua](https://github.com/wuwentao/midea-lua/blob/main/lua/0xDB/T_0008_DB_24.lua)

## 查找设备支持的功能

厂商为 `0008` 的 DB24 满足上文任一型号或子类型条件即可。其他设备请同时核对设备上报的**型号代码（或 SN8）和子类型**。请使用集成在 `manifest.json` 中指定的 `midea-lan` 版本，协议库会自动匹配。请保留设备的真实信息，套用其他型号可能发出错误指令。

| 协议        | 型号代码 / SN8 | 子类型  | 产品型号          | 支持的控制                                                           |
| ----------- | -------------- | ------- | ----------------- | -------------------------------------------------------------------- |
| DB24        | `0000000C`     | `9216`  | Toshiba           | 只读                                                                 |
| [v33](#v33) | `38131140`     | `13145` | —                 | 电源、启动／暂停、30 个程序、参数调节、预约完成时间                  |
| [v41](#v41) | `38132386`     | `0`     | MF201W110WB/GK-01 | 只读                                                                 |
| [v41](#v41) | `38123703`     | `16695` | MF200D80WB/T-A1   | 只读                                                                 |
| [v41](#v41) | `38131780`     | `13914` | MD10L7PRO         | 只读                                                                 |
| [v41](#v41) | `38124206`     | `0`     | MF200DWB          | 仅电源、启动／暂停                                                   |
| [v66](#v66) | `38130798`     | `12376` | TD100MS93ILZ      | 电源、启动／暂停、32 个常规程序、18 个空气洗子程序及各程序支持的参数 |
| 基础控制    | `38124205`     | `298`   | —                 | 仅电源、启动／暂停，不提供 v41 扩展状态                              |

**其他型号（legacy）** 可参考下方公共实体和服务。可读取的状态和可用的基础控制取决于设备。未列出的型号不会自动获得参数调节、预约或洗涤统计功能。

## 生成实体

### 默认实体

无默认实体

### 额外生成实体

在集成的“配置”中勾选所需实体。公共实体沿用原有 ID。只读机型也可能显示电源和启停开关，请先根据上表确认设备是否支持控制。 厂商为 `0008` 的洗衣机不显示电源和启停开关。

| EntityID                                      | 类型          | 描述                       | 适用范围       |
| --------------------------------------------- | ------------- | -------------------------- | -------------- |
| sensor.{DEVICEID}\_status                     | sensor        | 状态                       | 公共           |
| sensor.{DEVICEID}\_mode                       | sensor        | 模式                       | 公共           |
| sensor.{DEVICEID}\_progress                   | sensor        | 进度                       | 公共           |
| sensor.{DEVICEID}\_program                    | sensor        | 程序                       | 公共           |
| sensor.{DEVICEID}\_water_level                | sensor        | 水位                       | 公共           |
| sensor.{DEVICEID}\_temperature                | sensor        | 温度                       | 公共           |
| sensor.{DEVICEID}\_dehydration_speed          | sensor        | 脱水速度                   | 公共           |
| sensor.{DEVICEID}\_dehydration_time           | sensor        | 脱水时间档位               | 公共           |
| sensor.{DEVICEID}\_dehydration_time_value     | sensor        | 脱水时间值                 | 公共           |
| sensor.{DEVICEID}\_wash_time                  | sensor        | 洗涤时间档位               | 公共           |
| sensor.{DEVICEID}\_wash_time_value            | sensor        | 洗涤时间值                 | 公共           |
| sensor.{DEVICEID}\_time_remaining             | sensor        | 剩余时间（东芝用秒）       | 公共           |
| binary_sensor.{DEVICEID}\_door_open           | binary_sensor | 门已打开                   | DB24           |
| binary_sensor.{DEVICEID}\_remain_time_adjust  | binary_sensor | 正在重新计算剩余时间       | DB24           |
| binary_sensor.{DEVICEID}\_drain_filter_clean  | binary_sensor | 需要清洁排水过滤器         | DB24           |
| binary_sensor.{DEVICEID}\_tub_water_exist     | binary_sensor | 筒内有水                   | DB24           |
| binary_sensor.{DEVICEID}\_over_capacity       | binary_sensor | 超载                       | DB24           |
| sensor.{DEVICEID}\_detergent                  | sensor        | 洗涤剂                     | 公共           |
| sensor.{DEVICEID}\_softener                   | sensor        | 柔顺剂                     | 公共           |
| sensor.{DEVICEID}\_stains                     | sensor        | 污渍                       | 公共           |
| sensor.{DEVICEID}\_dirty_degree               | sensor        | 脏度                       | 公共           |
| switch.{DEVICEID}\_power                      | switch        | 电源开关                   | 见型号表       |
| switch.{DEVICEID}\_start                      | switch        | 启动暂停                   | 见型号表       |
| select.{DEVICEID}\_program_control            | select        | 洗衣程序                   | v33 / v66      |
| select.{DEVICEID}\_temperature_control        | select        | 水温                       | v33 / v66      |
| select.{DEVICEID}\_spin_speed_control         | select        | 转速                       | v33 / v66      |
| select.{DEVICEID}\_rinse_count                | select        | 漂洗次数                   | v33 / v66      |
| select.{DEVICEID}\_water_level_control        | select        | 水位                       | v33 / v66      |
| select.{DEVICEID}\_detergent_control          | select        | 洗衣液                     | v33 / v66      |
| select.{DEVICEID}\_fresh_air_time             | select        | 忘取无忧时长（小时）       | v66            |
| select.{DEVICEID}\_softener_control           | select        | 柔顺剂                     | v66            |
| select.{DEVICEID}\_drying_control             | select        | 烘干设置                   | v66            |
| select.{DEVICEID}\_stain_control              | select        | 污渍类型                   | v66            |
| select.{DEVICEID}\_wash_time_control          | select        | 洗涤时间（分钟）           | v33 / v66      |
| select.{DEVICEID}\_spin_time_control          | select        | 脱水时间（分钟）           | v33 / v66      |
| switch.{DEVICEID}\_forget_free                | switch        | 忘取无忧                   | v33 / v66      |
| time.{DEVICEID}\_appointment_finish           | time          | 预约完成时间（设置即预约） | v33            |
| button.{DEVICEID}\_cancel_appointment         | button        | 取消预约                   | v33            |
| binary_sensor.{DEVICEID}\_appointment         | binary_sensor | 已预约                     | v33            |
| sensor.{DEVICEID}\_dryer                      | sensor        | 烘干等级                   | v41 / v66      |
| sensor.{DEVICEID}\_soak_count                 | sensor        | 浸泡次数                   | v41 / v66      |
| sensor.{DEVICEID}\_appointment_time           | sensor        | 预约时间                   | v41 / v66      |
| sensor.{DEVICEID}\_error_code                 | sensor        | 故障代码                   | v41、v66、DB24 |
| sensor.{DEVICEID}\_water_consumption          | sensor        | 上次用水量（原始值）       | v41            |
| sensor.{DEVICEID}\_power_consumption          | sensor        | 上次耗电量（原始值）       | v41            |
| sensor.{DEVICEID}\_wash_count                 | sensor        | 洗涤次数                   | v41            |
| binary_sensor.{DEVICEID}\_speedy              | binary_sensor | 快洗                       | v41            |
| binary_sensor.{DEVICEID}\_lock                | binary_sensor | 童锁                       | v41 / v66      |
| binary_sensor.{DEVICEID}\_beforehand_wash     | binary_sensor | 预洗                       | v41            |
| binary_sensor.{DEVICEID}\_steam_wash          | binary_sensor | 蒸汽洗                     | v41            |
| binary_sensor.{DEVICEID}\_add_rinse           | binary_sensor | 加漂洗                     | v41            |
| binary_sensor.{DEVICEID}\_wind_dispel         | binary_sensor | 风除味                     | v41            |
| binary_sensor.{DEVICEID}\_remote_control_flag | binary_sensor | 远程控制                   | v41            |

## 服务

### midea_ac_lan.set_attribute

[![Service](https://my.home-assistant.io/badges/developer_call_service.svg)](https://my.home-assistant.io/redirect/developer_call_service/?service=midea_ac_lan.set_attribute)

使用以下字段设置设备支持的属性。

| 名称      | 描述                  |
| --------- | --------------------- |
| device_id | 设备编号（Device ID） |
| attribute | 下表列出的可写属性    |
| value     | 下表中该属性的值      |

| 可写属性              | 可用值                                                                         | 适用范围  |
| --------------------- | ------------------------------------------------------------------------------ | --------- |
| `power`, `start`      | `true` 或 `false`                                                              | 见型号表  |
| `appointment_finish`  | 带时区的 ISO 完成日期时间，精确到分钟，须在未来 24 小时内。保存即预约。        | v33       |
| `program_control`     | 程序选择实体当前 `options` 中的程序选项键                                      | v33 / v66 |
| `temperature_control` | `"cold"`、`"20"`、`"30"`、`"40"`、`"60"`、`"95"`                               | v33 / v66 |
| `spin_speed_control`  | `"0"`、`"400"`、`"600"`、`"800"`、`"1000"`、`"1200"`、`"1400"`                 | v33 / v66 |
| `rinse_count`         | `"1"`、`"2"`、`"3"`、`"4"`                                                     | v33 / v66 |
| `water_level_control` | `"auto"`、`"l1"`、`"l2"`、`"l3"`、`"l4"`                                       | v33 / v66 |
| `detergent_control`   | `"smart"`、`"off"`、`"l1"`、`"l2"`、`"l3"`、`"l4"`                             | v33 / v66 |
| `fresh_air_time`      | `"2"`、`"4"`、`"6"`、`"8"`                                                     | v66       |
| `softener_control`    | `"smart"`、`"off"`、`"l1"`、`"l2"`、`"l3"`、`"l4"`                             | v66       |
| `drying_control`      | `"off"`、`"auto_low"`、`"auto_high"`、`"30"`、`"60"`、`"90"`、`"120"`、`"180"` | v66       |
| `stain_control`       | 当前程序支持的污渍选项键，见下方 v66 污渍列表                                  | v66       |
| `wash_time_control`   | 选择实体当前 `options` 中的实际分钟数，使用字符串                              | v33 / v66 |
| `spin_time_control`   | 选择实体当前 `options` 中的实际分钟数，使用字符串                              | v33 / v66 |
| `forget_free`         | `true` 或 `false`                                                              | v33 / v66 |

选择参数时使用选项键，不使用界面翻译后的名称，并且只能选择对应实体当前提供的选项。例如 `wash_time_control: "45"` 表示实际洗涤 45 分钟，不是写入请求码 45。服务写入与实体有相同的型号、SDK、程序和状态限制。

示例

```yaml
service: midea_ac_lan.set_attribute
data:
  device_id: XXXXXXXXXXXX
  attribute: power
  value: true
```

## 各协议支持的功能

### v33

- **程序与参数**：可选 30 个程序，包括深度筒自洁、瑜伽服和速干衣。开机待机时可调节水温、转速、漂洗次数、水位、洗衣液用量、洗涤时间和脱水时间。修改参数不会启动洗衣。运行、预约、故障及维修模式下不可调节普通参数。
- **洗涤和脱水时间**：按实际分钟数选择。例如混合洗使用冷水时可选 42／45／50／55／60 分钟，30℃ 时可选 11／14／19／24／29 分钟。协议库将脱水 8／9／10／11／12 分钟分别映射为请求码 3／4／0／1／2，洗衣液智能和 L4 的编码分别为 4 和 5。
- **忘取无忧**：V2 新风开关会保留当前设置，包括自定义洗涤和脱水时间。这些控件通过局域网操作，显示以设备实际回报为准。

#### 预约完成时间

在集成配置中启用 `appointment_finish` 时间实体、`cancel_appointment` 按钮和 `appointment` 二进制传感器。开机待机后，使用 `time.set_value` 选择完成钟点，步长 1 分钟；已经过去的钟点按明天计算，范围为未来 24 小时。时间实体通过一条完整指令设置预约，不能拆成小时／分钟两次写入。

**设置完成时间即登记未来自动洗涤／烘干。** 协议等待分钟数为“目标完成时间－当前时间－当前程序预计时长”。过早的目标、零等待、缺少程序时长和运行中的机器均拒绝设置。预计时长取设备回报，实际完成时刻仍受机器调整影响。

用 `button.press` 按下取消预约，会同时暂停、清除预约标志和等待分钟数，保留其他程序参数；以真实回报确认取消，不乐观显示成功。预约等待时普通参数不可编辑，预约时间和取消入口仍可用。`binary_sensor.*_appointment` 单独显示真实预约标志。

夏令时结束时，重复钟点选择未来 24 小时内最早的有效时刻，包括当前重复小时的第二次出现；夏令时开始跳过的钟点会拒绝设置。若下次有效钟点超过 24 小时，也会拒绝设置。

### v41

- **状态读取**：四款设备均支持烘干等级、浸泡次数、预约时间、故障代码，以及快洗、童锁、预洗、蒸汽洗、加漂洗、风除味（`wind_dispel`）和远程控制状态。协议库也会解析程序名称和温度，详见 [PR #273](https://github.com/wuwentao/midea-lan/pull/273) 和 [PR #274](https://github.com/wuwentao/midea-lan/pull/274)。
- **洗涤统计**：首次洗涤结束前即可勾选上次用水量、上次耗电量和洗涤次数。传感器会恢复上次保存的值；没有历史值时，在首次收到洗涤结束报告前显示为未知。`T_0000_DB_41.lua` 未定义用水量和耗电量的单位，因此显示原始计数。洗涤次数由官方 App 插件解析。
- **控制限制**：仅 MF200DWB 支持电源和启动／暂停（[PR #404](https://github.com/wuwentao/midea-lan/pull/404)）。其余三款只读。四款均不支持参数调节、忘取无忧或预约控制。

### v66

- **程序选择**：美的美居协议 `T_0000_DB_12376_2023092001.lua` 支持 32 个常规程序和 18 个空气洗子程序。选择空气洗时，协议库同时发送程序号和子程序号。切换程序可能重置其他设置，请等待设备确认后再调节参数或启动洗衣。
- **状态读取**：支持烘干等级、浸泡次数、预约时间、故障代码和童锁。可读取预约时间，但不支持设置或取消预约，也不提供 v41 的三项洗涤统计。
- **待机控制**：开机正常待机时，可调节水温、转速、漂洗次数、水位、洗衣液用量、洗涤时间、脱水时间和忘取无忧。调节后仍保持待机。下列四个额外选择实体可提前勾选，当前程序上报对应值并提供可选项后才可操作。

| 实体后缀           | 可选值                                                   |
| ------------------ | -------------------------------------------------------- |
| `fresh_air_time`   | 开启忘取无忧后可选 2、4、6、8 小时                       |
| `softener_control` | 智能、关闭、L1 至 L4                                     |
| `drying_control`   | 关闭、低温自动、高温自动或定时 30、60、90、120、180 分钟 |
| `stain_control`    | 净渍洗提供 30 种污渍，部分程序提供关闭和 3 种污渍        |

按当前程序的 `options` 选择 `stain_control` 的值。可用的选项键包括 `off`、`sauce`、`makeup`、`fruit`、`milk`、`tea`、`wine`、`grass`、`mud`、`blood`、`coffee`、`sweat`、`oil`、`ketchup`、`marker`、`dragon_fruit`、`bean_paste`、`pastel`、`egg`、`curry`、`strawberry`、`hot_pot`、`chili`、`watermelon`、`carrot`、`iodine`、`cola`、`vinegar`、`milk_tea`、`urine`、`baby_food`。

选择污渍后，水温和洗涤时间会锁定。漂洗次数和烘干设置共用一个协议字节，仍可分别调节。可选时间取决于当前程序和水温。
