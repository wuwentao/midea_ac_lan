# Recorder 数据库大小与性能

Home Assistant 的 [recorder](https://www.home-assistant.io/integrations/recorder/)
把实体历史记录保存在数据库中（默认是 `/config` 下的 SQLite 文件
`home-assistant_v2.db`）。数据库会随着记录的状态变化数量而增长，因此一个过于频繁
写入的集成会让它变得又大又慢。本指南说明 `midea_ac_lan` 会记录哪些内容、如何让
数据库保持小巧，以及如何回收已经占用的空间。

## 哪些因素导致数据库增长

每当实体的状态**或**属性发生变化时，recorder 都会写入一条新记录。

- **控制实体**（climate、water heater、fan、light、humidifier）只在其真正的控制
  状态变化时才记录一条记录——目标温度、模式、风速、开关等。它们不会把家电的实时
  遥测数据（室内/室外温度、压缩机、功率、电量……）复制到自己的属性里，因此单纯的
  一次遥测刷新不再为控制实体写入记录。
- **传感器实体**是现在的主要增长来源。频繁变化的数值传感器——功率（W/kW）、电流、
  电压、温度和电量计数——本来就会经常变化，而每一次变化就是一条记录。启用的这类
  传感器越多，数据库增长得越快。

额外的传感器和开关都是按需启用的（见 README 第
[8.3 额外的传感器及开关实体](../README_hans.md#83-额外的传感器及开关实体)节）。
只启用你真正使用的实体，是限制增长最简单的办法。

## 减少被记录的内容

在 `configuration.yaml` 中配置 `recorder` 集成。下面的示例保留 10 天历史、每 30 秒
批量写入一次，并停止记录最吵闹的美的传感器：

```yaml
recorder:
  purge_keep_days: 10
  commit_interval: 30
  exclude:
    entity_globs:
      - sensor.*_power
      - sensor.*_current
      - sensor.*_voltage
    entities:
      - sensor.living_room_ac_outdoor_temperature
```

说明：

- `purge_keep_days` 是历史保留的天数（默认 `10`）。数值越小，数据库越小。
- `commit_interval` 批量写入的间隔（默认 `1` 秒）。数值越大，写入频率和磁盘磨损越
  低，代价是磁盘上的历史会稍微旧一点。
- `exclude` 配合 `entity_globs` 可用一个模式匹配许多实体；`entities` 则列出精确的
  实体 ID。只有当你想用一个白名单、把**其它所有内容**都丢弃时，才改用 `include`
  ——那样严格得多，也更容易出错。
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

> **请先备份。** 清除会永久删除历史记录。运行这些操作之前，请先做一次 Home
> Assistant 备份（或复制 `home-assistant_v2.db`）。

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

立即删除指定的吵闹实体的历史记录：

```yaml
action: recorder.purge_entities
data:
  entity_globs:
    - sensor.*_power
  keep_days: 0
```

## 衡量效果

在 **设置 → 系统 → 存储**（Settings → System → Storage）查看当前数据库大小，或者
查看磁盘上的 `/config/home-assistant_v2.db`（以及 `-wal` 和 `-shm` 两个辅助文件）。

要查看哪些实体写入的记录最多，用 `sqlite3` 运行一个只读查询。请对数据库的**副本**
运行，或在 Home Assistant 停止时运行，以免锁定正在使用的数据库：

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
