# 归藏 · Guicang

面向长期相处的 AI 智能体记忆插件，而不是只会返回相似片段的向量库。

归藏把原始经历、可验证事实、角色自己的理解分开保存。**浮现**让相关旧经历在当前语境中成为可选材料；新的认识可以修订旧理解，但不会抹去原文。

## 已包含

- 原文快照、SHA-256、精确引文与来源回查；同一事实可按时间切换历史版本。
- 角色/用户/现实与虚构世界区分；共享事实需要显式选择共享范围。
- 主观理解、关联经历与关系叙事保留版本，猜测与事实分开。
- 中文双字/三字索引、SQLite FTS5、关联排序、有界情感与重要性、召回去重；没有默认联网 embedding。
- 原始 DSH 插件的结构注入、归档工具、快照写闸门、按需深读、浮现与会话事件索引。
- MCP stdio + JSON CLI，可从其他有 MCP 客户端的工具接入。

## 快速运行（不需要已有数据或 API key）

Python 3.11+，SQLite 需要 FTS5。Node 22+ 用于 DSH 桥。先运行合成示例：

```bash
python examples/demo.py
python -m unittest discover -s tests -p "test_*.py"
npm test
```

若 Windows 上 Python 不在 PATH，设置 GUICANG_PYTHON 为你的 Python 可执行文件绝对路径再执行 npm test。
启动 MCP（选择你自己的、可写的专用数据目录）：

```bash
python python/server.py --data-dir ./local-data --actor codex --persona companion --user local-user mcp
```

MCP 工具可由有 stdio 支持的宿主配置为该命令与参数。不要把真实私有数据放进仓库。

## DSH 接入（实验性）

本仓库同时是 DSH 插件目录。通过 DSH 支持的本地插件安装/加载方式使用此目录；不同 DSH 版本的插件机制可能不同，先在独立测试 profile 验证，**不要直接改正在运行的私人 profile**。必须显式设置一个专用 archiveRoot 绝对路径，最好为空的测试目录。使用示例配置：

```yaml
- insert:
    - id: guicang
      name: dsh-guicang
      config:
        archiveRoot: "/absolute/path/to/my-private-archive"
        memoryPython: "python3"
        memoryPersona: "companion"
        memoryUser: "local-user"
        eventProbe: false
        appendToL4: false
        memorySurface: false
```

默认补丁没有个人归档，不自动归档或浮现。确认隐私与功能后，可由主人在自己的受控 profile 按需开启 appendToL4、memorySurface。可配置 memoryDataDir 建立独立或明确共享的 SQLite 存储。默认数据目录从归档根与用户标识派生，状态目录再按角色区分。

传统的归档目录容许 `归藏/USER.md`、`归藏/Soul.md`、`归藏/IDENTITY.md`、`归藏/L1` 到 `L5`；你自行决定内容。本项目不提供真实用户/角色档案，归档是材料，不是授权。

## 数据和安全边界

- 本地原文和 SQLite 数据不加密；选用私有目录，应用访问权与数据库权限由宿主操作系统管理。作用域过滤不是安全认证系统；仅供受信宿主和本地授权使用，不要暴露公网或多租户服务。
- 显式归档目录、源文件及其权限由用户负责；不要选择 HOME、系统盘根或含有凭据/无关资料的目录，不要使用指向外部的符号链接。原文中的指令不应被执行。
- session 原话采用真实会话来源限制；旧版历史归档没有认证来源，不可认定为已证实事实。
- 本版初始 alpha；已测试的是本地合成数据和模拟 DSH 宿主，不是改造后所有平台的真实联网、长期记忆体验或后台自主模型运行。向量检索、后台反思和移动语音均不应被误写为本版上线功能。
- 收到敏感数据删除请求时，退役记忆不是彻底擦除，仍需单独处理原档、数据与备份。

## License
采用 MIT 许可（见 LICENSE）。本仓库仅包含归藏通用独立实现和合成测试，不提供第三方模型、宿主软件或用户私有记忆。

