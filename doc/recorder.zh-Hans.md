# Recorder 数据库大小与性能

Home Assistant 的 [recorder](https://www.home-assistant.io/integrations/recorder/)
把实体历史记录保存在数据库中（默认是 `/config` 下的 SQLite 文件
`home-assistant_v2.db`）。数据库会随着记录的状态变化数量而增长，因此一个过于频繁
写入的集成会让它变得又大又慢。本指南说明 `midea_ac_lan` 会记录哪些内容、如何让
数据库保持小巧，以及如何回收已经占用的空间。

## 哪些因素导致数据库增长

每当实体的状态**或**属性发生变化时，recorder 都会写入一条新记录。

- **控制实体**（climate、water heater、fan、light、humidifier）不再把家电完整的
  遥测数据块（室外温度、压缩机、功率、电量……）复制到自己的属性里，因此大多数后台
  刷新不再写入记录。它们仍会把少数实时读数作为状态属性暴露出来——例如 climate 的
  `current_temperature`、humidifier 的 `current_humidity` 和 `tank`——因此其中任一
  变化仍会为该实体写入一条记录，只是频率低得多、每条记录也小得多。
- **传感器实体**是现在的主要增长来源。频繁变化的数值传感器——功率（W/kW）、电流、
  电压、温度和电量计数——本来就会经常变化，而每一次变化就是一条记录。启用的这类
  传感器越多，数据库增长得越快。

额外的传感器和开关都是按需启用的（见 README 第
[8.3 额外的传感器及开关实体](../README_hans.md#83-额外的传感器及开关实体)节）。
只启用你真正使用的实体，是限制增长最简单的办法。

## 恢复旧版 climate 属性（按需启用）

从 midea_ac_lan v2026.12.0 开始，由共享 `MideaClimate` 基类支持的 climate 实体（包括 AC、
CC、CF、C3、C1 和 FB）默认不再暴露完整的美的遥测属性字典。在 v2026.12.0 之前，这些
climate 实体会把完整的 `device.attributes` 字典作为
`extra_state_attributes` 返回。[PR #1298](https://github.com/wuwentao/midea_ac_lan/pull/1298)
将该 getter 改为返回 `{}`，避免风扇转速、压缩机频率、功率和室外温度等遥测值每次刷新时
变化，导致 climate 实体不断产生新的 Recorder 记录。当前温度/目标温度、HVAC 模式、风扇
模式、摆风和预设等控制属性仍通过 Home Assistant 原生 climate 状态提供。设备支持的其它
读数可通过对应的可选传感器实体暴露。ED 茶吧 climate 实体是独立实现，仍保留协议支持的
额外属性；此兼容选项不会改变该实体。

对于使用 `state_attr()` 直接读取 climate 属性的 dashboard、模板和 automation，这是一个
**BREAKING CHANGE（破坏性变更）**。请尽可能把这些引用迁移到对应的传感器实体；修改引用前，
请先在集成的额外传感器选项中启用所需传感器。例如，把读取 climate 属性的模板：

```jinja
{{ state_attr('climate.living_room_ac', 'outdoor_temperature') }}
```

改为读取对应传感器的状态（请将示例实体 ID 替换为你的设备实际创建的传感器实体）。
`states()` 返回文本，因此应先将其转换为数值，并明确处理传感器不可用的情况：

```jinja
{% set outdoor_temperature = states('sensor.living_room_ac_outdoor_temperature') | float(default=none) %}
{{ outdoor_temperature if outdoor_temperature is not none else 'unknown' }}
```

如果要在自动化中设置阈值，请单独比较转换后的数值，并根据自动化需求选择合适的回退行为：

```jinja
{% set outdoor_temperature = states('sensor.living_room_ac_outdoor_temperature') | float(default=none) %}
{{ outdoor_temperature > 30 if outdoor_temperature is not none else false }}
```

传感器状态使用 Home Assistant 配置的温度单位。如果配置为 °F，比较前请先转换阈值；旧版
climate 属性可能是原始的 °C 值。

同样，对于依赖遥测数值或其颜色变化的 dashboard 卡片，请将实体从 climate 实体改为对应的
传感器实体；climate 实体仍用于原生温控和 climate 状态。传感器实体 ID 会因设备和所选实体
而异，可在 **设置 → 设备与服务 → 实体** 或 **开发者工具 → 状态**中查询。升级后请逐一更新
并验证相关模板、automation 和 dashboard 卡片。

如果某个旧卡片或 automation 无法立即迁移，可以通过集成的 **Customize** JSON 选项为单个
设备恢复旧行为：

```json
{ "extra_climate_attributes": true }
```

该选项默认关闭。开启后会精确恢复 v2026.12.0 之前的完整属性字典，同时也会恢复额外的
Recorder 写入和数据库增长。我们建议将模板、automation 和 dashboard 迁移到最新版集成提供的
专用传感器实体，而不是启用此兼容选项。只有暂时无法迁移的消费者，才将它作为临时或单设备
回退方案。修改设备的 Customize 值后，请重新加载集成条目或重启 Home Assistant，使 climate
实体按新选项重新创建。

## 减少被记录的内容

在 `configuration.yaml` 中配置 `recorder` 集成。下面的示例保留 10 天历史、每 30 秒
批量写入一次，并停止记录最吵闹的美的传感器：

```yaml
recorder:
  purge_keep_days: 10
  commit_interval: 30
  exclude:
    # 请把下面的示例换成你自己的美的传感器实体 ID（开发者工具 → 状态）。
    # 只列出你想停止记录的实体。
    entities:
      - sensor.living_room_ac_power
      - sensor.living_room_ac_current
      - sensor.living_room_ac_voltage
      - sensor.living_room_ac_outdoor_temperature
```

说明：

- `purge_keep_days` 是历史保留的天数（默认 `10`）。数值越小，数据库越小。
- `commit_interval` 批量写入的间隔（默认 `5` 秒）。数值越大，写入频率和磁盘磨损越
  低，代价是磁盘上的历史会稍微旧一点。
- `exclude` 配合 `entities` 列出精确的实体 ID（最安全）。`entity_globs` 会按模式
  匹配**所有**集成的实体，因此像 `sensor.*_power` 这样宽泛的模式也会把无关实体一并
  丢弃——任何通配模式都要收窄范围。只有当你想用一个白名单、把**其它所有内容**都
  丢弃时，才改用 `include`——那样严格得多，也更容易出错。
- 请把示例中的实体 ID 换成你自己的。打开 **开发者工具 → 状态**（Developer Tools →
  States）可以查到你家电的确切实体 ID。

> **能源仪表板（Energy Dashboard）：** 排除一个电量传感器也会移除它的长期统计
> 数据，于是它会从能源仪表板上消失。请把为该仪表板供数的电量传感器保留为
> **included**；只排除你不需要历史记录的瞬时功率/电流/电压传感器。

你也可以在实体设置里彻底禁用某个实体，或者干脆不在集成选项里启用某个额外传感器
——被禁用或从未创建的实体不会记录任何内容。

## 回收已经占用的空间

上面修改的配置只影响**今后**的记录。已有的记录会一直保留到被清除为止，而且
SQLite 不会自动收缩数据库文件。在安装新版本或修改过滤规则之后，用内置的 recorder
操作来回收空间。

> **请先备份。** 清除会永久删除历史记录。运行这些操作之前，请先做一次完整的 Home
> Assistant 备份。不要只在 Home Assistant 运行时复制 `home-assistant_v2.db`，因为
> 已提交的更改可能仍保存在它的 `-wal` 文件里。

如果你修改过 `configuration.yaml` 中的 `recorder` 过滤规则，请**先重启 Home
Assistant**，让新的过滤规则生效。`apply_filter: true` 使用的是当前已加载的过滤
规则，因此在重启之前运行会按旧规则清除。

从 **开发者工具 → 操作**（Developer Tools → Actions，在较旧的 Home Assistant 版本中
称为 **服务 / Services**）运行以下操作。

清除旧历史并收缩磁盘上的文件：

```yaml
action: recorder.purge
data:
  keep_days: 10
  repack: true
  apply_filter: true
```

- `repack: true` 会重写（VACUUM）数据库，使文件真正收缩。它需要大约等于当前数据库
  大小的临时可用磁盘空间，并会短暂锁定数据库，因此请在系统空闲时运行。
- `apply_filter: true` 还会删除你刚刚加入 `recorder` `exclude` 列表的那些实体的
  历史记录。

立即删除指定的吵闹实体的历史记录。请列出你确实想清除的实体——这里不要用宽泛的
`entity_globs` 模式，因为 `keep_days: 0` 会永久删除**所有**匹配的历史记录，包括
恰好匹配该模式的无关实体：

```yaml
action: recorder.purge_entities
target:
  entity_id:
    - sensor.living_room_ac_power
data:
  keep_days: 0
```

## 衡量效果

在 **设置 → 系统 → 存储**（Settings → System → Storage）查看当前数据库大小，或者
查看磁盘上的 `/config/home-assistant_v2.db`（以及 `-wal` 和 `-shm` 两个辅助文件）。

要查看哪些实体写入的记录最多，用 `sqlite3` 运行一个只读查询。请先停止 Home
Assistant，或对一份完整备份运行，而不要只复制正在运行的 `home-assistant_v2.db`
——在 Home Assistant 运行时复制可能会锁定正在使用的数据库，或遗漏仍保存在 `-wal`
文件里的已提交更改：

```sql
SELECT sm.entity_id, COUNT(*) AS rows
FROM states s
JOIN states_meta sm ON sm.metadata_id = s.metadata_id
GROUP BY sm.entity_id
ORDER BY rows DESC
LIMIT 30;
```

排在这个列表前面的实体，就是上面 `exclude` 过滤规则和 `recorder.purge_entities`
最适合处理的对象。
