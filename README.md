# Engramory Codex Skill（macOS / Windows）

这是一个面向 OpenAI Codex 的非官方 Engramory 适配，提供两个独立版本：

- `macos/engramory/`：使用 macOS 常见的 `python3` 命令。
- `windows/engramory/`：使用 Windows Python Launcher 的 `py -3` 命令，并采用 Windows 路径示例。

两个版本都通过 `$engramory`、`记住这个`、`保存记忆`、`读取记忆`、`同步记忆`、`忘记记忆` 等显式或语义关键词按需触发。它们不会自动保存普通对话，不会自动创建记忆目录，也不会安装 Hook 或修改 Codex 配置。

## 来源与修改声明

本项目基于 [tinqiao-oss/engramory](https://github.com/tinqiao-oss/engramory) 的 Engramory 0.7.0 协议进行修改，适配基准为提交：

```text
9469d79c0445c7238df8ba5e00241beca6532bd6
```

这是独立、非官方的 Codex Skill 改版，与 `tinqiao-oss`、北京汀桥科技有限公司及 OpenAI 均无隶属或背书关系。上游当前版本可能已经包含不同的 Codex 适配，请优先阅读上游最新说明。

主要修改：

1. 将上游“始终加载的规则”模式改为 Codex Skill 的显式/语义关键词触发。
2. 要求用户先确认记忆目录的准确绝对路径，禁止静默创建。
3. 使用独立、可审计的 `.engramory-memory/`，不接管 Codex 原生 Memories。
4. 保留一事实一文件、按需读取、去重更新、过期归档和索引容量约束。
5. 增加路径包含性、软链接逃逸、敏感信息与单写入者防护说明。
6. 不安装生命周期 Hook；写入拦截和压缩前同步属于最佳努力，而非强制保证。
7. 分别提供 macOS `python3` 与 Windows `py -3` 校验命令。

上游采用 MIT License；本仓库保留了上游版权与许可声明，详见 [LICENSE](LICENSE) 和 [NOTICE.md](NOTICE.md)。

如认为本仓库中的内容侵犯了你的合法权益，请通过 GitHub Issue 联系并提供必要说明。核实后将及时删除、调整相关内容或按权利人要求处理。

## 安装

安装 Skill 不会创建记忆库。首次实际保存记忆时，Skill 仍会要求确认记忆目录。

### macOS

将 `macos/engramory` 整个目录复制到：

```text
~/.agents/skills/engramory
```

验证 Python：

```bash
python3 --version
```

### Windows

将 `windows\engramory` 整个目录复制到：

```text
%USERPROFILE%\.agents\skills\engramory
```

在 PowerShell 或命令提示符中验证 Python：

```powershell
py -3 --version
```

如果 Codex 没有立即发现新 Skill，请重启 Codex。

## 使用

显式触发最可靠：

```text
$engramory 记住这个：本项目发布前必须运行完整测试。
$engramory 读取当前项目记忆。
$engramory 同步记忆，准备开启新任务。
$engramory 忘记“旧部署地址”。
```

首次写入时，推荐把记忆库放在真实项目目录下：

```text
<project>/.engramory-memory/
```

如果该目录位于 Git 仓库内，应将其加入 `.gitignore`。`.gitignore` 不是加密；不要保存密钥、令牌、密码、Cookie、恢复码或完整个人信息。

## 平台差异

| 项目 | macOS | Windows |
|---|---|---|
| Python 命令 | `python3` | `py -3` |
| 推荐用户级 Skill 目录 | `~/.agents/skills/engramory` | `%USERPROFILE%\.agents\skills\engramory` |
| 记忆文件格式 | UTF-8 Markdown | UTF-8 Markdown |
| 第三方 Python 依赖 | 无 | 无 |
| Hook | 不安装 | 不安装 |

Python 校验器只使用标准库。Windows 版本的 junction/reparse-point 防护依赖 Python 路径解析能力；发布工作流会在 GitHub 的 macOS 与 Windows runner 上分别运行冒烟测试，但这不能覆盖所有本地权限策略和同步软件。

## 卸载

1. 删除已安装的 `engramory` Skill 目录。
2. 重启 Codex。
3. 记忆库不会随 Skill 自动删除。如需删除 `.engramory-memory/`，请先人工检查并单独处理。

删除 Skill 与删除记忆库是两个不同操作，避免误删长期记忆。
