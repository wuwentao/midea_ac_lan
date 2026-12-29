# 热泵空调Wi-Fi线控器

## 特性

- 支持目标温度设定
- 支持运行模式设定

## 自定义

- 设置温度调整步长(默认为0.5).

```json
{ "temperature_step": 1 }
```

## X09/X10 的固件差异

欢迎在 [C3 固件兼容性讨论区](https://github.com/wuwentao/midea_ac_lan/discussions/1349)
对比可正常使用的设备配置，反馈 `171H120F` 缺失的传感器数据，或分享 `17100007`
的局域网发现和连接结果。请注明线控器型号和各项固件版本，并附上调试日志文件（debug log file）。

部分 `171H120F` 线控器不会响应旧版 X09 杀菌查询或 X10 机组参数查询，即使设备认证和其他
C3 查询均正常。该现象已在大量不同的 OEM 品牌上复现。部分受影响的样本使用 2023 年的
HMI V49A 固件，而使用 2025 年 HMI V59A 固件的对比设备可以响应 X10。这些版本只是实测样本，
并非已经确认的兼容性分界线。

[官方 Lua 协议](https://github.com/wuwentao/midea-lua/blob/main/lua/0xC3/T_0000_C3_171H120F_2023062601.lua)
提供了更具体的诊断线索。其修改记录将 V50A 及以后的升级版 Wi-Fi 电控软件与 V49A 兼容路径区分
开；X01 解析器根据计算得到的 `bodyLength` 是否大于 24 来推导对 Wi-Fi 协议 V1.2-20230312 的
支持能力。受影响设备报告的 HMI 版本为 V49A，且返回以 `aa23` 开头的 X01 帧；Lua 计算出的
`bodyLength` 为 24，
因此选择旧协议路径。相同的 V49A 标记是一项有价值的关联信息，但 Lua 没有明确说明该值就是 HMI
版本，也没有说明 V49A 必然拒绝 X09/X10。另一台设备使用同样的 ODU V64 和相近的 IDU V14（受
影响设备为 V13）时可以响应 X10，这排除了 ODU V64 本身，但不能排除 IDU 的影响。因此这些现象
仍不能证明 V49A/V50A 是兼容性分界线。

如果其他查询正常而该现象反复出现，则更可能与较旧的线控器固件有关。在已复现的案例中，正常的
认证及其他查询回复排除了 Token/Key、配对和整体连接问题；设备没有返回可供 `midea_ac_lan` 解析
的 X09/X10 回复。集成会将无响应的查询标记为不支持，并在后续轮询中跳过。X01、X05 和 X07 仍
可能正常工作，设备主动上报的 X04 能耗通知也可能提供总耗电量、总制热量、室外温度、运行状态和
设定温度。压缩机频率、风机转速、进出水温度、流量、压力和瞬时功率等机组参数也可能通过设备主动
上报的 X05 UnitPara 通知获取。只有当线控器既不响应 X10，也不上报该 X05 通知时，这些数据才会
缺失。IDU 和 ODU 软件版本传感器只能通过 X10 获取，因此即使 X05 UnitPara 通知能提供上述运行
参数，这两个版本传感器仍可能没有数据。

如需确认设备是否受此限制影响：

1. 在有线控制器运行参数的第 9/9 页检查 HMI 软件版本。同时记录 IDU 和 ODU 版本，但对于此现象，
   HMI 版本是更有价值的对比依据。
2. 使用多次启动时生成的已脱敏调试日志，确认 X01 能收到响应，而 X09/X10 反复超时或出现在
   `unsupported_protocol` 中。记录 X01 帧的长度字节（第二个字节，例如 `aa23` 中的 `23`），
   但不要公开设备标识或凭据。受影响的旧协议样本使用 `aa23`；完整的扩展回复通常为 `aa25` 或
   更长。应将 `aa24` 视为异常或不完整回复，不要据此判断协议版本。

实测固件版本和查询响应请参阅 [171H120F 测试结果](https://github.com/wuwentao/midea_ac_lan/issues/1137#issuecomment-6881548809)
及 [HMI/X01 后续分析](https://github.com/wuwentao/midea_ac_lan/issues/1137#issuecomment-6911443917)。

## 生成实体

### 默认生成实体

| 实体ID                                | 类型         | 描述            |
| ------------------------------------- | ------------ | --------------- |
| climate.{DEVICEID}\_climate_zone1     | climate      | 区域1恒温器实体 |
| climate.{DEVICEID}\_climate_zone2     | climate      | 区域2恒温器实体 |
| water_heater.{DEVICEID}\_water_heater | water_heater | 热水器实体      |

### 额外生成实体

| EntityID                                        | 类型          | 名称                                          | 描述                                                                |
| ----------------------------------------------- | ------------- | --------------------------------------------- | ------------------------------------------------------------------- |
| binary_sensor.{DEVICEID}\_zone1_water_temp_mode | binary_sensor | Zone1 Water Temperature Mode                  | 区域1水温模式                                                       |
| binary_sensor.{DEVICEID}\_zone2_water_temp_mode | binary_sensor | Zone2 Water Temperature Mode                  | 区域2水温模式                                                       |
| binary_sensor.{DEVICEID}\_zone1_room_temp_mode  | binary_sensor | Zone1 Room Temperature Mode                   | 区域1室温模式                                                       |
| binary_sensor.{DEVICEID}\_zone2_room_temp_mode  | binary_sensor | Zone2 Room Temperature Mode                   | 区域2室温模式                                                       |
| binary_sensor.{DEVICEID}\_status_dhw            | binary_sensor | DHW Status                                    | DHW状态                                                             |
| binary_sensor.{DEVICEID}\_status_tbh            | binary_sensor | TBH Status                                    | TBH状态                                                             |
| binary_sensor.{DEVICEID}\_status_ibh            | binary_sensor | IBH Status                                    | IBH状态                                                             |
| binary_sensor.{DEVICEID}\_status_heating        | binary_sensor | Heating Status                                | 加热状态                                                            |
| binary_sensor.{DEVICEID}\_status_cool           | binary_sensor | Status - Cooling                              | 状态 - 制冷                                                         |
| binary_sensor.{DEVICEID}\_eco_function_state    | binary_sensor | Mode - ECO Function                           | 模式 - ECO 功能                                                     |
| binary_sensor.{DEVICEID}\_eco_timer_state       | binary_sensor | Mode - ECO Timer                              | 模式 - ECO 定时                                                     |
| binary_sensor.{DEVICEID}\_heat                  | binary_sensor | Capability - Heating                          | 功能 - 制热                                                         |
| binary_sensor.{DEVICEID}\_cool                  | binary_sensor | Capability - Cooling                          | 功能 - 制冷                                                         |
| binary_sensor.{DEVICEID}\_dhw                   | binary_sensor | Capability - DHW                              | 功能 - 生活热水                                                     |
| binary_sensor.{DEVICEID}\_double_zone           | binary_sensor | Capability - Double Zone                      | 功能 - 双区                                                         |
| binary_sensor.{DEVICEID}\_room_thermal_support  | binary_sensor | Capability - Room Thermostat                  | 功能 - 室内温控器                                                   |
| binary_sensor.{DEVICEID}\_room_thermal_state    | binary_sensor | Status - Room Thermostat                      | 状态 - 室内温控器                                                   |
| binary_sensor.{DEVICEID}\_time_set              | binary_sensor | Capability - Time Set                         | 功能 - 时间已设置                                                   |
| binary_sensor.{DEVICEID}\_disinfect_run         | binary_sensor | DHW - Disinfect Running                       | 生活热水 - 杀菌运行中                                               |
| binary_sensor.{DEVICEID}\_remote_onoff          | binary_sensor | Capability - Remote On/Off                    | 功能 - 远程开关                                                     |
| binary_sensor.{DEVICEID}\_tbh_control           | binary_sensor | Capability - TBH Control                      | 功能 - TBH 控制                                                     |
| binary_sensor.{DEVICEID}\_sys_energy_ana_en     | binary_sensor | Capability - Energy Analysis (System)         | 功能 - 能耗分析 (系统)                                              |
| binary_sensor.{DEVICEID}\_hmi_energy_ana_set_en | binary_sensor | Capability - Energy Analysis (HMI)            | 功能 - 能耗分析 (HMI)                                               |
| binary_sensor.{DEVICEID}\_pump_i_running        | binary_sensor | Pump_I - Internal                             | Pump_I - 内置                                                       |
| binary_sensor.{DEVICEID}\_pump_o_running        | binary_sensor | Pump_O - External                             | Pump_O - 外置                                                       |
| binary_sensor.{DEVICEID}\_pump_d_running        | binary_sensor | Pump_D - DHW                                  | Pump_D - 生活热水                                                   |
| binary_sensor.{DEVICEID}\_pump_c_running        | binary_sensor | Pump_C - Mixed Water Loop Zone 2              | Pump_C - 二区混水回路                                               |
| binary_sensor.{DEVICEID}\_pump_s_running        | binary_sensor | Pump_S - Solar                                | Pump_S - 太阳能（诊断，默认禁用）                                   |
| binary_sensor.{DEVICEID}\_sv1_open              | binary_sensor | SV1 - Valve (DHW)                             | SV1 - 阀门 (生活热水)                                               |
| binary_sensor.{DEVICEID}\_sv2_open              | binary_sensor | SV2 - Valve (Heating)                         | SV2 - 阀门 (制热)                                                   |
| binary_sensor.{DEVICEID}\_load_output_tbh       | binary_sensor | Heater - Tank Backup (TBH)                    | 电加热 - 水箱 (TBH)                                                 |
| binary_sensor.{DEVICEID}\_ibh1_on               | binary_sensor | Heater - IBH1                                 | 电加热 - IBH1                                                       |
| binary_sensor.{DEVICEID}\_ibh2_on               | binary_sensor | Heater - IBH2                                 | 电加热 - IBH2                                                       |
| binary_sensor.{DEVICEID}\_sv3_open              | binary_sensor | SV3 - Valve                                   | SV3 - 阀门（诊断，默认禁用）                                        |
| binary_sensor.{DEVICEID}\_crankcase_heater_on   | binary_sensor | Heater - Crankcase                            | 电加热 - 曲轴箱（诊断，默认禁用）                                   |
| binary_sensor.{DEVICEID}\_alarm_on              | binary_sensor | Error - Alarm                                 | 故障 - 报警（诊断，默认禁用）                                       |
| binary_sensor.{DEVICEID}\_aux_heat_on           | binary_sensor | Heater - Auxiliary Source                     | 电加热 - 辅助热源（诊断，默认禁用）                                 |
| binary_sensor.{DEVICEID}\_compressor_on         | binary_sensor | Compressor - Running                          | 压缩机 - 运行中                                                     |
| sensor.{DEVICEID}\_error_code                   | sensor        | Error Code                                    | 错误码                                                              |
| sensor.{DEVICEID}\_tank_actual_temperature      | sensor        | Tank Actual Temperature                       | 水箱实际温度                                                        |
| sensor.{DEVICEID}\_total_energy_consumption     | sensor        | Total Energy Consumption                      | 总能耗。</br>第一个值可能会延迟，因为更新仅在设备处于活动状态时发送 |
| sensor.{DEVICEID}\_total_produced_energy        | sensor        | Total Produced Energy                         | 总计产生能量                                                        |
| sensor.{DEVICEID}\_outdoor_temperature          | sensor        | Outdoor Temperature                           | 室外温度                                                            |
| sensor.{DEVICEID}\_temp_tw_in                   | sensor        | Temperature Tw_in - Water Inlet               | 温度 Tw_in - 进水                                                   |
| sensor.{DEVICEID}\_temp_tw_out                  | sensor        | Temperature Tw_out - Water Outlet             | 温度 Tw_out - 出水                                                  |
| sensor.{DEVICEID}\_instant_power0               | sensor        | Power - Heating Consumption                   | 功率 - 制热耗电                                                     |
| sensor.{DEVICEID}\_comp_run_freq                | sensor        | Compressor Frequency                          | 压缩机运行频率                                                      |
| sensor.{DEVICEID}\_fan_speed                    | sensor        | Outdoor Fan Speed                             | 室外风机转速                                                        |
| sensor.{DEVICEID}\_unit_mode_run                | sensor        | Unit Run Mode                                 | 机组运行模式                                                        |
| sensor.{DEVICEID}\_odu_target_fre               | sensor        | Target Compressor Frequency                   | 目标压缩机频率                                                      |
| sensor.{DEVICEID}\_odu_voltage                  | sensor        | Outdoor Unit Voltage                          | 室外机电压                                                          |
| sensor.{DEVICEID}\_odu_comp_current             | sensor        | Compressor Current                            | 压缩机电流                                                          |
| sensor.{DEVICEID}\_exv_current                  | sensor        | Electronic Expansion Valve Opening            | 电子膨胀阀开度                                                      |
| sensor.{DEVICEID}\_fg_capacity_need             | sensor        | Capacity Demand                               | 能力需求                                                            |
| sensor.{DEVICEID}\_pressure_high                | sensor        | Refrigerant Pressure (High Side)              | 排气压力                                                            |
| sensor.{DEVICEID}\_pressure_low                 | sensor        | Refrigerant Pressure (Low Side)               | 吸气压力                                                            |
| sensor.{DEVICEID}\_temp_t1                      | sensor        | Temperature Sensor T1                         | 温度传感器 T1                                                       |
| sensor.{DEVICEID}\_temp_t2                      | sensor        | Plate Heat Exchanger Temperature (T2)         | 板换温度 (T2)                                                       |
| sensor.{DEVICEID}\_temp_t2b                     | sensor        | Plate Heat Exchanger Outlet Temperature (T2B) | 板换出口温度 (T2B)                                                  |
| sensor.{DEVICEID}\_temp_t3                      | sensor        | Outdoor Coil Temperature (T3)                 | 室外盘管温度 (T3)                                                   |
| sensor.{DEVICEID}\_temp_tp                      | sensor        | Discharge Pipe Temperature (TP)               | 排气管温度 (TP)                                                     |
| sensor.{DEVICEID}\_temp_th                      | sensor        | Suction Temperature (TH)                      | 吸气温度 (TH)                                                       |
| sensor.{DEVICEID}\_temp_tf                      | sensor        | Power Module Temperature (TF)                 | 功率模块温度 (TF)                                                   |
| sensor.{DEVICEID}\_temp_t4                      | sensor        | Temperature T4 - Outdoor Ambient              | 温度 T4 - 室外环境                                                  |
| sensor.{DEVICEID}\_temp_t5                      | sensor        | Temperature T5 - Water Tank                   | 温度 T5 - 水箱                                                      |
| sensor.{DEVICEID}\_temp_ta                      | sensor        | Temperature Ta - Room Ambient                 | 温度 Ta - 室内环境                                                  |
| sensor.{DEVICEID}\_temp_tw2                     | sensor        | Temperature Tw2 - Zone 2 Water                | 温度 Tw2 - 二区水温                                                 |
| sensor.{DEVICEID}\_temp_tb_t1                   | sensor        | Temperature TB-T1 - Buffer Tank Top           | 温度 TB-T1 - 缓冲水箱上部                                           |
| sensor.{DEVICEID}\_temp_tb_t2                   | sensor        | Temperature TB-T2 - Buffer Tank Bottom        | 温度 TB-T2 - 缓冲水箱下部                                           |
| sensor.{DEVICEID}\_temp_tsolar                  | sensor        | Temperature Tsolar - Solar Panel              | 温度 Tsolar - 太阳能板                                              |
| sensor.{DEVICEID}\_water_flower                 | sensor        | Water - Flow Rate                             | 水 - 流量                                                           |
| sensor.{DEVICEID}\_water_pressure               | sensor        | Water - Pressure                              | 水 - 压力                                                           |
| sensor.{DEVICEID}\_dc_current                   | sensor        | ODU - DC Bus Current                          | 室外机 - 直流母线电流                                               |
| sensor.{DEVICEID}\_dc_bus_voltage               | sensor        | ODU - DC Bus Voltage                          | 室外机 - 直流母线电压                                               |
| sensor.{DEVICEID}\_current_unit_capacity        | sensor        | Current Unit Capacity (raw)                   | 当前机组能力（原始值）（诊断）                                      |
| sensor.{DEVICEID}\_instant_renew_power0         | sensor        | Power - Renewable Heating Capacity            | 功率 - 可再生制热能力                                               |
| sensor.{DEVICEID}\_room_rel_hum                 | sensor        | Room Relative Humidity                        | 室内相对湿度                                                        |
| sensor.{DEVICEID}\_comp_total_run_time          | sensor        | Energy - Compressor Run Time                  | 能耗 - 压缩机累计运行时间                                           |
| sensor.{DEVICEID}\_error_code_description       | sensor        | Error - Description                           | 故障 - 说明                                                         |
| sensor.{DEVICEID}\_hmi_sn_code                  | sensor        | HMI Serial                                    | 信息 - 线控器序列号                                                 |
| sensor.{DEVICEID}\_hydbox_subtype               | sensor        | Info - Hydraulic Box Subtype                  | 信息 - 水力模块子类型                                               |
| sensor.{DEVICEID}\_hydrobox_capacity            | sensor        | Info - Hydraulic Box Capacity                 | 信息 - 水力模块容量                                                 |
| sensor.{DEVICEID}\_idu_software_version_str     | sensor        | Info - IDU Software Version                   | 信息 - 室内机软件版本                                               |
| sensor.{DEVICEID}\_odu_software_version_str     | sensor        | Info - ODU Software Version                   | 信息 - 室外机软件版本                                               |
| sensor.{DEVICEID}\_machine_type                 | sensor        | Info - Machine Type                           | 信息 - 机型                                                         |
| sensor.{DEVICEID}\_odu_model                    | sensor        | Info - ODU Model Code                         | 信息 - 室外机型号代码                                               |
| sensor.{DEVICEID}\_t5s                          | sensor        | Temperature T5s - DHW Setpoint                | 温度 T5s - 生活热水设定值                                           |
| sensor.{DEVICEID}\_tas                          | sensor        | Temperature Tas - Air Setpoint                | 温度 Tas - 空气设定值                                               |
| sensor.{DEVICEID}\_idu_t1s1                     | sensor        | Temperature - Zone 1 Calculated (T1s)         | 温度 - 一区计算值 (T1s)                                             |
| sensor.{DEVICEID}\_idu_t1s2                     | sensor        | Temperature - Zone 2 Calculated (T1s)         | 温度 - 二区计算值 (T1s)                                             |
| sensor.{DEVICEID}\_zone1_temp_set               | sensor        | Temperature - Zone 1 Setpoint                 | 温度 - 一区设定值                                                   |
| sensor.{DEVICEID}\_zone2_temp_set               | sensor        | Temperature - Zone 2 Setpoint                 | 温度 - 二区设定值                                                   |
| sensor.{DEVICEID}\_disinfect_set_weekday        | sensor        | DHW - Disinfect Weekday                       | 生活热水 - 杀菌星期                                                 |
| sensor.{DEVICEID}\_disinfect_start_hour         | sensor        | DHW - Disinfect Start Hour                    | 生活热水 - 杀菌开始小时                                             |
| sensor.{DEVICEID}\_disinfect_start_minutes      | sensor        | DHW - Disinfect Start Minute                  | 生活热水 - 杀菌开始分钟                                             |
| switch.{DEVICEID}\_disinfect                    | switch        | DHW - Disinfect                               | 生活热水 - 杀菌                                                     |
| switch.{DEVICEID}\_dhw_power                    | switch        | DHW Power                                     | 生活热水电源开关                                                    |
| switch.{DEVICEID}\_eco_mode                     | switch        | ECO Mode                                      | ECO模式                                                             |
| switch.{DEVICEID}\_fast_dhw                     | switch        | Fast DHW                                      | 快速生活热水                                                        |
| switch.{DEVICEID}\_silent_mode                  | switch        | Silent Mode                                   | 静音模式                                                            |
| switch.{DEVICEID}\_silent_level                 | select        | Silent Level                                  | 静音级别                                                            |
| switch.{DEVICEID}\_tbh                          | switch        | TBH                                           | TBH                                                                 |
| switch.{DEVICEID}\_zone1_curve                  | switch        | Zone1 Curve                                   | 区域1曲线                                                           |
| switch.{DEVICEID}\_zone2_curve                  | switch        | Zone2 Curve                                   | 区域2曲线                                                           |
| switch.{DEVICEID}\_zone1_power                  | switch        | Zone1 Power                                   | 区域1恒温器开关                                                     |
| switch.{DEVICEID}\_zone2_power                  | switch        | Zone2 Power                                   | 区域2恒温器开关                                                     |
| switch.{DEVICEID}\_holiday_on                   | switch        | Mode - Holiday                                | 模式 - 假期                                                         |

## 服务

### midea_ac_lan.set_attribute

[![Service](https://my.home-assistant.io/badges/developer_call_service.svg)](https://my.home-assistant.io/redirect/developer_call_service/?service=midea_ac_lan.set_attribute)

设置设备属性, 服务数据:

| 名称      | 描述                                                                                                               |
| --------- | ------------------------------------------------------------------------------------------------------------------ |
| device_id | 设备的编号(Device ID)                                                                                              |
| attribute | "disinfect"<br/>"dhw_power"<br/>"fast_dhw"<br/>"zone1_curve"<br/>"zone2_curve"<br/>"zone1_power"<br/>"zone2_power" |
| value     | true 或 false                                                                                                      |

示例

```yaml
service: midea_ac_lan.set_attribute
data:
  device_id: XXXXXXXXXXXX
  attribute: zone1_curve
  value: true
```

## 型号 17100007：原生能耗监控

配合相应版本的 `midea-lan`，型号 17100007 支持原生局域网基本控制和能耗轮询。
可在集成的设备选项中启用附加传感器。这 56 个传感器均为可选项且仅适用于该型号；
如果已安装的库未提供对应属性，集成将跳过这些传感器。

| 范围               | 可选传感器                                          |
| ------------------ | --------------------------------------------------- |
| 整体               | 瞬时 COP/EER、累计 COP/EER                          |
| 供暖 / 制冷 / 热水 | 实时输入电功率、输出能力和 COP/EER                  |
| 供暖 / 制冷 / 热水 | 累计用电量、累计输出能量和 COP/EER                  |
| 供暖 / 制冷 / 热水 | 今日 / 本周 / 本月 / 本年用电量、输出能量和 COP/EER |

功率单位为 kW，能量单位为 kWh，COP/EER 无单位。累计能量传感器以及会按周期
重置的控制器计数器使用 `total_increasing`；功率和 COP/EER 使用 `measurement`。
现有整体用电量、产出能量和输入电功率传感器继续保留原实体键。新键明确区分输入电量和
输出能量，例如 `heating_power_consumption`、`heating_energy_consumption_today`、
`dhw_capacity` 和 `dhw_produced_energy_today`。`dhw_power_consumption` 表示输入电功率；
`dhw_power` 仍表示生活热水开关状态。

所有能耗和 COP/EER 读数均由控制器报告，未知值不会替换为零。报告的零功率可能未包含
待机、循环泵或辅助负载，因此不能替代整机电表。周期 COP/EER 直接来自控制器，不是
实时 COP/EER 的平均值；周期边界和辅助负载的统计方式仍需通过实际设备进一步验证。

原始厂商日程槽、安装人员设置、标识符和重复的服务字段不会作为附加实体公开。不支持
制冷的安装可能不会提供制冷读数。本功能不包含个人仪表板、电价配置或特定设备 ID。
