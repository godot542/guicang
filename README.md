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

## alpha.2 的确认与停止召回契约

- 用户整条原始陈述及来源归属必须分别处理。guicang_record 的 speaker=user 仅是客户端报称，整条逐字内容仍可保存及显式回查，不能当成已认证用户确认。trusted host 的 ingest_dsh 真人事件与整条原文逐字一致才标 host_user_exact（不证明话本身的现实真值）。转述、截掉局部语境、没有可验证证据的提案写入 pending_confirmation，不替代当前事实、不进入普通召回或浮现；客户端“confirmed”反馈不升级来源。
- guicang_facts_current 的 confirmed 是宿主支持的原句视图、candidates 包括待确认或客户端报称，facts 是兼容逐字来源归属字段，不等同确认。每项有 confirmation_status、source_attribution、confirmed_by_host；无键事实可显示但不自动修订。旧数据库的不一致 user 声称在读取时归为待确认，不破坏性迁移。
- 当前/显式时间统一有效区间，旧的已结束区间不会因晚到的版本扩大。未来事实不会提前激活；旧库已经错误扩大的时间不能自动推断原值。
- “别再提……”及多重修饰的明确拒绝阻止本轮自动浮现；DSH 宿主还在真实用户会话的本轮阻止模型发起历史读取（包括进行中的读取结果）及记忆工具处理，保留 info 与指定 ID 的 retire；同一轮追加消息不得解除拒绝，下一轮真实用户重新展开可回查。不自动做永久主题删除；明确指定记忆 ID 后 retire 默认抑制同源及直接结构关联，related:false 只抑制该条。在许可来源作用域和非停止轮次内，显式历史 get/source_read 或用户请求 include_suppressed:true 仍可读。关系摘要如任一引用既非允许的长期整理条目又不属于当前来源范围，整体隐藏，include_suppressed 也不能跨未整理原话绕过；user_reported 感受要求整条原话而非截断否定。任意语义、多跳、Markdown 原文/备份都不因此删除或自动修订；旧文件浮现 injectRecall 建议保持默认关闭。
- audit-confirmation 可对经授权的旧库独立只读计数；见 ALPHA2-REVIEW.md。没有自动模型确认或语义改写向量。MCP 独立接口不知道真实用户自然对话的本轮状态，停止回忆的完整轮次闸门仅由 DSH 宿主提供。已经注入的历史上下文无法收回；静态 Markdown 结构不等于动态召回。

- 取消或退役未来变更后，下一个已提交版本从最新版本号递增，不从1重启；不恢复退役记录，不拉长旧区间，仅在明确更新时收口合理的重叠区间。新键的 expected_revision 需为 0 或省略；待确认提案不得冒充正式版本。

## 数据和安全边界

- 本地原文和 SQLite 数据不加密；选用私有目录，应用访问权与数据库权限由宿主操作系统管理。作用域过滤不是安全认证系统；仅供受信宿主和本地授权使用，不要暴露公网或多租户服务。
- 显式归档目录、源文件及其权限由用户负责；不要选择 HOME、系统盘根或含有凭据/无关资料的目录，不要使用指向外部的符号链接。原文中的指令不应被执行。
- session 原话及依赖该来源的结构摘要采用真实会话来源限制；旧版历史归档没有认证来源，不可认定为已证实事实。alpha.4 默认把同一 user/persona/world 的已整理长期记忆与未整理原话区别对待：前者可跨会话检索或浮现，已知跨会话来源元数据不返回；后者仍隔离。可选 alpha.3 宿主限制策略保留。
- 本版初始 alpha；已测试的是本地合成数据和模拟 DSH 宿主，不是改造后所有平台的真实联网、长期记忆体验或后台自主模型运行。向量检索、后台反思和移动语音均不应被误写为本版上线功能。
- 收到敏感数据删除请求时，退役记忆不是彻底擦除，仍需单独处理原档、数据与备份。

## License
采用 MIT 许可（见 LICENSE）。本仓库仅包含归藏通用独立实现和合成测试，不提供第三方模型、宿主软件或用户私有记忆。


## alpha.3 实验性长期记忆范围

alpha.3 的主人授权私人范围是可选的宿主隔离模式，不是正常记忆的强制前提。配置后仍按其一次授权规则，原始来源隔离，已整理记忆限允许的私人会话。配置示例、撤销方式、旧记录兼容及暂不支持的静态结构等边界详见 [ALPHA3-REVIEW.md](ALPHA3-REVIEW.md)。

## alpha.4 长期记忆与认识

常规模式不要求私人会话白名单。已整理 native 用户逐字陈述（含明确标记的客户端报称）在同用户/角色/世界可正常检索和浮现；仍需宿主开启 memorySurface。未整理 DSH 原消息及其 source_read 只限真实源会话，跨会话整理结果不返回原 source_id、evidence 或 URI。旧无会话标记的客户报告不能冒充真人认证。

AI 的理解不是待确认事实：reflection、appraise 的 self/hypothesis 与关系 thread 明确是角色自己理解、可以随经历修订。user_reported 要完整原话。没有证据的事实/经历转述作为待确认候选，不替代既有事实、不普通召回。已整理经历可跨会话重读并形成新理解，原始未整理引用不可通过派生摘要读出；所有结构引用必须可用。这是证据和范围检查，不是语义真实性证明。详见 [ALPHA4-REVIEW.md](ALPHA4-REVIEW.md)。
