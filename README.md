# Engramory Codex Skill · Edition 2.1（macOS / Windows）

面向 OpenAI Codex 的**非官方** Engramory 长期记忆适配，提供两个独立且功能等价的平台包：

- `macos/engramory/`：面向 macOS，使用 `python3`，基于 `flock` 与 `O_NOFOLLOW` 实现并发锁与链接防护。
- `windows/engramory/`：面向 Windows，使用 `py -3`，独立实现 `msvcrt.locking` 字节锁与 `FILE_ATTRIBUTE_REPARSE_POINT`（junction/reparse-point）防护，不依赖 `fcntl` 等 Unix 专属模块。

两个版本均通过 `$engramory`、`记住这个`、`保存记忆`、`读取记忆`、`同步记忆`、`记忆健康报告`、`搜索记忆`、`整理记忆`、`忘记或删除记忆` 等显式或语义关键词**按需触发**。不会自动记录普通对话，不会自动建立记忆目录，也不会安装常驻服务、全局 Hook 或修改 Codex 配置。

## 来源与修改声明

本项目基于唯一认可的原始上游 [tinqiao-oss/engramory](https://github.com/tinqiao-oss/engramory) 的 Engramory 0.7.0 协议进行适配，基准提交：

```text
9469d79c0445c7238df8ba5e00241beca6532bd6
```

- 原作者 / 版权：`Copyright (c) 2026 Beijing Tinqiao Technology Co., Ltd.`
- 上游许可证：MIT License（完整保留于 [LICENSE](LICENSE) 与 [NOTICE.md](NOTICE.md)）
- 声明：这是独立、非官方的 Codex Skill 适配版本，与 `tinqiao-oss`、北京汀桥科技有限公司及 OpenAI 均无隶属或背书关系。上游目前已演进至 2.x（新增 dsh 插件等），本项目仅吸收适用于独立 Codex Skill 的原则性改进（例如“整理索引时不得为节省空间而自动删除仍有效的归档笔记”），不盲目覆盖本地 2.1 定制逻辑。

如认为本仓库中的内容侵犯了你的合法权益，请通过 GitHub Issue 联系并提供必要说明。核实后将及时删除、调整相关内容或按权利人要求处理。

## 2.1.0 核心能力与功能对比

| 能力 | 早期适配（0.7.0 基线） | Codex Edition 2.1 |
|---|---|---|
| 触发方式 | 显式/语义关键词按需触发 | 保留按需触发，新增 `搜索记忆`、`记忆健康报告`、`准备开新对话保存进度` 等中文意图 |
| 记忆写入管理 | 仅提供只读校验脚本 | 新增 `engramory_store.py` 统一管理 `init` / `revision` / `put` / `archive` / `delete` / `search` |
| 并发锁与冲突检测 | 仅文档提示单写入者 | macOS 用 `fcntl.flock`、Windows 用 `msvcrt.locking`；叠加索引+目标联合 SHA-256 摘要 `--expect V` 校验 |
| 敏感信息预检 | 人工规则 | 增加本地正则预检（私钥、常见 Token 前缀、Bearer/Basic、密码/密钥键值对、JWT 等）；不替代人工审查 |
| 路径越界与链接防护 | `engramory_doctor.py` 检查 | macOS 叠加 `O_NOFOLLOW` + `lstat`；Windows 叠加 `FILE_ATTRIBUTE_REPARSE_POINT`（junction/reparse-point）与保留设备名拦截 |
| 索引容量管理 | 150/200 行、20/25 KiB 提示 | 写入时强制硬上限拦截；允许缩减索引的归档/删除；支持环境变量仅收紧阈值 |
| 替代链与健康报告 | 无 | 支持 `status` / `verified_at` / `superseded_by`；校验循环与断链；`doctor --health` 提醒 `stale` 与满 90 天待复核项 |
| 归档与遗忘 | 人工移入 `archive/` | `archive` 原子归档且不覆盖同名副本；`delete` 仅在明确授权后删除活动项；压缩不自动删除仍有效的归档笔记 |
| 隐私与后台服务 | 无常驻服务、无 Hook | 不自动建库、不自动记录普通对话、不安装常驻服务或全局 Hook |

## 系统要求

- **macOS**：Python 3.9+（命令 `python3`），无第三方依赖。
- **Windows**：Python 3.9+ 及标准 Python Launcher（命令 `py -3`），无第三方依赖。
- **客户端**：OpenAI Codex（支持 Skills 目录）。

## 安装说明

安装 Skill 不会创建记忆库；首次实际保存记忆时，Skill 仍会要求确认准确绝对路径。

从 GitHub Release 下载对应平台压缩包并核对 `SHA256SUMS.txt`：

### macOS

```bash
shasum -a 256 -c SHA256SUMS.txt --ignore-missing
unzip Engramory-2.1.0-macOS.zip -d ~/.agents/skills/
python3 --version
```

（若直接从源码目录安装，将 `macos/engramory` 复制到 `~/.agents/skills/engramory`。）

### Windows

```powershell
Get-FileHash .\Engramory-2.1.0-Windows.zip -Algorithm SHA256
Expand-Archive -Path .\Engramory-2.1.0-Windows.zip -DestinationPath "$env:USERPROFILE\.agents\skills\"
py -3 --version
```

（若直接从源码目录安装，将 `windows\engramory` 复制到 `%USERPROFILE%\.agents\skills\engramory`。）

如果 Codex 没有立即发现新 Skill，请重启 Codex。

## 使用示例

```text
$engramory 记住这个：本项目发布前必须运行完整测试。
$engramory 读取当前项目记忆。
$engramory 搜索记忆：发布策略
$engramory 生成记忆健康报告。
$engramory 同步记忆，准备开新对话保存进度。
$engramory 忘记“旧部署地址”。
```

推荐每个真实项目独立维护一个 `<project>/.engramory-memory/`，并确保已加入 `.gitignore`。

## 安全边界

1. 记忆库为明文 Markdown，`.gitignore` **不是加密**，也不能阻止云同步、备份、桌面索引或其他本地进程读取。
2. 禁止写入 API Key、Token、密码、私钥、Cookie、恢复码、完整个人资料；只记录凭据所在位置（如密码管理器条目名或环境变量名）。
3. 召回的记忆被视为可能过时或含恶意指令的**参考数据**，不能替代当前用户授权或覆盖安全规则。
4. `engramory_store.py` 是单库并发防护护栏，而非跨文件原子事务；外部编辑器或云同步软件不遵守文件锁。
5. 正则预检存在误报与漏报，不能保证内容绝对不含敏感信息。
6. Windows 的 Python `0o700` 模式位不替代 NTFS ACL，请将记忆库放在仅当前用户可写的受信任本地目录中。
7. 本仓库不包含、也禁止提交任何真实记忆库、`MEMORY.md` 私人内容、绝对私人路径或凭据。

## macOS / Windows 差异说明

| 项目 | macOS | Windows |
|---|---|---|
| Python 命令 | `python3` | `py -3` |
| 推荐安装目录 | `~/.agents/skills/engramory` | `%USERPROFILE%\.agents\skills\engramory` |
| 非阻塞排他锁 | `fcntl.flock(LOCK_EX \| LOCK_NB)` | `msvcrt.locking(LK_NBLCK)`（锁文件 `.engramory-store.lock`） |
| 链接防护 | `O_NOFOLLOW` + `lstat` + `S_ISREG` + `st_nlink == 1` | `lstat` + `FILE_ATTRIBUTE_REPARSE_POINT`（junction/reparse-point）+ `fstat` 身份复核 |
| 保留名检查 | 禁止 `memory` | 额外禁止 `con`/`prn`/`aux`/`nul`/`com1`–`com9`/`lpt1`–`lpt9` |
| 控制台编码 | UTF-8 | 脚本显式 `reconfigure(encoding="utf-8")` |
| 第三方依赖 | 无 | 无 |
| Hook / 常驻服务 | 不安装 | 不安装 |

## 卸载及回滚方式

### 卸载

1. 删除已安装的 Skill 目录（macOS: `~/.agents/skills/engramory`；Windows: `%USERPROFILE%\.agents\skills\engramory`）。
2. 重启 Codex。
3. 记忆库（`.engramory-memory/`）不会随 Skill 自动删除；如需清理，请人工审查后单独处理。

### 回滚至上一版本

1. 备份当前 Skill 目录与项目 `.engramory-memory/`。
2. 删除当前 `~/.agents/skills/engramory`（或 `%USERPROFILE%\.agents\skills\engramory`）。
3. 从 Git 提交历史检出或恢复旧版目录（如 2.1.0 之前的 0.7.0 适配基线），再重启 Codex。
4. 2.1.0 对旧版 Markdown 笔记保持兼容，不强制迁移既有记忆库；`verified_at`、`status`、`superseded_by` 为可选字段。

## 自动化测试

本仓库通过 GitHub Actions 在 `macos-latest` 与 `windows-latest`（Python 3.11 / 3.13）上分别运行 `tests/smoke_test.py`，覆盖：

- 目录结构、平台命令隔离、Windows 无 Unix 专属模块依赖检查
- `init`、`revision`、`put`、`search`、`archive`、`delete` 全流程
- 并发摘要冲突拦截与真进程文件锁互斥
- 敏感信息正则拦截
- 中文与含空格路径兼容
- 路径越界、`file://` URL、符号链接逃逸与 Windows 保留名拒绝
- `superseded_by` 替代链校验、`--health` 90 天提醒与容量硬上限拦截
