# Changelog

## Unreleased

## v1.18.1 — 带已知限制的收敛发布

发布日期：待发布。本版带已知限制收敛发布，不宣称四端验收通过。详见 [v1.18.1 发布说明](docs/releases/v1.18.1.md)。

- Orca Dispatch 增加 Codex、Pi、Claude Code 的可选 Hook 适配，记录 Antigravity 原生配置，并支持将 Item 的关闭回执绑定到指定 Git 工作树（#271、#272）。
- 离线 fixture 回放与 trace 工具随包提供，不承载宿主验收或身份授权（#274）；TPlan 的两处测试规范化临时路径（#272）。
- Orca 1.4.329 下 Codex 原生绑定仍未验收；全局 legacy Hook 缺独立 decision 回执。`check-close` 仍为 FAIL，Orca Item 189 未关闭。

## v1.18.0 — Orca Dispatch 三层任务线目标保持

发布日期：2026-12-02。新增 Orca Dispatch skill，以三层任务线结构守住单一主 Item 和验收事实源。完整说明：[v1.18.0](docs/releases/v1.18.0.md)。

## v1.17.4 — 收件箱目标锚定

发布日期：2026-11-29。新增收件箱目标锚定（goal anchor）——会话级核心目标登记与回声提醒，并经模拟行为实验迭代修正。完整说明：[v1.17.4](docs/releases/v1.17.4.md)。

- **goal 子命令**（PR #265）：`goal set/show/rest/resume/complete` 把会话的核心目标登记到 `dispatch-local/goals/<session>.json`；可选 `--role` / `--duty` 带出一行职责（owner/worker 有 canonical 行，coordinator/freeform 只显示自填）。
- **done 回声**：处理掉本会话最后一条待处理交付、收件箱真正清空且目标仍开着时，done 输出提醒，并写明「没有待办时结束回合就是正确的等待方式，新反馈到达会自动开启新回合」（PR #265/#266）。
- **Stop Hook 附行**：本来就要拦截的回合末尾附当前会话的 active 目标与职责行；目标未完成本身永远不拦。
- **goal rest 必填恢复条件**（PR #266）：`rest --reason --wake`，恢复条件事件驱动优先；ROLE_DUTIES 职责行明确禁止一切主动轮询（wait_threads 盯线、sleep 巡查、定时自查）。
- 机制经模拟行为实验验证：开放式主线+反馈打断对照下，回声引导出 rest+wake+结束回合的正确行为链。
- TPlan runtime generation 保持 `1.7.0`。提供 plugins、skills 两份白名单归档及 `SHA256SUMS`。


## v1.17.3 — 会话角色边界与派工契约收敛

发布日期：2026-11-27。纯文档与派工契约收敛，零脚本、零 Hook 改动。完整说明：[v1.17.3](docs/releases/v1.17.3.md)。

- **两类默认角色**（PR #263）：Owner/Leader 守目标与规范、派工、验收、裁决；Worker（含只读审计席）在边界内执行、自证、回传一次。默认红线：Owner 不越位编码跑长测、派工确认后让出回合不轮询；平级 Owner 长委托不绑单轮义务。
- **首份派工单契约**：显式声明唯一反馈路径与触发条件，并在 strict / bounded 两档自决中二选一（默认 bounded，偏离写进交付偏差清单）；收件箱仅走上行，不拿 milestone 向下派工。
- **换人边界**：新会话仅用于报错、不可用或压缩后仍退化；上下文占用比例（如 75%）不是自动换人线，健康会话原会话压缩继续。
- Stop Hook 脚本与收件箱脚本均无改动。TPlan runtime generation 保持 `1.7.0`。提供 plugins、skills 两份白名单归档及 `SHA256SUMS`。

## v1.17.2 — 收件箱三步收敛与 Hook 安装指引

发布日期：2026-11-25。完整说明：[v1.17.2](docs/releases/v1.17.2.md)。

- **收件箱日常三步**（PR #261）：bind 登记义务、put 登记交付、done 处理后自动核销匹配义务；bind 默认接受 delivery/review/blocker，put 可省 --sender（默认 CODEX_SESSION_ID），list 和 obligations 省略 --task 可扫全仓；主会话处理完手上的批次即收口回合。
- **Hook 安装指引补全**（PR #260）：示例为自解析最新插件版本的合法 JSON 配置，新增确认信任与验证装好两步，CI 测试保证示例始终可解析。
- Stop Hook 脚本无改动。TPlan runtime generation 保持 `1.7.0`。提供 plugins、skills 两份白名单归档及 `SHA256SUMS`。

## v1.17.1 — 插话规则修复

发布日期：2026-11-24。修复版，不新增方法和规则。完整说明：[v1.17.1](docs/releases/v1.17.1.md)。

- **子会话立即通知**（#253 演练）：改目标、范围、共享接口或停止、接管时，子会话立即通知主会话一次，不等交付时再一并说。
- **派工单写明规则位置**：首份派工必写人类插话规则文件的位置，执行会话才知道有这套规则。
- **识别按条目不按回合**：真实拦截证据显示 Stop Hook 提示在同一回合里以 `HookPrompt` 条目出现，不能只看回合的 `turn_trigger`；识别改为逐条看宿主包装。
- TPlan runtime generation 保持 `1.7.0`。提供 plugins、skills 两份白名单归档及 `SHA256SUMS`。

## v1.17.0 — 人类插话规则与会话接管

发布日期：2026-11-24。完整说明：[v1.17.0](docs/releases/v1.17.0.md)；[人类插话规则](skills/codex-dispatch/references/human-interjection.md)。

- **插话识别与优先级**（#253）：靠宿主标注区分人类消息、会话消息与 Hook 提示；人类消息立即处理、不进收件箱、先于待处理交付、高于派工单。
- **默认继续与两类确认**：回答、范围内纠正、改目标、另起一事、保守理解、暂停接管六类默认行为；只有硬边界冲突或不可逆分叉才确认一次。
- **人类接管状态**：`dispatch_inbox.py takeover` / `release` 登记后，Stop Hook 和心跳不提醒、不拦截该会话，释放后恢复。
- **随附修复**：Hook 生效检测只认带真实 session_id 的 Stop 记录；非收件会话执行 done 退出码非零；Hook 拦截提示统一 `[dispatch-hook]` 前缀。
- TPlan runtime generation 保持 `1.7.0`。提供 plugins、skills 两份白名单归档及 `SHA256SUMS`。

## v1.16.0 — 交付收件箱与回发检查

发布日期：2026-11-24。完整说明：[v1.16.0](docs/releases/v1.16.0.md)；[收件箱与 Hook 说明](skills/codex-dispatch/references/inbox-and-hooks.md)。

- **串行交接**（#249）：首份派工写明回程、交付位置和收取方式；执行会话中断恢复后能找回待交付事项，交付后让出同一项工作；派新任务时等对方交出当前项；跨会话消息统一为“发送会话名：具体内容”。
- **交付收件箱**（#251）：交付先登记再唤醒主会话；事件指名收件会话，只能由它处理一次；主会话忙时只登记，做完当前工作再处理；有意暂缓的事件可以挂起。
- **回发检查**：可选的用户级 Stop Hook 按会话判断，提醒漏发的执行会话和有未处理交付的主会话，每个回合最多拦一次。派工时根据 Hook 实际运行留下的时间戳判断它是否生效；没有生效时，主会话挂一个心跳自动化，任务结束后删除。实测心跳到期时目标正忙，这次触发会被跳过，不会打断正在运行的回合。
- **接收确认**：发送后检查一次对方是否真正开始处理；目标会话出错时记为未执行，改走替代方案。
- TPlan runtime generation 保持 `1.7.0`。提供 plugins、skills 两份白名单归档及 `SHA256SUMS`。

## v1.15.0 — Codex Dispatch 与 TPlan 协同

发布日期：2026-11-18。完整说明：[v1.15.0](docs/releases/v1.15.0.md)；[协同与派工图解](docs/guides/tplan-and-dispatch.md)。

- 新增 Codex 专用 Dispatch：读取实际模型和推理档、比较含替补的整组方案、支持用户选择或自由修改，按确认范围派工。
- Codex 内的 TPlan 协同默认调用 Dispatch；A 保管原任务、授权和验收，B 先实现自测，固定版本交给 A 或独立审计方。长任务在约定的检查点核对方向，日常偏差随交付回写。
- TPlan runtime 为 `1.7.0`：可先登记派工，再凭原生回执绑定晚到的会话身份。已在途的 Mission 沿用原 writer。

## v1.14.0 — TPlan 多会话目标保持

发布日期：2026-11-18。完整说明：[v1.14.0](docs/releases/v1.14.0.md)。

- **主会话目标保持**：只有 A 启用 TPlan，B/C 通过普通会话交付和审查；A 按用户目标、职责和当前验收差距处理反馈，实际授权分工时按需启用协同，无需模式口令。
- **反馈与恢复**：保留焦点、稳定发送意图、重复/乱序回报处置、当前成果版本绑定和外部等待续接；连续返修按每项验收责任传递，Task、Mission 与恢复视图使用同一判定。
- **上次发行后的接口增量**：收录已合并的 Q1 只读查询、Q2 原子命令及结果、H1 可选人工控制内核和固定 Host 绑定。H1 的可信身份与存储权限由接入宿主提供，普通入口保持关闭。
- **验证**：工程独立审计、源 Agent 受控目标保持场景、普通 A/B/C 真实开发—审计—返修闭环均通过；真实宿主验收的原目标、职责和验收保持，当前反馈与验收缺口为零。
- **发行与升级**：TPlan runtime generation 正式定为 `1.6.0`；旧 Mission 使用原固定运行时，新 Mission 使用新版。ROI Beta 已停止维护及后续发布。提供 plugins、skills 两份白名单归档及 `SHA256SUMS`。

## v1.13.0 — Explain HTML V2 · 紧凑视图与主题适配

发布日期：2026-10-08。完整说明：[v1.13.0](docs/releases/v1.13.0.md)。

- **Explain HTML V2**：短稿编译器、Node（满足版本条件时）优先 / Python 确定性回退、callout/table/flow/sequence/progress 组件、源稿恢复与按块更新；默认宽图适配可用阅读宽度，原尺寸可切换，图形具文字兜底。
- **对话内交付**：ChatGPT 有 Visualizations / AppBlock 时，交互 HTML 必须经当前宿主组件直接显示；Codex 只使用实际可用的交互界面，其余环境保真降级；导出文件仅在明确要求时产生。准备出的 HTML payload 不是宿主回执。
- **视觉与主题**：信息密度更高的分区与组合图块、自动跟随系统明暗、支持真实宿主主题覆盖，深色模式改善正文、表格、状态和 SVG 对比度；保留用户覆盖与无 JavaScript 的基础可读性。
- **验证和范围**：原 18 次模型生成与独立评审证据保持；针对宽图修复及主题变化进行了浏览器检查。当前对话中原生展示的视觉/明暗效果获得用户认可；编译器逐字 HTML 的完整宿主调用与交互证据仍保留为跟进事项。TPlan 仍拥有状态/验收权，TPlan runtime generation 保持 `1.5.4`。本版不发布 ROI Beta，不启动树图/时间线等后续范围。

## v1.12.0 — Explain 人向交付与 TPlan 进展视图

发布日期：2026-10-06。完整说明：[v1.12.0](docs/releases/v1.12.0.md)。

- 根据用户后续裁决，将 Explain 设为 Mindthus 人向结果的默认交付 Skill：当前 Agent 使用正式入口，默认 clarity，增强模式按需；有效上下文复用、资源按需读取。八方法及路由入口直接链接 Explain，而不是仅继承表达合同。机器/精确格式、内部记录、短确认及上游权限保持，不新增独立 Agent、二次模型调用或固定重写循环。这是对早期 V1 接入策略的明确调整，不追认为原规格强制要求。
- 新增 `Explain / 解释与表达` 及 TPlan 进展视图。ChatGPT 上的 `--html` 已确认使用 **Visualizations / app_block** 作为首选对话内交互表面；它直接提交 raw HTML fragment，由宿主负责 sandbox/iframe-like 展示，不再走 HTML Code/Preview。TPlan 新增 `render_user_update.py --visualization` 与 `render_progress_view.py --format app-block`，从同一 `tplan.progress_view.v1` 生成 `variant=inline` 的 app_block payload，不写文件；`--inline-html` 仅保留为其他宿主的通用完整 HTML transport。只有用户明确要求保存、下载、导出、附件或交接文件时才持久化 `.html` artifact。Visualizations 是可选宿主适配器，不进入 Explain 核心依赖或判断/验收链。
- TPlan 新增可选 `work_plan` 与受控元数据写入，记录剩余估计、已声明前置和并行条件；估计更新不计为任务推进，未知、部分覆盖和不同单位分别保留。
- 新增文字、JSON 与离线 HTML 进展视图；普通聊天文本直接显示来源明确的进度条与剩余占比条，区间占比保留确定/不确定段而不取中值。HTML 首屏固定为整体进度、剩余工作与剩余工作占比，风险、阻塞、证据、依赖和估算依据保留在默认折叠的下钻区。对话内交互由宿主能力协商决定，可选适配器只负责表示层，不成为 Explain/TPlan 运行时依赖，也不再强绑下载 HTML；风险与主要阻塞点为可选信息，有当前来源时保留。展示不改变计划、验收或继续执行的授权。
- 同步 Explain 的插件/Skills 打包、调用示例与卸载清单；源码合同与打包检查不构成模型质量、token 收益或历史 benchmark 的新增证明。本节为未发布变更。

- 本版按当前 Stable 默认规则不发布 ROI Beta；提供 plugins、skills 两份归档与覆盖两份资产的 `SHA256SUMS`。TPlan runtime generation 仍为 `1.5.4`。

## v1.11.0 — Sol 6.1 减负优化

发布日期：2026-10-03。完整说明：[v1.11.0](docs/releases/v1.11.0.md)。

- 主要面向 Sol 6.1，降低不必要的 token 消耗：按剩余判断缺口选择方法，依据充分即停止选路；减少重复提示、伴随镜头和流程展开，WAE合并重复入口。保留重要判断、结构、引用、证据、权限与unknown处理。
- 主力仍使用 Sol 6.1 以下版本的用户，不建议仅为本次优化升级；旧版仍可使用。本轮没有建立旧模型的升级收益，不等于声明旧模型不兼容。
- RC01/后续候选40条真实回归全部交付，59/120次调用；执行端知晓分组核对38可用、P01两臂部分可用，未观察到新增关键质量回归。Sol 6.1/Astra输入token分别少16.9%/14.9%，主要来自减少读取；Astra会话耗时基本持平。这是相对RC01的单批结果，不是相对v1.10.1的直接统计，不宣称普遍质量、速度或金额ROI。旧44条及历史损失另行保留，见[回归报告](docs/internal/optimization/sol61-slim-v0/post-rc01-regression/REPORT.md)。
- 发布前修复TPlan入口的体积上限与决策脚本路径检查：仅压缩重复说明、补回现有脚本引用，判断/权限/未知处理规则保持；不把该文字整理追认为已跑过新的真实对照。
- Owner取消每次Stable必须同步发布ROI Beta的要求；本版不发布ROI Beta，既有Beta源码、标签和资产保留，后续按需单独安排。
- 提供Stable plugins、Stable skills及覆盖两份归档的 `SHA256SUMS`。TPlan runtime generation仍为1.5.4。RC01仅保留原标签，已撤下的RC Release不恢复。

## v1.11.0-rc.1 — RC01

快照日期：2026-10-03。tag：`v1.11.0-rc.1`；同日误建的 GitHub Release 已撤下，标签未移动。

[RC01 发布说明](docs/releases/v1.11.0-rc.1.md)

- 固定 #214–221 当前已测实现；本次只更新发行身份、说明及归档，不继续删除或改写方法。
- 精简入口重复要求和无条件伴随镜头；已有充分判断及产物可保留，缺口出现时才加载资源。保留结构、引用、证据、权限与unknown处理约束。
- 优化目标是保留质量、降低不必要的token，而非要求每份答案更聪明。Sol 6.1的15组同CLI配对输入token少8.1%，未观察到新增关键质量回归；Astra抽检因一例额外读取而输入更多，保留该不利结果。
- 44条真实路径已交付，执行端知晓分组核对42可用、P01两臂部分可用；4条无Mindthus对照亦可用，不将正确答案全部归因于方法。累计98次包括历史污染、未知与指定补试，不作无故障首发声明。
- RC01曾生成plugins/skills两份归档及校验和；Release撤下后只保留本地构建证据，不再作为可下载安装版。Latest Stable保持不变；本次不追加ROI Beta RC。Stable正式发行同步ROI Beta的既有规则不变，TPlan runtime generation仍为1.5.4。

## v1.10.1

发布 tag：`v1.10.1`

[发布说明](docs/releases/v1.10.1.md)

发布日期：2026-09-05

### TPlan Authority Integrity Bugfix

- 修复新 lifecycle `refs.evidence_ids` 只校验字符串形状、未在同一 Mission 事务边界解析真实证据的问题；缺失、跨 Mission、歧义重复和误填文件路径的 evidence ID 现在会在写入前失败，合法既有证据和同事务新增证据继续可用。
- 修复动态 `add_node --status active` 可产生 active 节点但 `active_task_id` 为空的问题；创建并激活现在复用 canonical activation，在一个逻辑事务中同步节点、游标和 lifecycle consequence。
- 修复 `continuation_authorization.authorized_action` 与实际 mutation 可机械矛盾的问题；`stop`、`mission_review`、`anti_spiral_audit` 不再能静默授权继续执行，普通 apply 与 Interaction Guard 授权路径共享同一 consequence validator。
- 修复 Mission 可在 success-critical 工作未完成、验收缺失或最新合格观察为失败时进入 `completed` 的问题；新完成事务必须满足所有 success-critical 节点完成且每个 Mission acceptance ID 的最新 qualified observation 为正。
- 评审中同时关闭旧 `write_mission()` 兼容写入和独立 trace append 对上述新约束的旁路；历史记录保持可读，不回写伪造证据或重新解释既有 pending transaction。

### 补充发布包：1.10.1 ROI Beta（GPT/Sol）

- Stable release 按默认规则同步提供 `v1.10.1-roi-beta` supplemental experimental asset。
- Beta 从精确 `v1.10.1` Stable shared core 组装并继承本版 TPlan authority-integrity 修复；ROI runtime delta 不新增能力，继续限定为 SRA-compatible ROI Thin Core、历史 ROI.2 3L5S Anti-Spiral correction、独立 identity / namespace 与 diagnostic 坐标。
- 本 patch 不新增 Beta-specific 自然唤醒率、相对胜率、真实任务收益或 Token ROI 声明。

### 兼容性、验证与发布资产

- 这是 `v1.10.0` 的向后兼容 Bugfix patch；SRA Proportionate Allocation 与 v0.4 合同保持不变，TPlan runtime generation 继续为 `1.5.4` / `mindthus-v1.5.4`。
- 修复分支 fresh-worktree 全套回归、Test Lifecycle、五布局 release pack 与 GitHub CI 已通过；补丁发布只追加版本面与打包校验，不重复另开资格验证。
- `v1.10.1` GitHub Release 提供 `mindthus-plugins-1.10.1.tar.gz`、`mindthus-skills-1.10.1.tar.gz`、`mindthus-beta-1.10.1-roi-beta.tar.gz` 与覆盖三份归档的 `SHA256SUMS`。

### Claim ceiling

- 四项修复关闭的是确定性 TPlan authority-integrity 缺陷，不等于已经通过真实 Codex App / Sol High 重跑证明类似约16小时执行过载不会再发生。
- 跨工作区续投/资源 tranche、Codex App Hook 激活可靠性和宿主原生 mutation prevention 仍由 #200、#146、#140 等后续议题负责；本 patch 不扩张这些边界。

## v1.10.0

发布 tag：`v1.10.0`

[发布说明](docs/releases/v1.10.0.md)

发布日期：2026-09-05

### SRA Proportionate Allocation

- 主线收敛为“保护目标成立的必要投入，再比较有意义投入的风险调整后边际价值”；长期、难量化和未知价值不等于零，SRA 比较任务投入而非人的价值。
- 新增 v0.4 输入与 `sra.proportionate.v1`：结构复杂度和校准成本分开，明确低后果、可逆且无污染的 Full 可以单视图，未知、高后果及污染场景保留双视图；旧 v0.3 输入/Run 保持原有策略与重放。
- 新增 canonical draft intake、checked Decision Card、completion criterion reference、精确冲突诊断与显式 rerank lineage；草稿不授予权限，卡片不是第二事实源，重排不继承旧判断或修改父运行。
- Single View 只减少不必要的第二次 Agentic 判断，不绕过资源、累计 Demand、依赖、Bundle、ceiling、authority 或 finalization 校验。

### 合同与维护收敛

- Schema 与接收结构合同统一；依赖满足与立即资源授权显式绑定。
- SRA / TPlan 大脚本按职责拆分，保持公共入口、事务/权限 owner 与运行时指纹边界。
- 测试生命周期清理只迁移有明确替代 owner 的重复保护，不以数量下降作为目标。
- 历史 benchmark per-call 材料从日常 HEAD 迁出；固定历史源仍由完整 inventory、immutable recovery ref 与 reference map 可恢复，不做 history rewrite。

### 补充发布包：1.10.0 ROI Beta（GPT/Sol）

- Stable release 按默认规则同步提供 `v1.10.0-roi-beta` supplemental experimental asset。
- Beta 从精确 `v1.10.0` Stable shared core 组装并继承本版 SRA 能力；ROI runtime delta 继续限定为 SRA-compatible ROI Thin Core、历史 ROI.2 3L5S Anti-Spiral correction、独立 identity / namespace 与 diagnostic 坐标。
- Beta-specific 自然唤醒率、相对胜率、真实任务收益和 Token ROI 未重新测量，因此不作新增模型质量或商业效果声明。

### 兼容性、验证与发布资产

- Stable package / plugin manifest 使用 `1.10.0`；TPlan runtime generation 继续保持 `1.5.4` / `mindthus-v1.5.4`。
- `v1.10.0` GitHub Release 提供 `mindthus-plugins-1.10.0.tar.gz`、`mindthus-skills-1.10.0.tar.gz`、`mindthus-beta-1.10.0-roi-beta.tar.gz` 与覆盖三份归档的 `SHA256SUMS`。

## v1.9.1

发布 tag：`v1.9.1`

[发布说明](docs/releases/v1.9.1.md)

发布日期：2026-09-05

### 版本定位

这是 `v1.9.0` SRA minor release 的兼容性 Bugfix patch。它不新增独立 Skill、route、
judgment owner 或 TPlan runtime generation，而是重建并收紧 SRA v0.3 的方法域与运行时合同，
使资源数量、Bundle、授权边界、证据权威和 Repair 行为保持一致。

### SRA v0.3 合同与完整性修复

- Lite / Full 共用明确的 resource contract；Full 对 Bundle、Allocation Ledger、Reserve、
  Outcome / Finalization 使用同一组可检查不变量。
- Challenge Projection 不接收当前路径、既有结论和沉没成本叙事；双视图比较会显式识别候选相同
  但资源数量、Bundle 或授权边界不同的结果。
- Allocation Ledger 同时校验单次与累计 Demand，关闭“当前投入已耗尽需求、下一批仍被授权”的
  反例。
- prepared-input anchor 必须来自完整 Trace 或完整 run cache；仅有 schema 的 `run.json` 不能作为
  Repair 依据。
- `run.json` 继续只是缓存；Trace 和 Agentic Judgment 保持权威。Prompt、Schema、Dispatch、
  Command、Receipt、Final Decision 与 Trace 的完整性失败都会阻断最终化。
- Repair 只重建派生产物，不改写 raw input 或 Agentic Judgment。

### 独立复验

- 在 `origin/main@1a48f70f` 上重新执行累计 Demand 与 prepared-input anchor 两个原始反例，
  两者均按预期被阻断。
- 完整 unittest、Test Lifecycle、`git diff --check` 与 Stable 全包构建通过。
- 验收只证明本版合同与门禁覆盖的行为，不声明新的自然唤醒率、模型质量或商业效果。

### 补充发布包：1.9.1 ROI Beta（GPT/Sol）

- Stable release 按默认规则同步提供 `v1.9.1-roi-beta` supplemental experimental asset。
- Beta 从精确 `v1.9.1` Stable shared core 组装并继承本次 SRA 修复；ROI runtime delta、独立
  identity / namespace 与历史 ROI.2 3L5S Anti-Spiral correction 保持不变。
- Beta-specific 自然唤醒率和相对胜率未重新测量，因此不作新增模型质量或 Token ROI 声明。

### 兼容性、验证与发布资产

- Stable package / plugin manifest 使用 `1.9.1`；TPlan runtime generation 继续保持
  `1.5.4` / `mindthus-v1.5.4`。
- `v1.9.1` GitHub Release 提供 `mindthus-plugins-1.9.1.tar.gz`、
  `mindthus-skills-1.9.1.tar.gz`、`mindthus-beta-1.9.1-roi-beta.tar.gz` 与覆盖三份归档的
  `SHA256SUMS`。

## v1.9.0

发布 tag：`v1.9.0`

[发布说明](docs/releases/v1.9.0.md)

发布日期：2026-09-04

### 版本定位

这是 1.x Stable 线的稀缺资源分配能力 minor release。新增独立
`SRA / Scarce Resource Allocation / 稀缺资源优先分配` Judgment Kernel，在多个已足够清楚的
候选争夺同一批时间、资金、人力、注意力、风险额度或机会窗口时，决定当前资源先投什么、
保什么、延后什么和停止什么。

### SRA Lite / Full

- Lite 是普通执行默认路径：只授权下一动作、下一份有意义的资源批次或一个明确检查点，并明确
  当前底座、投入上限、被挤出的工作与重新排序条件。
- Full 只在多个可行组合、多资源约束、固定投入门槛、重大承诺、方向变化或不可逆风险控制结果时
  展开主攻、支撑、维护、延后、停止与机动资源方案。
- 两档共享收缩—回补核心：先在目标门槛和风险底线不变时找到不能再删的底座，再决定下一份资源
  投向哪里；不使用通用加权分数或自动 ROI 计算器替代判断。
- Candidate Horizon Probe 防止当前任务占据全部视野；硬 Gate、可行组合和达标必要项先于
  ROI-style comparison。

### 上下文隔离与控制边界

- 普通、低风险、可逆的 Lite 使用一次 situated judgment；Full 或存在重要叙事污染时，使用互相
  不可见的 challenge / situated 两视角，只在 typed result 冲突时允许一次定向 reconciliation。
- Workflow 负责密封输入、结构比较、完整性检查和渲染；Agentic judgment 负责候选角色、组合、
  收缩、回补和最终分配；脚本不计算语义优先级或宣称分配正确。
- 既有结论、候选宣传、环境推断与沉没成本叙事不会进入去锚定挑战；真实目标、用户约束、权限、
  证据和执行状态仍保留在正确上下文层。
- TPlan 继续拥有 Mission identity、Pulse arbitration、继续授权和任务变更；本版没有增加全局
  `allocation_review` Hook，也没有改动 TPlan runtime generation。

### 行为验收与证据上限

- 24 个自然弱提示样本中，SRA 正例自然唤醒 10/12（83.3%），非 SRA 误触发 0/12；相邻方法归属
  8/8，直接任务保持休眠 4/4，需要可见动作的回答 19/20。
- 12 个显式独立 SRA 样本全部加载 SRA、达到最高量表等级并给出可见动作。
- 最终 SHA 上复放 ordinary Lite、polluted Lite、Full agreement、Full conflict 和
  evidence-insufficient 五类 Agentic 场景；冲突只协调一次，证据不足阻断最终化。
- 这些结果支持本版声明的发布阈值，不证明普适路由正确、最优 ROI、生产收入或长期转化效果。

### 补充发布包：1.9.0 ROI Beta（GPT/Sol）

- Stable release 按默认规则同步提供 `v1.9.0-roi-beta` supplemental experimental asset。
- Beta 从精确 `v1.9.0` Stable shared core 组装，继承完整 SRA Skill 和上下文隔离运行时；
  ROI Thin Core 只增加 SRA 资源竞争入口，并保留历史 ROI.2 3L5S Anti-Spiral correction。
- deterministic compatibility qualification 验证 exact shared core、SRA 包装面、薄入口边界、
  namespace isolation、strict runtime diagnostic 与 byte-reproducible archive。
- Beta-specific 自然唤醒率和相对胜率未单独测量，因此不作新增模型质量或 Token ROI 声明。

### 兼容性、验证与发布资产

- Stable package / plugin manifest 使用 `1.9.0`；TPlan runtime generation 继续保持
  `1.5.4` / `mindthus-v1.5.4`。
- compileall、Test Lifecycle、完整 unittest、Stable plugins/skills 与 ROI Beta 可复现构建
  全部通过后发布。
- `v1.9.0` GitHub Release 提供 `mindthus-plugins-1.9.0.tar.gz`、
  `mindthus-skills-1.9.0.tar.gz`、`mindthus-beta-1.9.0-roi-beta.tar.gz` 与覆盖三份归档的
  `SHA256SUMS`。

## v1.8.0

发布 tag：`v1.8.0`

[发布说明](docs/releases/v1.8.0.md)

发布日期：2026-08-21

### 版本定位

这是 1.x Stable 线的根因恢复语义 minor release。新增 `Root-Cause Replacement / 根因替换`
认知原语，补齐 Anti-Spiral 在停止局部修补之后的恢复动作；它是兼容性的能力新增，不是
新的独立 Skill、root-cause finder 或 mandatory refactor。

### Root-Cause Replacement

- 根因与 canonical owner 已有证据确认后，优先通过 delete / rewrite / equal-replace 直接
  替换错误规则，并同步移除由旧模型产生的冗余 exception、fallback 或 override。
- canonical mainline 直接描述目标行为、有效状态、controller、contract 和成功路径；真实
  boundary / veto / safety / authority 继续使用明确禁止性语言。
- 根因仍是假设时先服从 Evidence / Claim Ceiling；明确局部 bug 继续按局部根因修复，不把
  本原语解释成大范围重构许可。

### 方法链与 Runtime 接入

- Anti-Spiral 继续负责刹车，Root-Cause Replacement 只接管根因确认后的 recovery shape。
- WAE 在 evidence-confirmed controller mismatch 后重写正确 owner；迁移 adapter 只服务真实
  外部 contract 或 staged migration，并需要 removal condition。
- TVG 遇到错误 canonical model 时先退出 value-gain loop，稳定上游后再恢复强化。
- `using-mindthus` 不新增 judgment owner；`before-continue` primitive activation 增加
  Root-Cause Replacement reminder，但 checker 继续保持 `shape_only`，不判断真正根因。
- 保留 v1.7.0 WAE Ownership Closure 与 v1.7.1 competitive-frame / Visible Translation
  Boundary，不回退现有判断能力。

### 补充发布包：1.8.0 ROI Beta（GPT/Sol）

- Stable release 按默认规则同步提供 `v1.8.0-roi-beta` supplemental experimental asset。
- Beta 从精确 `v1.8.0` Stable shared core 组装；历史 ROI.2 runtime shape 与单句 3L5S
  Anti-Spiral correction 保持冻结。
- 新增 2292-byte RCR-compatible Thin Core：证据确认 canonical rule / owner 错误后直接替换
  canonical logic、移除旧例外，以肯定式 mainline 表达正确行为，同时保留真实 veto；明确
  局部 bug 继续局部 Debug。
- compatibility qualification 验证 exact shared core、非声明 delta 同源、namespace isolation、
  strict runtime diagnostic 与 byte-reproducible archive。OCI 节点无 Codex API credential，
  fresh `gpt-5.6-sol / xhigh` matched calls 返回 401，故本版不宣称新增模型质量或 Token ROI 证据。
- source tag：`v1.8.0-roi-beta`；asset：`mindthus-beta-1.8.0-roi-beta.tar.gz`。

### 兼容性、验证与发布资产

- Stable package / plugin manifest 使用 `1.8.0`；TPlan runtime generation 继续保持
  `1.5.4` / `mindthus-v1.5.4`。
- compileall、Test Lifecycle、完整 unittest、Stable plugins/skills build 均通过后发布。
- `v1.8.0` GitHub Release 提供 `mindthus-plugins-1.8.0.tar.gz`、
  `mindthus-skills-1.8.0.tar.gz`、`mindthus-beta-1.8.0-roi-beta.tar.gz` 与覆盖三份归档的
  `SHA256SUMS`。

## v1.7.1

发布 tag：`v1.7.1`

[发布说明](docs/releases/v1.7.1.md)

发布日期：2026-08-18

### 版本定位

这是 1.x Stable 线的小型判断质量 bugfix patch。它不新增方法、route 或 judgment owner，
而是修复 competing-frame pressure 可能过弱、判断停在“双方都对”，以及内部抽象直接泄漏到
用户可见表达的问题。

### Competitive-frame convergence

- `Pressure Surface Check` 在真实竞争框架仍未收敛时，构造真正可能获胜的 strongest
  counter-frame，再找一个会改变 verdict / evidence / action / stop / handoff 的 decisive
  discriminator。
- 结果立即交还原有 Stable owner；不复制 Frame Fitness、Whole Elephant、Decision Context、
  Evidence / Claim Ceiling 或 EDSP 的职责。
- malformed binary 继续先由既有 framing/EDSP 重构；证据已经不对称时不强迫双向对称；
  direct / deterministic / preference 任务继续直接执行。

### Visible Translation Boundary

- 内部可以保留 `weight / target function / discriminator` 等抽象表示，但用户可见答案必须
  翻译成具体选择、损失、条件、证据或行动。
- 典型表达从“文字锐度敏感程度相对于 5K 溢价的权重”改为“5K 多花的钱，值不值得换更锐的文字？”。
- 不新增 mandatory question 或新的输出模板。

### 证据与兼容性边界

- #152 当前会话 P0/P1/C-lite 是 protocol-debug evidence；独立 P2 仍未完成，本版不声称
  已获得独立行为增益证明。维护者决定先作为最小 bugfix 发布，冻结 holdout 保留为后续验证。
- Stable package / plugin manifest 使用 `1.7.1`。
- **TPlan runtime generation 保持 `1.5.4` / `mindthus-v1.5.4`。** 本 patch 不修改 Mission
  runtime fingerprint。

### 补充发布包：1.7.1 ROI Beta（GPT/Sol）

- Stable release 默认同步提供同版本 ROI Beta，除非该版本发布前显式声明例外；v1.7.1 未声明例外。
- ROI Beta 从冻结的 `v1.7.1` Stable core 重新组装，因此继承 competing-frame convergence、
  Visible Translation Boundary、WAE Ownership Closure 与其余 shared-product-core 能力。
- runtime delta 继续限制为资格验证过的 ROI.2 `using-mindthus` 薄入口、单句 3L5S
  Anti-Spiral correction、Beta identity / namespace 与 runtime diagnostic 坐标。
- 源码 tag：`v1.7.1-roi-beta`；资产：`mindthus-beta-1.7.1-roi-beta.tar.gz`；不自动迁移，
  不自动发布 marketplace。

### 验证与发布资产

- compileall、Test Lifecycle、完整 unittest、Stable plugins/skills build 均通过后发布。
- GitHub Release 提供 `mindthus-plugins-1.7.1.tar.gz`、`mindthus-skills-1.7.1.tar.gz`、
  `mindthus-beta-1.7.1-roi-beta.tar.gz` 和覆盖三份归档的 `SHA256SUMS`。

## v1.7.0

发布 tag：`v1.7.0`

[发布说明](docs/releases/v1.7.0.md)

发布日期：2026-08-09

### 版本定位

这是 1.x Stable 线的 WAE 方法能力 minor release。它把 WAE 从第一层 control assignment
扩展为条件性的 `Ownership Closure / 所有权闭合`：只有在 delegation 可能继续携带会改变
结果的 semantic choice 时才向下检查，不把普通 WAE、执行重试或代码深度变成额外 Loop。

### WAE Ownership Closure

- 新增 `Ownership Closure` 条件模式：第一层 Owner 分配后，必要时继续检查 delegation
  boundary 是否仍有未归属的 result-changing semantic choice。
- 新增 `Semantic Ownership Leakage`：名义 semantic owner 已经存在，但 helper、adapter、
  mapper、generator 等下游仍需自行解释业务语义或从多个合理结果中选择。
- 新增 `Mechanical Boundary` 停止条件：结构化输入完整、允许输入下行为唯一、不再需要领域
  判断、机械验证足够且未知输入 fail-closed 时，必须停止 refinement，保留 Workflow 控制。
- Evidence 只在真实 runtime 暴露 semantic remainder 时重开 closure；syntax error、错误
  placeholder、timeout 等已明确语义下的 implementation defect 只是 execution repair。
- Ownership 跟随 semantic choice，而不是 implementation depth。

### Acceptance-first 与方法边界

- #149 先冻结 OC-01～OC-08 验收场景，再修改 WAE；覆盖普通 WAE 不误触发、隐藏语义泄漏、
  Mechanical Boundary 停止、Evidence reopen、执行重试负例、TPlan 边界、跨领域泛化和
  unknown-input fail-closed。
- WAE 没有新增 Mission、Task、checkpoint、recovery、persistent ledger、Schema 或新 Gate。
- TPlan 继续负责长任务 runtime state、ordering、blocker、checkpoint、recovery 与 resumption。
- `wae-fidelity-v0.1` 不新增无条件必填字段，因为 Closure 是条件动作。

### 补充发布包：1.7.0 ROI Beta（GPT/Sol）

- ROI Beta 从冻结的 `v1.7.0` Stable core 重新组装，因此继承本版 WAE Ownership Closure
  以及此前 Judgment Trace、Case Export、`case-prep`、Test Lifecycle 和 TPlan 能力。
- 运行时差异继续严格限制为经资格验证的 `using-mindthus` ROI.2 薄入口、一条 3L5S
  Anti-Spiral 句子、Beta identity / namespace 与 runtime diagnostic 坐标。
- 发布源码 tag 为 `v1.7.0-roi-beta`；package、marketplace、cache 与 skill namespace 均为
  `mindthus-beta`。它是 supplemental experimental asset 和受限实验入口，不是
  `v1.7.0 Stable` 的替代版，也不触发用户安装、配置或工作流的自动迁移。

### 兼容性与运行边界

- Stable 插件和发行包 manifest 使用 `1.7.0`。
- **TPlan runtime generation 保持 `1.5.4` / `mindthus-v1.5.4`。** 本版没有修改 TPlan
  runtime fingerprint files；不能仅因 Stable 版本升级就让既有 Mission 失配。
- 本版不把 Ownership Closure 描述成通用 Agent Loop，也不声称 casebook 本身证明跨模型
  判断质量。

### 验证与发布边界

- 运行 compileall、Test Lifecycle validator、完整 unittest、Stable plugins/skills 构建与
  strict runtime fingerprint。
- ROI Beta 必须从同一冻结 Stable core 重组，并通过 composition、namespace isolation、
  reproducible archive 与 shared-capability 一致性验证。
- `v1.7.0` GitHub Release 提供 `mindthus-plugins-1.7.0.tar.gz`、
  `mindthus-skills-1.7.0.tar.gz`、`mindthus-beta-1.7.0-roi-beta.tar.gz` 和覆盖三份资产的
  `SHA256SUMS`。


## v1.6.0

发布 tag：`v1.6.0`

[发布说明](docs/releases/v1.6.0.md)

发布日期：2026-08-06

### 版本定位

这是 1.x Stable 线的判断可观测性、案例准备和测试治理 minor release。

本版不新增判断方法，而是把已有判断、benchmark 和 TPlan 运行事件整理成可验证、可复核、
用户控制的案例材料，并为后续真实案例分析和测试治理建立基础设施。它不引入集中遥测、
自动案例上传或自动 benchmark admission。

### Judgment Trace v1.1

- 新增 `mindthus.judgment-trace.v1.1`，同时保留 legacy
  `mindthus.judgment-trace.v1` 的读取兼容。
- decision delta 从布尔值升级为 `true / false / unknown`，避免把“没有评估”错误写成
  “确认没有变化”。
- 新增 comparison basis、comparison reference 和关键字段来源标签，区分 runtime
  observation、evaluator label、author annotation、inferred 与 unknown。
- judgment benchmark runner 为每个已评分案例输出独立 Trace 和 JSONL 索引。
- Trace 只记录可观察判断事实和有限标签，不记录完整 prompt、完整 answer、原始对话或
  private chain of thought；结构通过也不代表判断正确或具有因果价值。

### Case Export v1

- 新增本地、用户主动触发的 `mindthus.case-export.v1` 案例包和 validator。
- 默认排除完整 prompt、完整 answer、附件、任务日志、环境变量、凭据和私有文件内容。
- 显式文本摘录必须单独选择并确认经过人工检查和脱敏；常见 private key、token、Bearer
  credential 和密码形态会被阻断，潜在身份信息会产生复核 warning。
- 导出和分享保持为两个独立动作；manifest 始终要求
  `review_required_before_share: true` 和 `automatic_upload: false`。

### case-prep

- 新增显式工具 skill `case-prep`，不进入 `using-mindthus` 的被动判断 owner 路由。
- Judgment 模式自动包装 Judgment Trace v1.1 与 Case Export v1。
- Benchmark 模式可从归档 run 的 bounded response/score 记录重建案例，无需用户手工编写
  Trace 或 summary，也不会默认复制完整 prompt/answer。
- TPlan 模式输出独立的 bounded `tplan.case-packet.v1`：只包含 Mission/active path 摘要、
  一个分析焦点、少量 evidence brief、runtime provenance 状态、从同一原子只读 snapshot
  派生的 Pulse-compatible view，以及可选 Judgment Trace。
- TPlan 案例不会复制完整 Mission、任务树、`evidence.jsonl`、step logs、
  `execution_trace.jsonl` 或 telemetry payload；存在 pending Mission transaction 时
  fail-closed，不自动恢复或修改 Mission。
- 新增 collection 批量入口，支持直接请求
  `/mindthus:case-prep 导出当前所有mindthus相关案例`。agent 识别并去重当前会话中的
  bounded Judgment、benchmark 和 TPlan 候选，逐个按原合同生成案例，再封装为一个
  `mindthus.case-collection.v1` 集合压缩包；集合不会生成 mega-trace，并会重新验证所有
  嵌套案例。

### Test Lifecycle Management

- 新增 `tests/test-lifecycle-registry.json` 和 `scripts/check-test-lifecycle.py`。
- 每个 `tests/**/test_*.py` 文件必须恰好属于一个 lifecycle group，并声明 owner、保护的
  invariant、suite role、运行成本和 lifecycle 状态。
- 区分 `active_gate`、`active_regression`、`historical_guard`、
  `candidate_consolidate`、`candidate_archive` 与 `obsolete`。
- 完成第一波实际清理：将 v0.9 历史 guard 与当前 release assertion 分开，移除一条重复
  public-doc test method 和两条错位版本断言，同时把替代覆盖收束到 packaging、release
  boundary 和 fidelity contract owners；没有为减少数量而删除唯一历史证据。

### 补充发布包：1.6.0 ROI Beta（GPT/Sol）

- ROI Beta 从冻结的 `v1.6.0` Stable core 重新组装，继承 Judgment Trace v1.1、
  Case Export v1、`case-prep`、case collection、Test Lifecycle 和现有 TPlan 能力。
- 运行时差异仍严格限制为经资格验证的 `using-mindthus` ROI.2 薄入口、一条 3L5S
  Anti-Spiral 句子、Beta identity / namespace 与 runtime diagnostic 坐标。
- 发布源码 tag 为 `v1.6.0-roi-beta`；package、marketplace、cache 与 skill namespace 均为
  `mindthus-beta`。它是 supplemental experimental asset 和受限实验入口，不是
  `v1.6.0 Stable` 的替代版，也不触发用户安装、配置或工作流的自动迁移。

### 兼容性与运行边界

- Case Export v1 可以携带 Judgment Trace v1.1 或 legacy v1。
- Python 3.10 的 runtime config 读取增加受限 fallback；CI 继续使用 Python 3.11。
- 插件和发行包 manifest 使用 `1.6.0`。
- **TPlan runtime generation 保持 `1.5.4` / `mindthus-v1.5.4`。** 本版没有修改 TPlan
  runtime fingerprint files；不能只因为发行版号升为 1.6.0 就让既有 v1.5.4 Mission
  被判 incompatible。

### 验证与发布边界

- 覆盖 Judgment Trace v1/v1.1、Case Export、case-prep 的 judgment / benchmark / TPlan /
  collection 四种模式和 Test Lifecycle registry。
- 验证 Codex plugin、Claude Code plugin、Claude portable、Codex portable 和 OpenCode
  portable 五种布局，以及 strict runtime fingerprint。
- 发行包排除 tests、`docs/internal`、缓存、日志和 bytecode。
- `v1.6.0` GitHub Release 提供 `mindthus-plugins-1.6.0.tar.gz`、
  `mindthus-skills-1.6.0.tar.gz`、`mindthus-beta-1.6.0-roi-beta.tar.gz` 和覆盖三份资产的
  `SHA256SUMS`。
- 本版不声称 Trace 能证明判断正确、隐私扫描能证明匿名、collection 中所有候选都值得进入
  benchmark，或 Test Lifecycle 已完成大规模测试删除。

## v1.5.4

发布 tag：`v1.5.4`

[发布说明](docs/releases/v1.5.4.md)

说明：这是 1.x Stable 线的 TPlan bugfix patch。它修复 #146、#147、#148 中暴露的
Codex Hook 遥测激活、缺失遥测展示和 Mission 重入恢复判断问题；不新增方法论，补充发布
`v1.5.4-roi-beta` ROI Beta experimental asset，也不声称历史 Mission 可被自动补齐。

### 补充发布包：1.5.4 ROI Beta（GPT/Sol）

- ROI Beta 从冻结的 `v1.5.4` Stable core 重新组装；它共享本次 #146、#147、#148 修复，
  但只替换薄的 `using-mindthus` 入口和一条已经资格验证的 3L5S Anti-Spiral 句子。
- 发布源码 tag 为 `v1.5.4-roi-beta`。它与 `1.5.4 Stable` 的关系是同一冻结产品核心上
  的受限实验入口；使用独立的 `mindthus-beta` package、marketplace、cache 与 skill
  namespace，不是 `1.5.4 Stable` 的替代版，不触发用户安装、配置或工作流的自动迁移。

### #146：Codex App / CLI Hook 遥测接入

- TPlan Codex 遥测新增 fail-closed 激活生命周期：生成 binding 后必须通过
  `hooks/list` 证明精确 source 被枚举、四个 handler hash 可信且 enabled，才允许
  App/CLI Hook 写入。稳定 dispatcher 的 Hook 定义不再携带 Mission/session；
  宿主 registry 负责 session→Mission 代次路由，因此后续 Mission 不会反复改变
  已授权 hash。coverage `v0.2` 分别记录 App/CLI build、user/project source、
  `source_absent`、`source_not_enumerated`、`needs_trust`、`disabled`、
  `binding_mismatch`、`callback_unpaired` 与 `observed`；cleanup 仅移除 TPlan handler，
  保留无关 Hook，并同步清除 host binding 与误导性 sidecar；默认 cleanup 保留稳定
  dispatcher，只有无其他绑定且显式请求时才卸载。
- 审计返修后，hook generator 的 binding state、coverage sidecar 与 dispatcher registry
  通过单入口提交：在写入 Mission sidecar 前先预检 session 是否已属于其他 Mission，失败时
  原 binding、coverage、registry 和旧 session 路由保持不变。

### #147：缺失遥测数据的简化输出

- TPlan 执行图 Standard 视图会按实际 lifecycle/cost 覆盖生成呈现密度：未采集的
  LLM、脚本、工具、等待与 Token 字段不再逐节点重复，而是收束为一条 Mission 级
  遥测覆盖说明；partial 改称“已观测执行窗口”，snapshot-only 改称结构快照。
  Audit 继续保留所有通道状态与诊断原因，JSON `v0.9` 保留完整原始合同并新增
  `presentation_density`。

### #148：TPlan 重入恢复判断

- TPlan 重入恢复预检把残留 Mission 发现与继续授权分开：旧 runtime/shared-context
  只产生候选；即使 objective 和 acceptance evidence 完全匹配，也必须显式提交
  `resume_existing` disposition 与 rationale。缺少当前意图、终态、`requires_human`、
  stale context 或 runtime provenance 异常都会阻止静默续跑；初始化入口会拒绝
  未处置候选。显式处置先持久化 decision receipt，再按 Mission/narrative/evidence/
  trace 内容摘要原子复核并应用到旧 runtime；输出同时给出 freshness、blocker 与人话解释。
- 审计返修后，re-entry runtime snapshot 在同一个 Mission 锁内读取
  Mission/narrative/evidence/trace，并用同一批 bytes 计算内容摘要；assessment 期间新增的
  blocker 不会被 CAS 误认为已经审查。

### 发布边界

- `v1.5.4` GitHub Release 提供 Stable plugins、Stable skills、ROI Beta experimental asset
  与覆盖三份压缩包的 `SHA256SUMS`。

## v1.5.3

发布 tag：`v1.5.3`

[发布说明](docs/releases/v1.5.3.md)

说明：这是 1.x Stable 线的 TPlan 真实性与运行时边界 patch。它修复时间轴把不完整
观测窗口写成精确 Mission 时间、正式写入口没有统一运行时来源检查，以及 Codex 遥测在
状态、关联、隐私与 hook 协议上的缺口；不新增方法论，也不回填历史 Mission。

### #141：时间线真实性

- `partial` 和 `snapshot_only` 生命周期不再生成未经证实的 Mission `started_at`、
  `finished_at` 或 `elapsed_ms`；若能显示已观测窗口，会明确标注为 `observed_trace`。
- 时间树严格重放生命周期与终态，缺失或不一致 trace 维持降级状态，不能由成本 span
  或零值“修复”为精确数据。

### #142：正式写入口 provenance 前置检查

- 新 Mission 固定创建它的 runtime fingerprint；所有正式 Mission mutation、evidence、
  trace、step log、archive、interaction guard 和遥测 sidecar 在写入前统一验证。
- 旧 Mission 仅可在第一次非 guard 写入时显式 adoption；已知不兼容 runtime 会在修改
  canonical artifact 前失败。`runtime_doctor.py` 用于排查重复或过期安装。

### #143：状态、关联、隐私与 hook 协议

- `requires_human` 的恢复 cursor、trace 事务时间和终态校验保持一致；SubAgent 仅记录为
  非加性执行 envelope，不会变成或篡改 Mission 任务树。
- Codex telemetry 采用显式 session/thread-to-Mission binding、成对 lifecycle 关联、去重和
  capability/degradation sidecar。它只保存匿名关联、类别、数值时长/用量与允许元数据，拒绝
  工具参数、输入输出、prompt、response 等原始内容。

### 补充发布包：1.5.3 ROI Beta（GPT/Sol）

- ROI Beta 从冻结的 `v1.5.3` Stable core 重新组装；它共享本次 #141、#142、#143 修复，
  但只替换薄的 `using-mindthus` 入口和一条已经资格验证的 3L5S Anti-Spiral 句子。
- 发布源码 tag 为 `v1.5.3-roi-beta`。它与 `1.5.3 Stable` 的关系是同一冻结产品核心上
  的受限实验入口；使用独立的 `mindthus-beta` package、marketplace、cache 与 skill
  namespace，不是 `1.5.3 Stable` 的替代版，不触发用户安装、配置或工作流的自动迁移。

### 发布边界

- `v1.5.3` GitHub Release 提供 Stable plugins、Stable skills、ROI Beta experimental asset
  与覆盖三份压缩包的 `SHA256SUMS`。

## v1.5.2

发布 tag：`v1.5.2`

[发布说明](docs/releases/v1.5.2.md)

说明：这是 1.x Stable 线的可靠性 patch。它吸收并收敛了 LoopX 对比后确认值得修复的
三项 TPlan 运行问题：交互不应劫持既有 Mission、长时间无状态变化仍应给出低频可见反馈、
以及执行结果不能被未验证的遥测或写回伪造。它不新增方法论，也不要求迁移既有 Mission。

### #134：Bounded Interaction Guard

- 把中途插入的用户消息与既有 Mission 的控制权分开：有能力的 host 可在 continuation
  boundary 强制守卫；没有对应 hook 的 host 则显式降级为提示词合同，而不假装具备硬阻断。
- safe-stop、operator resume 与 completion 的状态转换都有可验证的边界，避免“为了回复一条
  消息”把执行目标整个切走。

### #135：Quiet no-op 可见进度

- 连续两次无状态变化可以保持安静；第三次起以低频 heartbeat 提醒用户任务仍在推进，
  同时避免每次轮询都制造无意义噪声。

### #136：Validated Outcome Attribution

- 将执行证据的观测、校验与 Mission outcome 写回分离；未被验证的遥测、重复事件或错误
  owner 归属不能把 Mission 标成已完成或已交付。
- 新增的报告字段为兼容性扩展；证据不足时宁可标为未知或拒绝写回，不虚构成功结果。

### 发布边界

- `v1.5.2` GitHub Release 同时提供 Stable plugins、Stable skills 和 Codex ROI Beta
  experimental asset，并附 `SHA256SUMS`。
- ROI Beta 继续是独立命名空间的实验包；本次仅将其共享核心推进到相同的 `1.5.2` 修复点，
  不把它升级为默认安装路径。

## v1.5.1

发布 tag：`v1.5.1`

[发布说明](docs/releases/v1.5.1.md)

说明：这是 1.x Stable 线的可靠性与交付修复发布。它保留完整的
`using-mindthus` 入口和全部正式方法合同，作为需要稳定显式调用、完整被动认知原语
覆盖或跨模型一致性的基线；不把 ROI Beta 的有损唤起策略带入 Stable。

### 新增：TPlan 执行过程图与终局交付

- 完成 TPlan Mission 时，终局交付合同现在要求生成实际执行报告和 SVG 执行过程图，
  并把两条链接放进最终回复；渲染失败必须显式说明，不能以“已完成”掩盖缺图。
- Stable 不以“更少 token”作为唯一目标：当任务需要完整方法入口、可预测的被动唤起
  或跨模型的保守行为时，继续使用这条完整基线。

### 新增发布包：1.5.1 ROI Beta（GPT/Sol）

- 从本 release train 起，除了完整的 Stable 包，还会提供一个可独立安装的 ROI Beta 包。
  它不是第二次产品发布，也不改变 Stable 的默认地位；两者共享相同的 1.5.1 产品核心。
- 背景是 `gpt-5.6-sol` 这类高能力工程模型已能直接完成大量清晰、低风险、事实充分的
  任务。完整方法入口在这些任务中未必改变行动，却可能增加输入 token 与等待时间。
- ROI Beta 仅把 `using-mindthus` 收缩为薄的共同判断底座，允许一部分不改变行动的被动
  方法/认知原语不被唤起，以换取更低的加载开销。需要完整召回、跨模型一致性，或召回损失
  会改变决策时，应使用 Stable。
- 它只面向高能力 Codex / GPT-Sol 的受限实验场景；不自动迁移用户安装、配置或工作流，
  也不把有限样本的成本改善解释成所有模型或任务的普遍收益。
- 每个 release train 先冻结并验证 Stable，再基于该冻结 commit 装配并验证 ROI Beta；二者
  分别以可复现源码 tag 固定，但未来若获授权，只对应一个 1.5.1 GitHub Release 和两份发布包。

### TPlan 运行可靠性修复

- Mission 生命周期持久化失败可恢复，trace、evidence 与 Mission 状态不再静默分叉。
- 成本树按全局 leaf-most owner 归属 usage，避免跨投影和嵌套 agent turn 重复计费。
- durable sync 收窄到生命周期 journal，保留恢复保证而不为每条高频事件支付完整 fsync 成本。

### 安装与 TVG 图谱可靠性

- 发布包内 Python helper 会把自身对应的共享 runtime 提升到 `sys.path` 首位，不再依赖外部 `PYTHONPATH`，也不受同名外部包遮蔽。
- Atlas 标签 manifest 绑定源图 digest、尺寸、顺序与区域；选择板拒绝错图、越界、重排和 TOCTOU 不一致。
- Atlas trace v2 补齐 direct-delivery 状态和证据分类；仓库示例明确为 deterministic structural fixture，不冒充真实模型或审美证据。

### 验证与发布边界

- #125、#127、#126 按顺序修复并分别经过独立只读复审。
- 使用本地完整测试、双 release-pack 构建及隔离安装/回滚验证替代已停用的付费 GitHub CI。
- `v1.5.1` GitHub Release 同时提供 Stable plugins、Stable skills 和 Codex ROI Beta
  experimental asset，并附 `SHA256SUMS`。

## v1.5.0

发布日期：2026-07-19

[完整发布日志](docs/releases/v1.5.0.md)

说明：这是 1.x Stable 线的功能增量版本。它把 TPlan 的真实执行/成本树和 TVG 的
Profile 保真视觉图谱工作流带入正式发布，但不改变 `using-mindthus` 的可靠调用边界，
也不发布仍在探索中的 2.x ROI.2 Beta。

### TPlan 真实执行与成本树

- 新 Mission 使用追加式 `execution_trace.jsonl` 记录生命周期和脱敏成本事件；它不替代
  `evidence.jsonl`，也不保存 prompt、response 或原始 transcript。
- 新增 host-boundary model observer、traced command 和 sanitized span ingestion，明确区分
  `host_measured`、`platform_reported`、`inferred` 与不可得测量。
- 新增 `compact`、`standard`、`audit` 三种执行树视图；完整拓扑、局部 trace、旧 Mission
  snapshot 都有显式覆盖状态，未知成本保持未知。

### TVG Profile 保真视觉图谱

- 将通用影视画面导演控制收敛为 canonical `cinematic-visual-direction` Profile，并把
  巨物压迫规则降为可选 `colossal-pressure` 场景适配器；旧路径继续作为兼容入口。
- 新增 Profile 保真的 `9 -> 3 -> 9` 图谱探索、稳定 `Rnn-Eyy` 标识、可见 lineage、
  evidence hash、search freeze、delivery audit 与 finalization evidence。
- 图谱脚本只标注、拼板和校验确定性事实；审美选择和退出判断仍由 agent / 用户负责。

### 发布边界

- 显式调用 `using-mindthus` 或具体 skill 仍是可靠主路径；host 自然唤起仍是 best-effort。
- issue #109 的可复现实验进入仓库测试证据，但 tests、内部设计、benchmark 与运行记录不进入 release pack。
- ROI.2 仅确认为 2.x Beta 演进线；本版不创建 2.x tag、Release 或安装资产。

### 验证

- `python3 -m unittest discover -s tests -p 'test_*.py' -q`
- `python3 scripts/build-release-pack.py --package plugins --out /tmp/mindthus-release-plugins-check --force`
- `python3 scripts/build-release-pack.py --package skills --out /tmp/mindthus-release-skills-check --force`

## v1.4.6

发布日期：2026-07-14

[完整发布日志](docs/releases/v1.4.6.md)

说明：这是一次把 TVG 高级 Profile 案例和发布包产品完整性收束到一起的 release。显式调用
`using-mindthus` 或具体 skill 仍是可靠主路径，host 自动唤起仍是 best-effort，不构成自动唤起认证。

### TVG-Profile 高级案例

- `docs/methodologies/tvg.md` 现在明确指向四层 `cinematic-colossal-realism` 高级包，补回最高级、最复杂的 TVG-Profile 用法。
- 案例面向电影级出图的 prompt packet 与图像 review，不是邵氏 / 胡金铨等风格型影视案例的重复，也不声称任何图像模型稳定复现某种电影风格。
- release pack 携带 profile、四层运行资源、示例记录和确定性 support scripts；脚本仍不能替 TVG 判断美学成功、Profile 成熟度或退出。

### Codex 插件主题图标

- Codex plugin manifest 改用可审查的 SVG visual assets。
- composer icon 自带浅色底，避免深色主题下透明底黑线消失。
- 增加 `interface.logoDark`，让 Codex 在深色主题使用深色底、浅色线条的 Logo。

### 验证

- `python3 -m unittest discover -s tests -p 'test*.py' -q`
- `python3 scripts/build-release-pack.py --package plugins --out /tmp/mindthus-release-plugins-check --force`
- `python3 scripts/build-release-pack.py --package skills --out /tmp/mindthus-release-skills-check --force`

## v1.4.5

发布日期：2026-07-13

[完整发布日志](docs/releases/v1.4.5.md)

说明：这是一次可靠性与产品合同 patch release。它不新增方法、不改变 Mindthus 的核心
定位，也不把未通过的自动唤起研究包装成能力升级；主要变化是把诊断研究中可复用的部分
收回到更轻、更明确、更容易安装和验证的正式产品面。

### 产品收敛

日期：2026-07-13

本轮结束公开题库驱动的 activation / prompt 参数研究，把诊断成果收敛成产品合同。公开
50 场景结果仍是 `1.447 < 1.5`，Mindthus 仍未通过认证；`latest.md` 不再描述一个活跃的
V5 certification campaign。

- README 明确显式调用 `using-mindthus` 或具体 skill 是可靠主路径，host 自然唤起仅为
  best-effort，不构成正确性保证。
- 完成 #101：公共方法文档保留方法、边界和语义效果；direct-load、validator、fallback、
  trace 与输出形状义务留在 `skills/*` runtime surface。
- 新增 10–20 个自然任务的 real-use validation 入口；真实任务无需强造评分，记录判断变化、
  返工、额外负担、伤害和重复机制，只对重复问题立项。
- 选择性带回通用 timeout bytes 解码修复和插件图标；不带回未通过独立证据门的 semantic
  triage 研究 runtime。
- 旧诊断 issues 按“完成 / 部分交付 / 停止研究”重新归档；诊断完成不再被表述为问题已解决。

### 高频入口与发布包

- `using-mindthus/SKILL.md` 从 11,224 bytes / 1,094 words 收敛到 7,193 bytes /
  900 words；高频 preload 只保留介入边界、定框审计、定义权裁决、方法路由、执行影响和
  停止条件，详细语义改为 conditional resources。
- Frame Fitness 明确为 `frame-risk AND execution impact` 才运行；触发后必须记录
  `routing_decision`，避免既过度审计又丢失路由结果。
- 七份条件原语文档被镜像进 Claude plugin、Claude skills、Codex plugin、Codex skills
  和 OpenCode skills 五种发布布局；打包测试验证改写后的 fidelity 链接真实可达。
- Codex plugin 增加正式图标与 logo；通用 timeout bytes 解码修复进入公开代码。

### 评测与边界

- 公共 50 场景 fixture、runner、双层误唤醒口径和历史 artifacts 保留为可复查证据，
  但不进入 release pack，也不构成自动唤起认证。
- V4 treatment positive mean 仍为 `1.447 < 1.5`；register-hints、semantic triage 和
  后续 shadow 实验只作为诊断路线记录，未成为 v1.4.5 的生产承诺。
- “SKILLS 本质是提示词”与 4K/5K 判断场景的有效改进保留在 Whole Elephant、Decision
  Context、Definition Authority 和首句落锤合同中；不依赖题号 matcher。

### 验证

- `python3 -m unittest discover -s tests -p 'test_*.py' -q`
- `python3 scripts/build-release-pack.py --package plugins --out /tmp/mindthus-release-plugins-check --force`
- `python3 scripts/build-release-pack.py --package skills --out /tmp/mindthus-release-skills-check --force`
- 五种发布布局的入口 SHA 与条件资源链接通过独立复核。

## v1.4.4-diag diagnostic milestone

日期：2026-07-08

说明：`v1.4.4-diag` 是诊断 tag，不是正式 GitHub Release；不发布 release asset，
README 安装入口仍停留在 v1.4.3。本轮把 #91 之后的公开 50 场景基准、v2 -> v5
热更新实测、V5 targeted validation、register-hints 诊断收束到 main，作为外部审计
可复查的测量里程碑。

本轮最重要的结果不是“过线”，而是把测量口径变硬：V4 公开 full 50-case treatment
positive mean 为 `1.447`，仍低于 `1.5` 公共目标；target/disputed 三次重跑测出
`0.467 / 0.600 / 0.667` 的噪声带，因此较小单轮波动不再被解释为已证实进步。
V5 register-hints 诊断在 9 个 public no-load target 上以 host-style hint 达到
expected-owner-loaded `1.000 / 1.000 / 1.000`，但这是干预式诊断，不是自然唤起，
也不是 certification candidate。

### 诊断与证据

- 新增 public 50-case bidirectional judgment fixture、benchmark 文档、CLI runner
  split generate/judge 记录，以及 v3/v4 空 HOME 运行 artifacts。
- 新增 V5 certification protocol，强制区分 final-answer false wake-up 与
  runtime-event false wake-up，并记录 owner-fidelity、required-visible-action、
  first-sentence lock、anti-mush 与 over-forced-verdict 指标。
- 新增 V5 target trigger register 与 `--v5-register-hints` 诊断模式，用于验证
  register + host hint 是否可作为机械 activation carrier。
- `docs/benchmarks/latest.md` 定格为：register-hints 是最新诊断证据；V4 full
  50-case 仍未过线；certification blocked pending natural activation,
  #17 loaded-action repair, and an independently owned shadow set.

### 边界

- `v1.4.4-diag` 不声明 Mindthus 已通过公共基准，不替代正式 release pack。
- V5 中保留的 3L5S/EDSP/SELA/MPG wording clauses 标记为未验证、待机械化替代；
  它们不计入 certification progress，除非后续 repeat telemetry 显示移动超出噪声带。
- #91 按“部分交付”处理：题库、runner、artifacts、latest surface 已落地，但认证仍被
  自然唤起、#17、独立 shadow set 阻断。

## v1.4.3

发布日期：2026-07-06

[完整发布日志](docs/releases/v1.4.3.md)

说明：本版替代并吸收已撤回的 v1.4.2。它包含 v1.4.2 的 Whole Elephant / Decision Context / Aspect Ownership / MPG Scalar Unpack 架构收束，同时补上方法引用与方法激活边界：读取某个方法作为验收 rubric，不等于当前任务由该方法主导。

v1.4.2 GitHub Release 已撤回，不再作为安装入口。用户应直接使用 v1.4.3。

### 吸收自 v1.4.2 的内容

- Whole Elephant 收束为 `Compact Semantic Triad / 三根硬支柱`：`canonical_object / result_controller / misdirection_if_local_wins`，用于锁定完整对象、结果主控和局部真相获胜后的优化偏移。
- 新增 `Contrastive Consequence Probe / 后果对比探针`：比较 `local_frame_wins` 与 `whole_object_wins` 后的行动方向，避免局部正确反复施压后接管定义权。
- 新增 `Decision Context Calibration / 决策语境校准`：处境化判断先确认决策者、时点、目标函数和可接受损耗，再判断哪个框架拥有当前判断权。
- 新增 `Aspect Ownership Matrix / 切面主导权矩阵`：多个横切原语同时触发时，只允许一个 `judgment_owner` 主导首句判断，其他切面降级为约束或支持。
- 新增 `MPG Scalar Commitment Unpack / MPG 标量承诺显影`：把买不买、留不留、要不要继续等压缩承诺显影为 `mainline / carrier / path_volatility / exposure / commitment`，只做 MPG 路由输入，不替 MPG 下结论。
- `docs/methodologies/shared-primitives.md` 拆成轻索引，复杂原语细节移入 `docs/methodologies/primitives/`。
- Whole Elephant 独立 validator 与 `using-mindthus` 集成 validator 共用 `scripts/primitives/whole_elephant_validator.py`，减少 validator drift。

### 修复

- `using-mindthus` 新增 `Method Reference Boundary / 方法引用边界`：日志取证、会话核验、方法使用确认等任务可以参考方法规则，但当前 `judgment_owner` 仍由任务对象决定。
- 新增 MPG-AQM 会话取证负测：确认“某会话是否启用了 MPG-AQM”应走 evidence/session forensics，不应声明当前任务由 MPG 主导。
- 保留并验证 TVG 外部审查边界：普通 release/code/log review 不因 `review / audit / check` 词面触发 TVG，除非存在 active TVG loop 和 bounded artifact value-gain target。

### 工程

- `skills/mpg/SKILL.md` 瘦身到 10KiB 以下，把完整说明留在 `resources/methodology.md`。
- `using-mindthus` 增补 `## Boundaries` 层级；入口预算调整为 11KiB / 1100 words，避免为了硬压 10KiB 删除关键路由锚点。

### 边界

- 本版不关闭 #85；#85 继续跟踪真实会话中 `reference/rubric read` 与 `method activation` 的边界表现。
- 本版不新增独立 skill，也不改变 TVG/MPG 的真实适用场景。

### 验证

- `python3 -m pytest -q`
- `python3 -m unittest tests.test_mpg_contract tests.test_mindthus_router_contract tests.test_sela_contract -v`
- `python3 -m pytest tests/test_packaging_docs.py tests/test_method_layering_contract.py -q`
- `python3 scripts/build-release-pack.py --package plugins --out /tmp/mindthus-release-plugins-check --force`
- `python3 scripts/build-release-pack.py --package skills --out /tmp/mindthus-release-skills-check --force`

## v1.4.2

发布日期：2026-07-06

[完整发布日志](docs/releases/v1.4.2.md)

撤回说明：v1.4.2 GitHub Release 已删除，内容已并入 v1.4.3；不要使用 v1.4.2 作为安装入口。

说明：本版把 v1.4.x 的“防局部正确冒充整体”继续收束到更稳的工程形态：Whole Elephant 不再靠堆字段维持判断，而是以 `canonical_object / result_controller / misdirection_if_local_wins` 三根硬支柱为主线；同时新增 Decision Context Calibration、Aspect Ownership Matrix 和 MPG Scalar Commitment Unpack，减少多切面平均、处境化判断漂移和 MPG 唤醒不足。

### 新增

- 新增 `Decision Context Calibration / 决策语境校准`：当答案会随决策者、时点、目标函数或可接受损耗改变时，先锁定当前决策语境，再判断谁更有定义权。
- 新增 `Aspect Ownership Matrix / 切面主导权矩阵`：多个横切原语同时触发时，只允许一个 `judgment_owner` 主导首句判断，其他切面降级为约束或支持，避免“各打五十大板”。
- 新增 `MPG Scalar Commitment Unpack / MPG 标量承诺显影`：把“买不买、留不留、要不要继续”等单点承诺显影为 `mainline / carrier / path_volatility / exposure / commitment`，只改 MPG 路由输入，不替 MPG 下结论。
- 新增 `skills/using-mindthus/resources/calibration-pairs.yaml`，把 v1.4.1 的 SKILLS/prompt reduction 校准样例结构化为内部示范资源。
- 新增 `docs/methodologies/primitives/` 第一阶段拆分：把 Whole Elephant、Frame Fitness、Decision Context、Aspect Ownership、MPG Scalar Unpack 等高复杂原语从 `shared-primitives.md` 中拆出。

### 修复

- 重构 Whole Elephant 为 Compact Semantic Triad / 三根硬支柱，并加入 Contrastive Consequence Probe / 后果对比探针，减少 guardrail 变成新 judgment center 的风险。
- 消除 Whole Elephant 独立 validator 与 `using-mindthus` 集成 validator 的 drift：CLI wrapper 和 integrated validator 共用 `scripts/primitives/whole_elephant_validator.py`。
- runtime 日志脚本现在追踪 calibration pairs、primitive checker、Whole Elephant validator、using-mindthus validator 和 runtime helper 文件，严格模式会检查 tracked file 是否缺失。
- release pack 显式携带 split primitive docs、calibration pairs 和共享 Whole Elephant validator。

### 边界

- 本版不关闭 #83；#83 继续跟踪剩余小原语的全量拆分。
- 本版不新增独立 skill，也不把 Whole Elephant 变成默认入口。
- `MPG Scalar Commitment Unpack` 是 support primitive，不是新的战略判断方法。
- `Decision Context Calibration` 不抹掉事实边界，只决定当前处境下哪个事实或框架拥有判断权。

### 验证

- `python3 -m pytest -q`
- `git diff --check`
- `python3 scripts/build-release-pack.py --package plugins --out /tmp/mindthus-release-plugins-check --force`
- `python3 scripts/build-release-pack.py --package skills --out /tmp/mindthus-release-skills-check --force`
- `python3 scripts/log-mindthus-runtime.py --strict`

## v1.4.1

发布日期：2026-06-29

[完整发布日志](docs/releases/v1.4.1.md)

说明：本版是 v1.4 输入定框审计的强化发布。它把真实有效的“先审题、后回答”提示词纪律回灌进 `using-mindthus`，并补上解释权、主导承载和系统主体三类校准，减少 agent 被局部正确、专业口吻或实现层事实带偏后继续自洽的风险。

### 新增

- `using-mindthus` 明确输入审计第一任务：先判断用户是否把问题带到错误层级，再回答。
- 输入审计输出顺序补齐为 `true_question -> implicit_premises -> local_validity_and_layer_shift -> reframed_question -> formal_answer`，并新增 `leading_point` 识别。
- 新增 `scripts/log-mindthus-runtime.py`，可输出 repo、本地 marketplace 和 Codex cache 的 sha256、mtime 与关键 marker，用来确认热更新是否真正生效。

### 修复

- 强化 `Explanatory Authority Check / 解释权校准`：局部正确不自动拥有整体解释权。
- 强化 `Dominant Carrier Check / 主导承载校准`：先判断当前对象真正由什么机制承载，避免把辅助机制误当主体。
- 强化 `System Subject Check / 系统主体校准`：当对象是系统时，先判断主稳定性来自 workflow、state、gate、evidence、authority 还是模型局部推理。
- release pack 现在携带 runtime diagnostic script，Codex / Claude Code 插件包可直接用于版本指纹核验。

### 边界

- 本版不针对某个 skills/prompt 示例作弊；新增规则必须服务通用定框、解释权和系统主体判断。
- 本版不声明已稳定达到 95+ 行为水平；SKILLS/prompt reduction 实测显示，连续 scope correction 下仍可能退回局部正确。
- 本版不把输入审计扩展成所有任务的模板；低风险、事实足够、直接执行类任务仍直接做。
- runtime 日志脚本只证明文件版本、hash 和 marker 是否一致，不证明模型一定按规则执行。

### 验证

- `python3 -m unittest discover -s tests -q`
- `git diff --check`
- `python3 scripts/build-release-pack.py --package plugins --out /tmp/mindthus-release-plugins-check --force`
- `python3 scripts/build-release-pack.py --package skills --out /tmp/mindthus-release-skills-check --force`
- `python3 scripts/log-mindthus-runtime.py --strict`

## v1.4.0

发布日期：2026-06-29

[完整发布日志](docs/releases/v1.4.0.md)

说明：本版把 Mindthus 的入口判断能力正式提升为公开版本面：`Frame Fitness Check / 定框适配检查` 作为认知原语进入总纲，并在 `using-mindthus` 中落地为 `Input Framing Audit / 输入定框审计` 强约束入口协议。它解决的是 agent 容易被局部正确、带有倾向性的输入、实现层真相或单一证据信号带偏的问题。

### 新增

- `Frame Fitness Check`：新增局部框架适配检查，用来判断当前 framing 应保留、限定、重构，还是因证据不足阻断。
- `Input Framing Audit`：`using-mindthus` 在方法路由前支持结构化输入审计，包含 `true_question`、`packed_premises`、`layer_risks`、`frame_status`、`reframed_question` 和 `routing_decision`。
- primitive activation manifest 增加 `output_shape`、`frame_status_values` 和 `routing_effect`，让 runtime support 能暴露形状约束，但不替代 agentic judgment。

### 修复

- README 整体叙事从“方法工具箱 / 选对刀”升级为“先纠偏、再路由”：强调 Mindthus 能帮助 AI 避免被局部正确和带有倾向性的输入带偏。
- 明确 `Framing-risk signals, not keyword rules`：关键词只是高置信线索；没有关键词但出现打包结论、层级偷换或局部机制冒充整体解释，也应触发。
- 明确边界：没有 frame-risk signal 不触发；没有执行影响就省略；用户价值、偏好、审美和风险姿态是判断约束，不能被当成偏见抹掉。
- primitive validator 增加 `routing_effect` schema 约束，要求 key 与 `frame_status_values` 对齐，同时保持 shape-only，不判断语义正确性。

### 边界

- 本版不新增 `frame` 或 `anti-sycophancy` 独立 skill。
- 本版不把输入审计变成所有任务的强制模板；清楚、低风险、事实足够的任务仍直接执行。
- 本版不允许输入审计替代证据获取、领域事实或正式方法分析。

### 验证

- `python3 -m unittest discover -s tests -v`
- `git diff --check`
- `python3 scripts/build-release-pack.py --package plugins --out /tmp/mindthus-release-plugins-check --force`
- `python3 scripts/build-release-pack.py --package skills --out /tmp/mindthus-release-skills-check --force`

## v1.3.0

发布日期：2026-06-27

[完整发布日志](docs/releases/v1.3.0.md)

说明：本版把 Mindthus 最近三条相关改动收束成一次统一 release：plugin startup context 新增轻量 Activation Router，WAE 被收窄到 agentic-system control-boundary，TVG 的 exit audit 被收回到 TVG loop 内部。它因此更适合记作一次 minor release，而不是零散 patch。

### 新增

- Claude Code plugin 增加轻量 activation router `SessionStart` hook：只提醒 hard judgment point 时优先考虑 `mindthus:using-mindthus`，清楚低风险任务直接做，事实不足先补证据；它不是强制流程，也不复制 Superpowers Brainstorm。
- Codex plugin `defaultPrompt` 同步为同一套 activation router 语义的短版，用于提高 Mindthus 在 hard judgment point 场景的唤醒概率；Codex 端文案保持在 128 字节以内，避免被插件加载器忽略。

### 修复

- WAE 路由边界收紧为 agentic-system control-boundary mismatch：没有 agentic system，不进 WAE；没有 controller mismatch，也不进 WAE。普通概念边界、组织责任、产品分类或 issue 粒度问题不再被 WAE 吸走。
- TVG exit audit 明确收回为 TVG loop 内部退出判断，不再因为用户说了 audit / review / check 就被外部化为通用审计路线；release、code、workflow、factual、method、strategy 和 requirement-boundary 审计按对象路由。
- tplan 术语和 runtime 合同同步收口：`artifact_value_gain` 是 decision hook，不是 Mission Pulse `next_gate`；新增负测锁住这条边界，避免把 TVG 内部动作误接到 Mission mutation 路径。

### 边界

- Mindthus 不 vendoring Superpowers Brainstorm，也不占用 Superpowers 命名空间；设计/创意/行为变更等需要展开需求的任务仍推荐搭配 Superpowers Brainstorm。
- 如果上游已有 brainstorming / design workflow，Mindthus 不重复需求澄清，只在剩余问题属于 hard judgment point 时介入。
- 本版关闭的是 `#64`、`#65`、`#66` 这组三联边界修复，不宣称 `#50` 的 wake-up lift 已完成真实 replay 级行为认证。

### 验证

- `python3 -m unittest discover -s tests -v`
- `git diff --check`
- `python3 scripts/build-release-pack.py --package plugins --out /tmp/mindthus-release-plugins-check --force`
- `python3 scripts/build-release-pack.py --package skills --out /tmp/mindthus-release-skills-check --force`

## v1.2.0

发布日期：2026-06-24

[完整发布日志](docs/releases/v1.2.0.md)

说明：本版把 Mindthus 从单一 skills-pack 分发，扩展为 Codex / Claude Code 可识别的插件产品壳，同时保留 `skills/` 作为唯一行为源码。推荐安装入口是 GitHub Release 里的预构建 release pack；plugin mode 使用 `mindthus-plugins-1.2.0.tar.gz`，skills-pack mode 使用 `mindthus-skills-1.2.0.tar.gz`。Codex 新增 `codex-plugin/mindthus` release artifact；Claude Code 继续使用既有 plugin artifact；OpenCode 继续使用 skills-pack，不用 command、hook 或 custom tool 模拟 native skills。插件里的提示只是一句 router-only 纪律，不是强制 startup hook。

### 新增

- Codex plugin packaging：release builder 新增 `codex-plugin/mindthus/`，包含 `.codex-plugin/plugin.json`、同源 `skills/`、公开 methodology docs、license 和 release scripts。
- Claude Code plugin 文档化：明确 `claude-code/claude-plugin/` 是插件模式，Claude Code plugin mode 使用 `/mindthus:using-mindthus` 这样的命名空间；personal skills mode 仍是 `/<skill>` 或自动调用。
- README 安装说明改为 release-pack-first：plugin mode 下载 `mindthus-plugins-1.2.0.tar.gz`，skills-pack mode 下载 `mindthus-skills-1.2.0.tar.gz`；源码 clone 只作为开发者 fallback。
- Codex plugin release pack 新增 `.agents/plugins/marketplace.json`，使 `codex plugin marketplace add <release>/codex-plugin` 后可以直接 `codex plugin add mindthus@mindthus`。
- 轻量 router-only 指引：Codex plugin metadata 可以注入一句路由纪律，提醒战略判断、结构歧义、路径波动、控制边界和产物价值厚度问题优先用 `using-mindthus` 选择最小充分方法；清楚低风险任务直接执行。

### 修复

- Codex plugin 的 discoverable `skills/` 目录只包含真正的 skill；共享 runtime support 放在 plugin root 的 `_runtime/`，避免 `skills/_runtime` 被识别成缺少 `SKILL.md` 的伪 skill。
- release packaging tests 增加 Codex plugin manifest、artifact cleanliness、OpenCode plugin 缺省不生成、以及 plugin / skills-pack 文档边界检查。
- release packaging 改为插件包和 skills 包分离：Codex + Claude Code 插件合在 `mindthus-plugins-1.2.0.tar.gz`；Codex + Claude Code + OpenCode skills-pack 合在 `mindthus-skills-1.2.0.tar.gz`。
- release pack 不再携带 methodology 文档图片等二进制大图资产；图文版文档保留在 GitHub 仓库和官网文档入口。

### 边界

- OpenCode 继续使用 skills-pack。当前不发布 `opencode-plugin/`，因为 OpenCode plugin API 尚未验证能原生贡献 `SKILL.md` skills；不会用 hook、command 或 custom tool 模拟 native skills。
- plugin packaging 是 distribution shell，不是 skills fork。`skills/` 仍是唯一行为源码。
- router-only 指引不能替代事实补充、证据约束或 agentic judgment，也不能强制低风险确定性任务进入 Mindthus。

### 验证

- `python3 -m unittest tests.test_packaging_docs -v`
- `python3 -m unittest discover -s tests -v`
- `python3 scripts/build-release-pack.py --package plugins --out /tmp/mindthus-plugins --force`
- `python3 scripts/build-release-pack.py --package skills --out /tmp/mindthus-skills --force`
- Codex plugin validator passed for generated `codex-plugin/mindthus`.
- Claude Code strict validation passed for generated plugin and marketplace.
- Codex CLI smoke passed: temporary marketplace add / list / install enabled `mindthus@mindthus-smoke`.

## v1.1.2

发布日期：2026-06-23

[完整发布日志](docs/releases/v1.1.2.md)

说明：本版把 TPlan 的长任务回顾控制面正式收束为 `Snapshot / Pulse / Gate`：脚本只观察运行时状态，Pulse 只把可观察信号路由到既有 Gate，真正的继续、反螺旋、回路、选择、Mission Review 或停止仍由 Gate 和 agentic judgment 决定。它也补上 router wake-up 认证门槛，避免薄样本或缺桶样本冒充行为提升证明。

### 新增

- TPlan Mission Pulse：新增只读 `mission_pulse.py` 路由面，输出 recent evidence summary、active task log summary、evidence-link lint、review trigger candidates、winning / suppressed candidates、arbitration trace 和 shape findings。
- TPlan Snapshot / Pulse / Gate 文档：公开方法页补齐当前实现口径，明确 routine checkpoint 只停留在 Snapshot；同路径继续、第三次局部触碰、弱 evidence delta、负反馈、blocker / surprise、shared risk、branch cleanup、freeze / handoff / stop 等事件才进入 Pulse。
- Mission Pulse 场景回放：新增并固化 routine checkpoint、same-path continuation、Anti-Spiral third touch、feedback loopback、blocker Mission Review、shared risk health check、branch selection、requires-human stop、无 active task runtime integrity 等多场景测试。

### 修复

- Pulse 仲裁模型从零散场景判断收束为统一候选模型：Candidate Collection -> Candidate Shape Validation -> Gate Arbitration -> Pulse Output -> Gate。低优先级候选保留在 `suppressed_candidates` 和 `arbitration_trace`，避免信号被静默丢失。
- Anti-Spiral runtime gate 现在由 active task logs 中的 `object_id` touch count 和 additive layering 信号触发，第三次触同一局部对象会路由到 `anti_spiral_audit`。
- Lite Mission narrative state 与 runtime state 同步，避免轻启动后的恢复说明和机器状态脱节。
- Router wake-up A/B runner 增加 `minimum-pairs` 与 overuse stress 桶覆盖门槛：known / holdout / real-use replay 低于最小 paired routing moments 不允许认证，overuse 缺 direct、missing-evidence、deterministic、`tvg` 或 `3l5s` 桶也会失败。

### 边界

- Pulse 不是 health score、pass/fail verdict、语义判断中心或 mutation authority。`next_gate=continue` 也不能绕过高影响 review、authority 或 stop 边界。
- Anti-Spiral 不替代正常调试；明确 failing test、明确报错和机械验证进展仍可沿因果链修复。它拦的是没有新证据、只靠局部补丁和加层冲动继续的循环。
- Router certification gate 只防止 claim 过强；它不声明低频方法 wake-up lift 已被真实 replay 证明。

### 验证

- `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.tplan.test_mission_pulse -v`
- `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.tplan.test_mission_health_pulse_experiment -v`
- `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.tplan.test_continuation_authorization_ab_simulator -v`
- `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests.test_router_wakeup_ab_runner -v`
- `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_*.py'`
- `python3 scripts/build-release-pack.py --out /tmp/mindthus-v1.1.2-check --force`

## v1.1.1

发布日期：2026-06-17

[完整发布日志](docs/releases/v1.1.1.md)

说明：本版把最近两波 agent runtime 改动收成一个小版本：TPlan 增加 Mission 级共享记忆文件和启动前身份预检，Mindthus router 增加 SELA / MPG / EDSP 的低频方法唤醒 canary。它们都服务同一个目标：让 agent 在长任务和方法选择时少丢上下文、少被高频默认路径吸走。

### 新增

- TPlan Mission Shared Context Memory：在项目级 `.tplan/shared_contexts/` 下保存 Mission 共享记忆 Markdown，路径形如 `.tplan/shared_contexts/tplan_mission_shared_context-<mission_id>.md`。`preflight_mission.py` 在启动前区分 `continue_existing`、`create_new` 和 `needs_agentic_selection`，`init_lite.py` / `init_mission.py` 可以加载或创建对应 context。
- Router wake-up canary：`using-mindthus` 增加 `SELA`、`MPG`、`EDSP` 的轻量唤醒探针，并在 `AGENTS.md` 中明确 `3L5S` 不是默认判断归宿，避免结构歧义、战略系统/局部取舍和主线承载问题被高频方法吸收。
- 新增 router wake-up A/B 分析脚本、fixture、实验设计和弱提示校准记录，用于后续比较 baseline / treatment 的 positive wake-up recall、skip precision、execution impact、adjacent absorption 和 overuse 风险。

### 边界

- `source_contexts` / `derived_from` 只是新 Mission 的背景记忆和来源关系，不继承旧 Mission 的 acceptance authority；脚本只做路径、字段和 preflight shape 检查，不判断两个 Mission 是否语义相同。
- 这次 canary 不声明已经证明低频方法唤醒率显著提升。已完成的 known set 和 weak-cue v1 pilot 都触发 baseline-ceiling，说明当前样本没有足够区分度；后续需要真实 replay 或更间接的多轮边界样本继续认证。

### 验证

- `python3 -m unittest discover -s tests -v`
- `python3 -m unittest tests.tplan.test_mission_shared_context tests.tplan.test_mission_shared_context_agent_simulator tests.tplan.test_skill_contract -v`
- `python3 -m py_compile skills/tplan/scripts/*.py scripts/router-wakeup-ab.py tests/tplan/mission_shared_context_agent_simulator.py tests/test_router_wakeup_ab_runner.py`
- `python3 scripts/build-release-pack.py --out /tmp/mindthus-v1.1.1-check --force`

## v1.1.0

发布日期：2026-06-11

[完整发布日志](docs/releases/v1.1.0.md)

说明：本版让 Mindthus 在两类真实使用中更稳：TVG 可以按任务自定义“什么才算好”，TPlan 可以让子任务之间共享已经发现的阻塞和风险。同时修复 TPlan 晚期小问题反复沿同一路径续跑的漂移，并补齐 Codex 安装、技能发现和安装包边界上的小问题。

### 新增

- TVG Value Profile：让 TVG 除了默认通用实用价值外，可以支持自定义价值锚点：这个任务里什么算好、什么算跑偏、哪些约束不能破、优先增强哪类价值。也就是用户可以自己定义希望文本靠近的“好”标准，并让 TVG 按这个方向迭代优化。
- TVG 示例 profile：随包包含默认通用价值 profile，以及邵氏清水湾棚拍时代武侠 / 神怪、胡金铨武侠电影两个影视提示词 / 分镜方向的示范 profile。它们用于展示有明确边界的 profile 怎么写，不是电影史分类结论，也不是对所有图像模型的风格稳定性保证。
- TPlan Shared Risk Context：让子任务共享阻塞项和风险。某个子任务发现的阻塞、环境问题、证据风险或共享依赖风险，可以提升到 Mission 级别，让其他子任务和后续决策也能看到。在评估下一步是否继续、切换路径、健康检查、暂停或收束时，Agent 会综合这些阻塞和风险，判断任务可行性和综合价值。

### 修复

- TPlan continuation authorization：晚期小缺陷、证据形态缺陷或局部未收敛时，Agent 不能只是沿同一路径“再试一下”；继续前必须说明为什么这条路径仍然值得继续，以及授权依据是什么。
- Codex 安装路径：`scripts/install-skills.sh codex` 现在默认安装到 `${CODEX_HOME:-~/.codex}/skills/mindthus`，不再把 Codex skills 链到 `.agents` 路径。
- Codex App 技能发现：修复 `tplan` 在 Codex CLI 可见、但 Codex App 看不到的问题。`tplan` frontmatter 现在保持严格 YAML 兼容，Mindthus 各个 `SKILL.md` 入口也都控制在 8KiB 以内，避免入口文件过长影响发现。
- Release pack 边界：安装包构建会过滤 `tests/`、`logs/`、`.tplan/`、`.tvg/`、运行产物、图片/视频和临时文件；包内只保留必要的 skill、公开方法文档、安装脚本和 `tplan/templates/evidence.jsonl` 模板。

### 边界

- TVG profile 定义价值锚点、输出厚度倾向和迭代检查问题，但脚本仍只校验 profile 形状；不会替 agent 判断 profile 是否审美成功、证据是否足够、是否可以退出，或是否具备稳定视觉泛化能力。
- TPlan 共享风险上下文让风险在 Mission 内可见，不等于自动停止或自动改计划；是否继续仍要看目标价值、证据、阻塞和用户授权。

### 验证

- `python3 -m unittest discover -s tests`
- `python3 scripts/build-release-pack.py --out /tmp/mindthus-v1.1.0-check --force`
- release pack 审计测试会检查包内没有测试、日志、运行产物或生成图片混入。

## v1.0.1

发布日期：2026-06-08

[完整发布日志](docs/releases/v1.0.1.md)

说明：本版是当时的 1.0 系列推荐安装版本：它包含 `v1.0` 的正式发布面，包括 MPG、授权口径、忠实度评审自动化、退出审查和跨模型小样本；同时新增一个极简使用日志入口，让每次真实 fidelity judge 结果可以脱敏记录、持续积累，为后续“用数据判断哪些方法有约束增益”打底。

### 新增

- 新增 `scripts/log-fidelity-usage.py`，可追加或校验 `data/fidelity-usage-log.jsonl` usage log。
- usage log 记录 `scenario`、`method`、`model`、`baseline_score`、`constrained_score`、`max_score`、`constraint_helped`、`source` 和 `tags` 等字段；没有 baseline 时也允许记录 constrained 分，降低真实使用记录门槛。
- 新增 `data/README.md` 和 `docs/internal/fidelity-usage-log.md`，明确日志只保存脱敏摘要，脚本只检查字段形状，不判断方法价值。
- release pack 增加 `scripts/log-fidelity-usage.py`，三平台包可以同时保留 judge 校验和 usage log 记录入口。

### 边界

- `v1.0.1` 只建立数据飞轮的最小记录习惯，不声明已经有跨方法统计结论。
- usage log 是项目资产种子，不是 benchmark 结论；样本量不足时不能用它证明某个方法有效或无效。

## v1.0

发布日期：2026-06-08

[完整发布日志](docs/releases/v1.0.md)

说明：本版新增 `MPG / 主线-路径博弈`，把“看见长期主线”之后最容易出错的路径波动、对抗力量和载体承受力，收束成可交付的主线承载方法。

`v1.0 Method Fidelity Framework` 把现有 `tplan`、`3L5S`、`TVG` 的校验经验与 `SELA`、`MPG` 的 fidelity pilots 收束为统一方向：约束关键判断动作，不约束判断结论。该版本完成 v0.9 之后的发布前置项，可以作为 Mindthus 第一版正式发布面。

### 1.0 blocker closure

- LICENSE blocker closed：新增 AGPLv3 `LICENSE`，并通过 `COMMERCIAL-LICENSE.md` 明确闭源商业使用需要单独授权。
- judge automation blocker closed：新增 `scripts/run-fidelity-judge.py`，自动生成 judge prompt 并校验 judge JSON 结果。
- challenge_premise escape blocker closed：SELA judge rubric 和 runner 要求 `not_applicable`、`transfer`、`challenge_premise` 必须做 escape review，不能自动放行。
- cross-model baseline blocker closed：新增 SELA 跨模型 baseline 小样本，包含 `opencode/deepseek-v4-flash-free` 记录，并明确不声明普适鲁棒性。

### 新增

- 新增 `MPG / 主线-路径博弈` 独立方法、skill 入口、方法页、资源页和压力测试，用来处理主线兑现前的路径波动。
- 新增 AGPLv3 + 商业双授权口径：开源使用、开源改造和开源部署按 AGPLv3；闭源商业产品、私有 SaaS、商业平台集成或不公开对应源代码的商业用途需要单独商业授权。
- 新增 `scripts/run-fidelity-judge.py`，用于生成可复现 judge prompt 并校验 judge JSON 结果；脚本只检查 rubric 记录形状、分数和 escape-review 覆盖，不替代语义判断。
- 新增 SELA 跨模型 baseline 记录：在既有 v0.9 packet 之外，补跑 `opencode/deepseek-v4-flash-free` 的 baseline-vs-constrained 小样本，作为 v1.0 发布证据而非普适鲁棒性声明。
- 新增 Method Fidelity Harness 设计、SELA/MPG pilot contract、共享 Shape & Evidence Risk Report、fidelity core、以及 3L5S / TVG 既有 validator 对齐记录，作为 v0.9 验收材料。
- 新增 3L5S、EDSP、WAE、TVG、using-mindthus 的 fidelity output template 与 shared-core validator；本轮不迁移 `tplan` runtime。
- MPG 交付 `Path-Carrying Strategy / 主线承载方案`，不只判断行动者能不能穿过波动，还要给出暴露预算、可选性、触发器、熔断点和证据缺口。
- 新增 `Human-Readable First / 先讲人话` 输出纪律：先讲“这对你意味着什么”，再给结构字段，避免方法分析变成术语墙。
- 新增 `Reasoning Durability / 推演耐久性` 回放标准：用当时信息面检查推演逻辑是否禁得起推敲，而不是用事后结果命中率粗暴打分。
- 新增 `MPG-AQM Visibility Layer / 主线-路径显影层`：复杂主线-路径关系可用非精准量化显影显出主线强度、路径阻力、载体脆弱度、信息缺口和触发器强度，但 MPG 仍负责判断，AQM 只负责显影变量。

### 调整

- `AGENTS.md` 与 README 同步 MPG 的独立定位、SELA 之后的使用关系、表达纪律和滥用边界。
- `using-mindthus` 路由补齐 MPG：SELA 看整体趋势，MPG 判断并设计主线如何穿过具体路径波动。

### 验收

- 新增 MPG contract tests，锁定 skill frontmatter、方法分层、交付物、边界、表达纪律和 AQM 主从关系。
- 新增 packaging docs sync test，避免 README、AGENTS 和 changelog 在 MPG 迭代后停留在旧口径。

## v0.6.3

发布日期：2026-06-05

[完整发布日志](docs/releases/v0.6.3.md)

这版主要让 `tplan` 用起来更轻、更像人在沟通，同时保留长任务运行时最重要的安全边界。

对使用者来说，变化很直接：

- 低风险、短路径任务不会一上来就进入完整项目管理流程。
- 普通进度更新会先讲“当前在做什么、确认了什么、下一步是什么”，不再默认用 `T1`、
  `E2` 这类内部编号开头。
- 多条只读调查线索可以交给 SubAgent 并行检查，减少等待时间。
- SubAgent 只能做侦察，不能改文件、写 evidence、改任务树或替主 agent 下最终结论。
- 遇到目标变更、关键删除、阻塞或不能安全继续时，`tplan` 仍会触发 review、decision
  hook 或 graceful stop。

维护者视角：这是 `v0.6` 判断内核后的第三个 patch release，重点是收尾 tplan 运行时优化。
它不缩小 `tplan` 的能力边界，而是把运行成本从“全程常开”调整为“按风险触发”：
通过自适应记录密度让普通场景更轻，同时让关键风险仍然触发 alignment、decision hook、
Mission Review 或 graceful stop。

### 新增

- `tplan` 增加 Adaptive Runtime Policy：`lite / normal / strict` 是运行仪式和记录密度
  的内部层级，不是削弱能力的模式。
- 新增 `init_lite.py` 与 `checkpoint.py`：低风险短路径可以只保存 Mission objective、
  acceptance criteria、active node、latest state 和必要 evidence / blocker / decision
  摘要。
- 新增用户可读输出适配：普通回复先讲当前目标、进展、已确认事项和下一步，不再默认用
  `T1`、`E2` 这类内部编号开头。
- 新增只读 SubAgent 加速规则：SubAgents are scouts, not controllers；SubAgent 只做
  read-only investigation，候选发现必须由主 agent 验证后才能写入 evidence 或影响决策。

### 调整

- Step 延迟实体化：普通执行动作可以先作为本地 log 或 checkpoint，只有需要恢复、验收、
  回滚、引用 evidence 或动作膨胀成多步时才提升为 Step。
- Evidence 稀疏化：`evidence.jsonl` 只承载 acceptance、blocker、feedback、decision、
  state transition 或 key finding，不再吸收普通过程流水账。
- Decision handling 分成 inline alignment、light packet 和 full mission review，
  降低普通选择的 packet 成本，同时保留高影响变更的触发强度。
- Release pack 边界复查：确认生成包不包含仓库测试、内部设计目录、`.git` 或
  `__pycache__`，新增 tplan 运行资源进入三平台发布目标。

### 验收

- 新版 tplan 与旧版 tplan 做过 A/B 对比：新版能保持 Mission、evidence、decision hook
  与 stop 能力，同时减少常规 Step 实体化和脚本调用密度。
- A/B 结论保守处理：由于现场 agent 仍查了不少 help/source，并有外部连接重试污染，
  不把这次结果宣称为干净性能证明，只作为行为方向验证。
- 只读 SubAgent pressure scenario 固化了禁止 SubAgent 修改文件、Mission state、
  evidence、task tree 或 decisions 的边界。

### 校验

- `python3 -m unittest tests/tplan/test_skill_contract.py -v`
- `python3 -m unittest discover -s tests/tplan -v`
- `python3 -m py_compile skills/tplan/scripts/*.py`
- `python3 -m unittest discover -s tests -v`
- `python3 scripts/build-release-pack.py --out /tmp/mindthus-release-audit-13 --force`

## v0.6.2

发布日期：2026-05-31

[完整发布日志](docs/releases/v0.6.2.md)

说明：这是 `v0.6` 判断内核后的第二个 patch release，重点是把 TVG 的目标从
“持续扩厚度”校准为“先保证足够厚度，再提升价值密度和洞察收益”，并补齐
public skills release boundary 的维护者设计边界。

### 新增

- TVG 从扩厚度升级为 grounded insight value-gain：足够思考厚度是价值前提，
  grounded insight 是核心收益，value density 是出口质量。
- TVG 增加 thickness gate：厚度不足时不得提前压缩；厚度足够后再进入价值密度
  优化、compact-strengthen 或 exit graded refinement。
- TVG 增加 output profile 交付倾斜：`insight_dense`、`balanced`、
  `coverage_rich` 只影响最终表达权重，不改变内部状态驱动主线。
- 新增 `docs/internal/public-skills-release-boundary.md`，明确私有仓库材料与公开
  skills release pack 的 included / excluded file classes、cleanliness validation
  和后续 work orders。

### 调整

- `coverage_rich` 明确保留评审和交接结构，避免新版价值密度优化削弱旧版 TVG 的
  有用厚度。
- `insight_dense` 保留有校准的判断张力，避免 claim calibration 退化成通用保守
  免责声明。
- `balanced` 增加比例感护栏，避免无必要评分系统，同时保留不可逆风险、复审节奏和
  熔断条件等关键路由控制。
- release pack 版本号更新到 `0.6.2`。

### 验收

- OpenCode 旧版 vs 新版 TVG A/B 复测：`coverage_rich` 新版胜 `9 vs 7`，
  `insight_dense` 新版胜 `9 vs 7`，`balanced` 新版胜 `49/50 vs 33/50`。
- A/B 结论不再解读为“所有档位天然优于任意强基线”，而是：新版先做状态判断，
  在保留有用厚度的前提下更稳地提炼、收束和校准。
- #9 release boundary 通过标准库 contract test 固化，避免文档依赖 `PyYAML`
  环境后才可验证。

### 校验

- `python3 -m unittest tests.test_tvg_contract tests.test_method_layering_contract tests.test_mindthus_router_contract tests.test_release_boundary_contract -v`
- `git diff --check`

## v0.6.1

发布日期：2026-05-27

说明：这是 `v0.6` 判断内核版本后的 patch release，重点不是修改 Mindthus 的核心
判断能力，而是补齐发布层和内部设计模式。

### 新增

- 新增内部 skill 设计模式文档：把 Mindthus 归纳为判断内核型、认知控制型和运行治理型
  skill，作为维护者设计和审查结构时的内部参考，不暴露给浅层用户。
- 新增 release pack builder：`scripts/build-release-pack.py` 可以生成面向 Claude Code、
  Codex 和 OpenCode 的平台化发布包。
- 新增 Claude Code marketplace 发布布局：生成 `claude-code/.claude-plugin/marketplace.json`
  与 `claude-code/claude-plugin/.claude-plugin/plugin.json`，并把 skills 放入
  `claude-code/claude-plugin/skills/`。
- 新增 Codex / OpenCode 发布布局：生成 Codex namespaced skills pack、project
  `AGENTS.md`，以及 OpenCode `.opencode/skills/mindthus/` 结构。
- 发布包同步包含 `docs/methodologies/`，避免 `AGENTS.md` 和 skill 正文中引用
  `docs/methodologies/shared-primitives.md` 等方法页时出现断链。
- 发布包只抽取公开 skill、平台入口和 `docs/methodologies/`，不把
  `docs/internal/`、`docs/superpowers/` 等内部设计和执行计划目录带入公开包。
- Codex / OpenCode 发布包会按平台重写 markdown 内的 skill 路径，避免
  `AGENTS.md`、方法页导航和命令示例仍指向源码仓库布局。

### 修复

- 修复 Claude Code marketplace `source` 不能引用 `..` 的发布包结构问题。现在生成的
  marketplace 固定使用 `source: "./claude-plugin"`。
- 增加测试锁定 Claude marketplace root layout，避免后续发布脚本再次生成 sibling
  plugin 引用。
- 发布包构建脚本增加输出目录保护，拒绝把仓库根目录、源码目录或过宽路径作为
  `--force` 输出目标。

### 验收

- 三平台 smoke 已实际验证过 skill / resource / agent 或 `AGENTS.md` 关键路径：
  OpenCode、Claude Code、Codex 均能在真实模型调用中返回预期 marker。
- Claude Code 同时补测了 direct Anthropic-compatible URL + API key 路径。
- 完整 Mindthus 包的 `claude plugin validate` 在当前环境未能及时完成，因此本版本只
  声明发布包结构和前述 smoke 路径通过，不声明完整包 validator 已通过。

### 校验

- `python3 -m unittest tests.test_packaging_docs -v`
- `python3 -m unittest discover -s tests -v`

## v0.6

发布日期：2026-05-26

说明：这是 Mindthus 判断内核入口层版本。`v0.5.x` 主要是在单个方法内部增强
压力检查、表达纪律和可测试性；`v0.6` 开始把跨方法复用的判断碎片抽成
认知原语，并把 Mindthus 从“选哪个 skill”推进到“先判断是否该介入、是否该补信息、
当前判断对象是什么，再决定怎么行动”。

这里的认知原语，指那些还没有完整到能成为方法论或哲学框架、但会决定判断质量的
微型控制点。之所以叫“原语”，是因为它们比 `SELA`、`EDSP`、`WAE`、`TVG` 或
`tplan` 更小，通常只是一类判断动作；之所以叫“认知”，是因为它们约束的是 agent
如何理解、判断、取舍和表达，而不是代码实现细节。比如：用多少方法才够、结论能不能
超过证据、单一视角是否需要被挑战、局部修补循环是否该刹车、抽象术语是否需要先翻译成
直接后果。

这也是一次能力跃迁版本：如果把 Mindthus 定位为 AI 认知体系的底层分析/决策底盘，
`v0.5.x` 更像一组可解释、可调用的方法，底盘能力大约在 `60-70` 分；`v0.6` 通过
认知原语、介入边界、判断对象路由、上下文注入口、约束识别、方法仲裁、施压面收束和
执行影响要求，把它推进到单模型验收下的 `90+` 可用水平。这个结论只对应当前
contract、pressure 和 live-behavior validation，不声明跨模型鲁棒性。

### v0.6 和 v0.5.x 的区别

- `v0.5.x` 强化的是方法内部质量：例如 SELA / EDSP 的多角色压力、表达纪律和
  方法分层。
- `v0.6` 强化的是方法入口判断：简单任务不介入，缺事实时先补信息，复杂任务先识别
  判断对象，再决定是否进入 `SELA`、`3L5S`、`EDSP`、`WAE`、`TVG` 或 `tplan`。
- `v0.6` 要求判断必须改变下游执行；如果没有改变策略、风险处理、证据要求、下一步行动、
  停止条件、方法选择或交接信息，就不算有效的 Mindthus 判断。

### 新增

- 新增认知原语：把最小充分镜头、证据与结论上限、视角与激励施压、反螺旋刹车、
  不堆抽象术语墙等跨方法复用的小判断规则集中成索引，通过横切方式被各方法引用，
  不再重复塞进每个 skill 正文，也不升级成新的总方法。
- 新增 Mindthus 介入边界：简单、低风险、事实足够的任务直接执行；缺事实、文件、
  数据、运行证明或用户澄清时先补信息；只有 hard judgment point 才进入 Mindthus。
- 新增判断对象路由：先识别问题定义失败、结构歧义、长期系统效率 vs 局部优势、
  控制边界错配、薄产物、Mission runtime 状态或局部修补螺旋，再选择 skill。
- 新增上下文注入口：上游平台可以注入长期目标、用户偏好、风险姿态、角色立场等
  判断约束；Mindthus 不实现 memory、retrieval、ranking 或 profile store。
- 新增判断约束识别：事实 claim 受证据约束；价值、偏好、利益、情绪、风险姿态和
  权限边界可以约束优先级、行动强度和责任归属，但不能伪装成事实。
- 新增方法仲裁动作：`dominate`、`defer`、`degrade`、`block`、`stop`，避免多个
  Mindthus 方法默认堆叠。
- 新增执行影响要求：Mindthus 判断必须改变策略、风险处理、证据要求、下一步行动、
  停止条件、方法选择或交接信息。
- 新增施压面收束：博弈和激励问题保留为视角与激励施压，不新增独立博弈论
  skill。

### 调整

- `using-mindthus` 从“选择 skill 的说明”升级为判断入口层，但仍保持最小充分镜头，
  不把自己变成新的总方法。
- `shared-primitives.md` 明确 pressure surface 只是被触发的挑战面，不是新 route
  或 standalone method。
- Mindthus router pressure tests 扩展到 direct execution、missing proof、
  context conflict、constraint recognition、method arbitration、execution impact
  和 pressure-surface behavior。

### 验收

- 新增 `tests/mindthus_judgment_kernel_acceptance_run_2026-05-26.md`：当前实现 live
  acceptance 行为分 `98 / 100`，保守有效分 `92 / 100`。
- 新增 `tests/mindthus_v0_6_version_acceptance_2026-05-26.md`：记录 v0.6 单模型版本
  验收范围、证据和非覆盖项。
- 本次版本验收不声明跨模型鲁棒性，也不是干净 old-vs-new A/B。

### 校验

- `python3 -m unittest tests.test_mindthus_router_contract -v`
- `python3 -m unittest discover -s tests -v`
- `git diff --check`

## v0.5.2

发布日期：2026-05-23

说明：这是 `v0.5` 系列的小版本调优，重点是让 Mindthus 的复杂判断更可辩、
更可测，也更容易讲给非专业但聪明的读者听。

### 新增

- 新增 `SELA` 单 Agent 多角色压力检查：`System Advocate`、`Local Defender`、
  `Timing Auditor`。它用于非轻量战略判断，防止系统效率原则滑向过早、过绝对
  或过线性的行动结论。
- 新增 `EDSP` 单 Agent 多角色挑战：`Builder`、`Challenger`、`Synthesizer`。
  它用于保护极限推演的第一层结构骨架，避免坐标系干净但错误。
- 新增 SELA / EDSP 多角色 A/B pressure tests 和实际运行记录，覆盖非平凡判断、
  低风险确定性任务，以及一个压线摇摆场景。
- 新增 Mindthus `AGENTS.md` 的 `No Abstract Jargon Wall` 表达纪律：先讲
  “这对你意味着什么”，再讲 “Mindthus 把它叫做什么”。

### 调整

- `SELA` 文档明确：多角色是单 Agent 内部压力，不默认升级成多个 Agent；多个
  Agent 只作为高影响、强分歧或路径依赖场景的升级选项。
- `EDSP` 文档明确：如果 `Challenger` 发现决定性变量遗漏、维度重复、极端推演
  不充分或漂移读取偏置，不应继续做场景投影，而应重建第一层结构。
- `tplan` 方法页增加执行驱动的自适应规划架构图，强调它不是先完整规划再执行，
  而是在 Mission 固定的前提下，用执行反馈持续演化任务树。

### 校验

- `python3 -m unittest discover -s tests -v`

## v0.5 + v0.5.1

发布日期：2026-05-18

说明：GitHub Release 以 `v0.5.1` 发布，合并记录 `v0.5` 的方法分层纪律与
`v0.5.1` 的 EDSP frontmatter 修复。没有单独发布 GitHub Release `v0.5`。

### 新增

- 新增项目级方法分层纪律，要求方法写作显式区分 `core`、`mainline`、
  `guardrail`、`boundary`、`example` 与 `runtime support`，避免主思想被
  从属补漏和细节优化冲淡。
- 新增 `SELA` 时机检查，用临时保留、锁死未来、行动窗口三问，防止长期系统
  效率判断被误写成立刻切换动作。
- 新增方法分层契约测试，校验项目级规范存在、所有 `SKILL.md` 入口按分层顺序
  组织，并阻止未归入分层体系的额外 H2 段落。
- 新增 `SELA` 契约测试，校验时机检查保持轻量，不升级成独立原则或人文价值观。

### 调整

- 重构所有 `SKILL.md` 入口，使主路径、从属补漏、边界和运行支撑材料分层清晰。
- 将 `using-mindthus` 的前置校准保留为主路径，将 Anti-Spiral 保留为从属补漏。
- 将 `tplan` 的启动策略和运行循环保留为主路径，将 Alignment Gate、
  Anti-Spiral Gate、Linear Continuation Gate 等放入从属补漏层。
- 将 `WAE`、`TVG`、`3L5S`、`EDSP` 的脚本、模板、常见误用和停止条件从主路径中
  分离出来，降低入口阅读负担。

### 修复

- 修正 `EDSP` skill frontmatter YAML，使技能包发现和文档打包检查保持稳定。
- 增加 skill frontmatter 契约测试，避免同类问题回归。

### 校验

- `python3 -m unittest tests.test_packaging_docs -v`
- `python3 -m unittest tests.test_method_layering_contract -v`
- `python3 -m unittest discover -s tests -v`
- `python3 -m unittest discover -s tests/tplan -v`
- `git diff --check`

## v0.4

发布日期：2026-05-09

### 新增

- 新增 `tplan` Linear Continuation Gate，用于高影响决策。
- 新增 `path_assessment`，包含 `marginal_roi`、`path_role` 与 `evidence_delta`，
  要求同路径继续执行暴露 Mission-relative reasoning surface。
- 新增 Premise Calibration，并写入 `using-mindthus` 与 `AGENTS.md`，作为选择
  Mindthus skill 前去除二手概念的前置动作。
- 新增 Mindthus router pressure tests，覆盖 ROI 标签、first-principles 名称陷阱、
  workflow/agent 伪二分、趋势口号和 polished artifact 陷阱。
- 新增 Anti-Spiral Self-Audit 方法资源，并在 `AGENTS.md` 与 `using-mindthus`
  中提供激活入口。
- 新增 `tplan` `anti_spiral_audit` runtime gate 文档，覆盖重复局部修补、加层、
  负反馈和弱 evidence-delta continuation。
- 新增 WAE 指引，将局部修补螺旋视为 workflow/agent/evidence 控制边界失败模式。
- 新增 Anti-Spiral A/B pressure tests，分别评分 agent 是否触发机制以及是否退出螺旋。

### 调整

- 高影响 `tplan` hook output 在 Mission-aligned、切换 active task、改变 Mission status、
  subtraction、escalation 或 Mission closure 时要求 `path_assessment`。
- `tplan` 文档明确：elapsed time 不是 continuation 的根判断标准；marginal Mission ROI、
  path dominance 和 expected evidence delta 才是相关判断面。

### 校验

- `python3 -m unittest discover tests/tplan -v`
- `python3 -m unittest tests.test_packaging_docs tests.test_mindthus_router_contract -v`
