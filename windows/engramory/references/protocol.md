# 本地协议 2.1 · Windows / Python 3.9+

每个项目只用一个已批准的库。位于仓库内时确保被 Git 忽略；已跟踪、未忽略或云同步风险须先说明，未授权不得改配置。未批准不得创建库。支持原有 `MEMORY.md`、活动笔记与 `archive\`，无批量迁移。

## 笔记

每个文件一个主题，可合并密切相关的事实。类型：`user` 稳定偏好、`feedback` 可复用纠错、`project` 同一工作的一份连续性笔记、`reference` 稳定位置。仅更新事实发生变化的笔记。文件为根目录下的 `name.md`；`name` 用短小写英文数字和连字符，不用 `memory`（且避免 Windows 保留设备名如 `con`、`nul`、`prn`、`aux`、`com1`–`com9`、`lpt1`–`lpt9`）。示例：

```markdown
---
name: export-pipeline
description: 恢复导出任务时查阅
type: project
created: 2026-12-17
updated: 2026-12-17
status: active
verified_at: 2026-12-17
---
**Why:** 客户要求保持原片不变。
**How to apply:** 先导出副本。下一步核对色彩配置。
```

前五项必填，日期用实际日期；`project` 和 `feedback` 需要示例中的两行。保留创建日，修改时更新 `updated`。可选字段：
- `status` 缺省 `active`；`stale` 表示待复核，不据此执行；`archived` 或位于 `archive\` 不作活动事实。
- `verified_at` 只填实际核实日期；不确定不填。无论日期多新都复核易变事实，发现变化时只在授权写入中更正。
- `superseded_by` 为替代笔记 slug。先保存和核对替代项，再以 `stale` 和此字段标注旧项，最后归档旧项。不自动删除。优先原位更新同主题。

## 写入流程

下列 `S` 指技能目录下 `scripts\engramory_store.py`，`R` 指已批准的规范绝对路径（如 `C:\Projects\demo\.engramory-memory`）。使用 `py -3`，参数逐一传入并加双引号，禁止拼接未经验证的 shell、把正文放进命令行、输出秘密或落盘临时凭据。

1. 仅新建且用户已确认准确路径时运行 `py -3 "S" "R" init`，仅支持空目录或父目录已存在的新目录。
2. 先 `py -3 "S" "R" revision slug` 取得索引和目标联合摘要 `V`，再读取索引和目标，核对语义、重复、旧类型和授权。保留同一 `V` 至提交，不用新摘要强行重试。索引按 `## 类型` 组织，每行一个 `- [短标签](slug.md)`。现有指针只更新该行，标签包含相关性提示。不要更改既有笔记类型。
3. `py -3 "S" "R" put slug --expect V`，标准输入传 UTF-8 JSON 对象，键 `label` 为短标签，`note` 为含头部的完整 Markdown 字符串。使用安全 JSON 编码。先人工排除秘密；疑似值只保留凭据位置说明。不可自行关闭拦截。
4. 移出活动库用 `py -3 "S" "R" archive slug --expect V`。永久删除仅限明确授权的活动项，用 `py -3 "S" "R" delete slug --expect V`；不会擦除既有归档、历史或备份。若目标非标准、已归档或歧义，停止并说明。
5. 每次核对返回码与回读结果。非零停止，冲突重读合并。同步后另运行 `py -3 "<skill-root>\scripts\engramory_check.py" "R\MEMORY.md"`（0 正常、1 预警、2 超限）和 `py -3 "<skill-root>\scripts\engramory_doctor.py" "R"`。检查失败不得声称成功。

超过 150 行或 20 KiB 预警，超过 200 行或 25 KiB 拒绝新增和更新，允许缩减索引的归档/删除；等于上限允许。环境变量只能收紧写入阈值。先缩短标签、去重，再在授权范围归档过时主题；仍超限请用户选择，不得为节省空间而自动删除仍有效的归档笔记，也不静默丢弃。旧版非常规格式可只读，不自动改写。

## 检索和健康检查

`search` 仅按索引文件名和标签匹配，空格分词、忽略大小写，最多返回十项；关键词不要含个人信息或凭据。`--health` 使用本机日期，按 `verified_at`（缺省 `updated`）满 90 天或 `stale` 提醒；提醒不等于失效，不自动归档。报告检查结构冲突，不自动判断自然语言事实是否相互矛盾。`--no-schema` 不读取正文。

写入时只检查其他索引项的头部（最多 128 行，每行 4096 字节）。必须先归档被替代的旧项，再移除其替代项。遇到循环、断链或旧版非标准指针应报告并暂停，不得直接改文件。

Windows 并发锁使用目录内的 `.engramory-store.lock`（通过 `msvcrt.locking` 加非阻塞字节锁），不包含任何记忆正文；请将该目录置于仅当前用户可写的受信任本地 NTFS 目录中。
