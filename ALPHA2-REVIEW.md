# Guicang 0.2.0-alpha.2 修复候选（未发布）
基线：公开 GitHub 491c5f19，alpha.1 的 17 个源文件逐一 SHA-256 已记录在 BASELINE.sha256。云端独立候选，未接用户私人库、未改个人插件、未提交/发布 GitHub。无模型/API 请求、无用户数据。
 
## 修复与行为收紧
1. 原话和来源。只有整条原始消息逐字相等（允许首尾空白归一化）的用户陈述可进入兼容 facts 视图；部分摘句（即使字面摘去“不”后相等）或转述存为 pending_confirmation，原始提案与证据保留但不参与普通检索、当前事实或浮现，不进入事实版本链。只有宿主 ingest_dsh 的真实 user 事件来源与整条原话同时满足时标 host_user_exact／confirmed_by_host=true。该标记指宿主所记录的用户陈述，不验证现实真假，宿主身份仍由宿主保证，不能暴露给不受信客户端。record(speaker=user) 只标 client_reported_exact；模型提交 confirmed 参数被 schema 拒绝，反馈 signal=confirmed 不改变来源/信任，也不强化使用权重。客户端逐字引用可以正常保存、显式回查，但不能替代任何宿主确认过的事实链、不能主动浮现。宿主引用仍保持原先的具体会话来源限制，未授权跨会话共享不会自动开启。
2. facts_current 输出 confirmed（确切宿主陈述）、candidates（待确认与客户端报称）、facts（仅为旧客户端兼容的逐字归属视图，**不等于确认**），每条包含 confirmation_status、source_attribution、confirmed_by_host、evidence_status。无键 fact/preference/commitment 也列出；无键不会自动修订，不保证识别所有矛盾。候选不遮蔽核验组，组内分页上限独立；旧库有错误的 trust=user 活跃记录只按读时判定列为待确认（直接历史回读标 claimed_trust、有效 trust=inferred），不自动删改或恢复其旧区间。当前必要的历史声明可能需用户核对再修订。
3. 时间区间使用 [valid_from, valid_to)，默认 now 与显式同时间统一，未来变更前旧版本仍有效；有先结束日期的旧版不会被拉长填满中间空档。包含仍有效的 superseded 版本，自动浮现同样检查有效区间；不允许弱候选改写已核验事实链。已发生在旧库的错误结束时间不能凭空复原，需依据备份/真实原文核对。
4. 即时本轮停止回忆的中文/英文关键词闸门在 DSH inbox/assemble、reunionSeed、旧版文件浮现入口以及 Python surface-context / surface 模式前执行；本轮聊法理解上下文也不注入。明确手动 search、显式历史读取不被禁止。自动检索去除常见“我很喜欢”等泛化前缀降低错误浮现；并不实现语义同义或所有中文改写，宁可弃答。
5. 记忆退役独立记录 recall_suppressions（新增长期元数据表，无物理删原文）。默认 related=true 抑制指定本条、同源记忆（可能含同一消息的其他话题）、直接链接/主观评价依据（episode_id 或 changed_by）；search/facts/surface/experience/inspiration、相关摘要均不应从这些结构关系再带回。thread_read 默认隐藏关联退役后的最新摘要且不回退旧摘要；用户明确要求回看时 include_suppressed:true，memory_get/source_read/context_pack 等明确历史入口仍能回读。related=false 只抑制指明的条目，后续显式扩展可以，不隐式缩小已抑制范围。自然语言“别再提...”不擅自做永久主题级改写，持久化需明确识别具体 memory ID 后调用 retire；这是直接结构关系屏蔽，不保证任意同义词、任意多跳/任意其他来源内容不被提及。退役不是删除权，原文、快照和备份另行处理。旧可选 injectRecall 文件浮现和常驻 Markdown 结构不是 SQLite 的召回层，当前本轮 stop 有闸门，但长期抑制并非自动改写这些源文；建议保持旧 injectRecall 默认关闭，旧源文需后续显式审核。通过本插件 retire 时聊天理解缓存失效；外部进程更改数据库后仍可能等原缓存刷新（原10秒周期），已生成的历史提示无法收回。

## 只读旧库审计
候选提供：
```
python python/server.py --data-dir /explicit/approved/copied-db --persona companion --user local-user audit-confirmation
```
使用独立 SQLite mode=ro＋query_only，不实例化 Memory、不创建表、不修改状态、不输出文本/源ID/个人记录，只输出该人/角色+shared/world范围内原生记忆的总数、确认状态与存储状态计数。默认用户/角色参数需核对，不能用默认值冒充全库。测试合成旧库 DB SHA-256 前后一致。实际个人库仍未执行；正在运行 WAL 的库应先由所有者批准使用一致性只读副本/备份，避免影响现役；审计不是修复或迁移。

## 验收
- alpha.1 原 5 Python + 4 Node，9/9 通过；新增9 Python+1 Node 定向初始失败合约在原版全部失败（含新接口缺失；核心行为确实先复现）。
- alpha.2 最终：17 Python + 6 Node，23/23（原9 + 新14）。原自动浮现正向 fixture 改为真正宿主 ingest，客户端报称不能自动浮现是刻意安全收紧，不是静默回归；同一会话来源边界仍生效。
- Python 真 CLI 跨进程，合成库测试原句与反向/截断否定、同键弱候选、旧库保守读、候选审计的文件哈希/无文本、未来和空档、无键事实、停止/泛化误触发、关联/只退役本条/跨角色隔离、显式历史与关联叙事。
- Node 实际 DSH apply → 原 JSONL producer → event-index → 真 Python CLI/SQLite → 宿主来源回查/保存 → 浮现正向与停止闸门，真实插件调用 retire 后聊天理解缓存失效；宿主事件、角色和数据均合成，未真实使用 DSH 或对话模型。
- 原始基线 17 文件复核哈希。版本候选 package.json/core.py 已标 0.2.0-alpha.2，npm test 执行两个 Node 测试文件。
- 本次仍未做默认历史索引策略、自检路径/数量 UX、fact_key 规范管理、中文同义改写召回质量基准、真实长期人格/模型/后台主动性、产线性能与实际个人旧库的审计/修复。不得将此描述为公开已发布或个人版已修。
 
## 改动文件
python/core.py、python/server.py、lib/stop-recall.js（新增）、lib/surface-memory.js、lib/index.js、lib/chat-understanding.js、lib/dsh-bridge.js、tests/test_memory.py、tests/test_alpha2.py（新增）、tests/alpha2-plugin.test.mjs（新增）、package.json、README.md、README.en.md。另有本报告与基线哈希文件，仅用于验收。


## 独立第二轮复审（实际反例）
对初版 alpha.2 再加入 5 项独立 Python 测试、2 项 Node 测试。初版 7/7 不通过，复审修正版通过全套 **30/30**（22 Python + 8 Node，原有 9 + 第一次新增 14 + 自复审新增 7）。
- 复合拒绝：“以后不要再主动提湖边散步”“别再让我想起湖边散步”“不要反复提”“请不要回想”等；同时验证普通自然查询正向命中。
- DSH 真实插件入口：本轮真正用户拒绝后，模型调用 search、experience、memory_get、source_read 不取数据；拒绝前已经启动的查询结果也不再交给用户当前模型，即使之后新轮取消暂停。追加同轮消息不解除，其他会话不受影响。
- Python experience 遇拒绝措辞直接弃答，非停止轮次的明确手动检索仍可用。
- 跨会话：原先原文已禁止直接读取，但 thread 摘要可携带原文。现在任一关联源不可见时隐藏整条摘要，include_suppressed 也不得越范围；同样检查 experience 附带线程与 chat-understanding。
- user_reported 感受必须完整复制来源文字，不能将“我一点都不害怕”裁成“害怕”。它仍是陈述/角色理解而非现实真值。
- 原有公开版以及私人版数据源未动。本地对话素材未用于这些测试。

边界：拒绝检测采用保守中英文规则而非全语义分类；停止轮次门控依赖受信 DSH 宿主的真实用户回合，独立 MCP 不自动感知用户当前消息，无从收回已发送进模型上下文的内容。静态 Markdown 不是动态召回层、不会修改原文或自动删备份。会话摘要只限制基于结构化会话来源的可见性；宿主/操作系统是认证边界，客户端转述并非安全凭据。当前不会自动把一个会话的宿主确认提升为另一个会话的长期共享，跨会话自动浮现较保守，这是尚待设计的明确授权能力。

## 第三次独立复审（Windows 实际 MCP 协议）

核对之前交付的压缩包 SHA-256 后在新目录解压。新增 6 项实际 MCP stdio 测试，握手、15 个工具发现与真实读写均实测；原候选 4 项失败，2 项正向边界原本已通过。修复后全套 36/36（28 Python + 8 Node）通过。

- 取消未来变更后重写新事实：修订号不再回到 1，旧事实与新事实不再重叠；不擅自恢复已退役版本或拉长旧时间区间。
- 全新事实键的 expected_revision 必须为 0 或省略；同一原文的明显时间修订不被误当重复写入。待确认提案不进入正式版本链，退役也不能越过证据等级。
- 会话隔离实测：跨会话不能直接取出原文或已确认事实，不能隐式把宿主原话提升为共享事实。当前作保守处理；显式授权长期记忆提升机制仍待设计，不应声称已经实现跨会话自动浮现。
- 修复 Windows 合成测试遗留 SQLite 连接关闭问题。未动个人原版、真实数据库、手机或 GitHub；全程无模型请求。
