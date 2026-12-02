# Harness 设计：组成、对比、在线循环与命名（2026-12-02 讨论）

> 与 `thesis-dreaming-plans.md` 配套：那份讲 dreaming 与两个实施方案，这份讲 harness 本身怎么搭。

## 1. 一个 harness 由什么组成

harness = 模型权重之外的一切：模型能看到什么、能做什么、做完怎么反馈、什么会被记住。

1. **驱动循环**：谁调用模型、一轮怎么走、何时停。
2. **动作接口**：模型能调用哪些动作/工具、参数格式、如何告诉模型这些工具存在。
3. **执行与约束**：动作怎么执行；权限、安全、预算、复位由谁管。
4. **观测回传**：执行后模型看到什么。
5. **上下文组装**：每轮 prompt 放什么（规则、记忆、压缩后的历史）。
6. **日志与状态**：发生过的一切记在哪、能否回放和审计。
7. **记忆**：工作记忆与跨任务长期记忆的写入、读取、整理。
8. **验收信号**：怎么判断成功（对机器人尤其关键）。

1–4 是最小可用的 harness；5–7 决定能否长期运行、越用越好。

## 2. 三个系统的实现对比

| 部分 | Harness VLA | OpenClaw | DeepSeek Harness |
|---|---|---|---|
| 驱动循环 | 借用现成的：规划器就是 Claude Code / Codex | 内置 agent 循环，跑在常驻 Gateway 里 | agent 循环本身是可替换插件 |
| 动作接口 | 固定动作库：`vla_act(prompt, max_chunks, 提前返回条件)` + `move_to` / `rotate` / `set_gripper` 等解析原语；部署时不许新增 | 通用工具 + SKILL.md + MCP；node 设备声明能力 | 工具注册表；也可让模型写程序一次调用多个工具（PTC 模式） |
| 执行与约束 | 常驻环境进程执行到原语后置条件满足；探索阶段可复位、预算宽，部署阶段禁复位、预算紧 | 可选沙箱，默认关 | 最完善：执行前（权限/沙箱/审批）→ 执行（超时/重试）→ 执行后（拦截/替换结果） |
| 观测回传 | 每个动作后写出 RGB-D、本体感觉、状态文件；规划器拿不到仿真特权状态 | 工具返回值，经消息渠道推送 | 工具结果作为事件写入日志 |
| 上下文组装 | prompt 模板 + 检索到的任务记忆和全局记忆 | 规则文件 + 精选记忆（有预算）+ 触发词注入；必要时派子 agent 深检索 | prompt 分段组装 + 上下文压缩 |
| 日志与状态 | 按步编号的文件：`command.json`、`state_NN.json`、`log_NN.json` | 会话记录 + SQLite 索引，记忆带来源标签 | 最严格：只追加的事件日志是唯一事实来源，历史从日志推导，可离线回放 |
| 记忆 | 任务记忆（成功动作序列 JSONL，坐标替换为感知查询 + 策略总结）；全局记忆（成功规则、失败模式）。成功后当场写，无离线整理、无独立审查 | 最完善：五层分层 + 离线 dreaming + 规则闸 + 来源标签 + 取代关系 | 官方没有；只有外接 MCP 示例和社区插件 |
| 验收 | 仿真基准自带成功判定（特权信息，真机没有） | 无 | 无内置 |

各自重心：Harness VLA 在**动作接口**；OpenClaw 在**记忆与长期运行**；DeepSeek Harness 在**循环、日志、工具流水线的工程结构**。

Harness VLA 的关键数字：LIBERO-Pro 整体 82.4%（CC）/ 72.1%（Codex），RATS 43.8%；Goal-S 有记忆 87% vs 零样本 31%（空间扰动下任务记忆作用大）。代码：https://github.com/RLinf/RPent

### 2.1 OpenClaw 的记忆架构（要点）

| 层 | 文件 | 谁写 | 何时注入 |
|---|---|---|---|
| 指令 | `AGENTS.md` | 只有人 | 每次会话开始 |
| 精选核心 | `MEMORY.md`、`USER.md` | 只有 dreaming | 会话开始，有长度预算 |
| 情景 | 每日笔记、会话记录 | agent 工作时 | 只在检索时 |
| 前瞻 | standing intents（SQLite）、定时任务 | `intent` 工具 | 触发时 |
| 审查 | `DREAMS.md` | dreaming | 不注入，给人看 |

- dreaming 三阶段：Light / REM 只暂存和反思；Deep 才升级，先过**规则闸**（检索频率、查询多样性、多天复现，不调模型），再由模型整合改写。"记忆升级是因为一直有用，而不是写得自信。"
- 改写安全阀：结构校验、长度预算、删除比例上限；保存旧版本；改动记入 `DREAMS.md`。
- 来源标签存在数据库列里，模型改不了；不可信来源结构上进不了长期记忆。
- 定时任务/心跳/子 agent 产生的内容不能成为候选；召回后注入的内容不会被重复提取为新记忆。
- 召回两条路：默认不调模型（触发词 + 预筛，每轮最多 3 条）；有回忆意图且没命中时才派子 agent。
- 前瞻记忆编译成带触发字段的数据库条目，而不是写成文字。

### 2.2 OpenClaw 与 Claude dreaming 的区别

| 维度 | Claude dreaming | OpenClaw dreaming |
|---|---|---|
| 记忆形态 | Markdown 文件夹：小文件 + `[[slug]]` 链接 + `_index.md` | 单个 `MEMORY.md`（+ `USER.md`）+ 每日笔记 + SQLite 索引 |
| 流程 | lead 编排；每份记录一个 analyzer（核对 → 补充 → 整理）；organizer 去重建索引 | Light / REM 暂存反思；Deep 升级 |
| 谁把关 | 模型对照原始记录核对 | 先代码规则闸，再模型改写 |
| 工具 | 通用文件工具 + prompt 引导 | 固定流水线，模型只在整合时调用一次 |
| 改坏了 | 写成新版本，审查后再用 | 校验 + 旧版本 + `DREAMS.md` |

一句话：Claude 让模型当编辑；OpenClaw 让代码当门卫、模型当打字员。机器人场景两者都要：归因这类开放判断靠模型；规则能否升级交给代码（仿真真值、使用后成功率是否提高）。

### 2.3 DeepSeek Harness 的值得借鉴之处

- 会话日志是唯一事实来源，"模型看到的 ⟺ 日志记录的"；可离线回放做回归测试。
- 失败尝试记为 `assistant/attempt`：进日志、不进模型历史。
- 先落盘再行动（请求、副作用、完成的步骤）。
- 工具调用流水线：执行前检查 → 执行 → 执行后检查。
- seam（定义 / 实现 / 使用者）：实现可整体替换，上层不变。
- 区分基础设施失败与任务失败。
- Ralph 循环：每轮全新上下文，只传一份有上限的交接（状态、摘要、证据、下一步、阻塞点）。
- 官方无记忆；社区有 dsh-dreaming、dsh-memory-dreaming、Somnia、dsh-agent-memory 等插件。

## 3. 一组值得引用的数据：纯文本 dreaming 收益很小

[dsh-cc-dream-memory](https://github.com/muuuuuuuuuer/dsh-cc-dream-memory)，LongMemEval-S 抽 30 题：无记忆 27%，只有记忆 87%，记忆 + Dream 83%；证据检查推迟了 Dream 提出的 88% 的改动。

- 87 vs 83 只差 1 题，是噪声，应理解为"打平"而非"下降"。
- 整理在这类测试上的风险：压缩丢细节（日期、数字、原话）；抹掉时间线；改写引入二次错误；目标不匹配（测的是陈述性记忆，dreaming 服务的是程序性/经验性记忆）。
- dreaming 的价值在测不到的地方：规模（几千个会话后的可持续性）、在线成本（sleep-time compute，arXiv 2504.13171）、从经验归纳做法（ExpeL、Agent Workflow Memory 在程序性任务上有提升）、纠错与审计。
- 与 ProactiveVLA 消融（71% → 67%）一致：**dreaming 必须影响后续行为（下一轮收集什么经验、什么写进权重），并用原始证据核验；不能用整理结果替换原始记录。**

## 4. 基础设施决定：不用 OpenClaw / DeepSeek Harness 当底座

原因：TypeScript/Node 与机器人 Python 栈不符；为聊天设计、没有实时控制；记忆形态是文本而非多模态 Ledger；直接用它们的 dreaming 会吃掉论文贡献。

| 层 | 用什么 |
|---|---|
| 执行器 | openpi 的 π0.5 策略服务（websocket）+ 仿真环境封装 + 解析原语 |
| Skill API 与在线循环 | 自己写（Python） |
| Ledger | 事件日志 JSONL；高频原始数据用 LeRobot 数据集格式或 HDF5（LeRobot 格式可直接用于 openpi 微调） |
| 记忆库 | Markdown 规则 + SQLite 元数据（来源、证据引用、取代关系、使用统计） |
| dreaming 工具 | 自写 MCP 服务器：`history` / `inspect` / `read_signal` / `propose_rule` / `mark_for_training` 等 |
| dreaming 运行时 | Claude Agent SDK 或 Codex（MCP 接入），Python 编排 analyzer / reviewer / organizer |
| 可视化 | Rerun |
| 训练 | openpi LoRA 微调；残差 RL 用小型 PyTorch 实现 |

原则：在线层自己写、追求简单可控；离线 dreaming 借现成 agent 运行时，只写工具和编排。OpenClaw 可选作演示用的聊天前端，不进论文核心。

第一步：在 LIBERO 上跑通"执行器封装 → Skill API → Ledger 写入"，一次 `vla_act` 能完整落盘并用 `inspect` / `read_signal` 读回。可以先读 Harness VLA 的文件交换协议和动作库实现，在其上加 Ledger。

## 5. Ledger 是什么

Ledger（账本）= 每次技能调用的完整原始记录，只追加、不修改、不删除，是全系统的事实来源（词借自 ProactiveVLA 的 `ledger_call_id`）。Ledger 是流水账，记忆和规则是从中归纳的总结；总结可以改，流水账永远在，规则必须顺着编号指回原始证据。

示例（一次空抓：在线判成功，但夹爪宽度≈0）：

```json
{
  "skill_call_id": "ep042_call07",
  "episode_id": "ep042",
  "task": "put the black bowl on the tray",
  "skill": "vla_act",
  "params": {"prompt": "grasp the black bowl", "max_chunks": 4},
  "t_start": 12.35, "t_end": 15.80,
  "raw_data": "ledger/ep042/call07/",
  "pre_state": "snapshots/ep042_call07_pre.pkl",
  "post_state": "snapshots/ep042_call07_post.pkl",
  "postcondition_expected": "bowl in gripper",
  "postcondition_measured": {"gripper_width": 0.002, "lift_force_z": 0.1},
  "mismatch_flag": true,
  "outcome_online": "success"
}
```

`raw_data` 下存高频数据：主相机与腕部相机 RGB-D、本体感觉、动作块、力/力矩、夹爪宽度。

| | 是什么 | 会否修改 |
|---|---|---|
| 普通日志 | 给程序员调试的文字 | 不完整，不给模型用 |
| Harness VLA 的 `log_NN` / `state_NN` | 每步命令、状态、截图 | 只有低频快照，无高频数据和力信号 |
| Ledger | 每次技能调用的完整多模态原始数据 + 结构化结果 | 只追加 |
| 记忆与规则 | 从 Ledger 归纳的结论，带证据引用 | 可修改、降级、被取代 |

作用：dreaming 的证据来源；可回放；状态快照作为练习/RL 起点；按 `skill_call_id` 切出成功的 `vla_act` 片段作为 π0.5 训练数据。

## 6. 在线循环设计

### 6.1 两个修正（12/02 讨论后）

- **任务/子目标是否完成主要靠视觉判断。** 物理信号只能可靠判断少数底层条件（夹爪闭合宽度≈0 即空抓，数值已在本体感觉里；夹持物掉落；有力/力矩时的接触与卡住），**是 verifier 的辅助线索，不能替代视觉**。仿真基准的成功判定是特权信息，真机没有，所以视觉 verifier 绕不开。
- **planner 输出子目标、由另一个模块跟进的结构是合理的**（RoboMemory：去掉 critic 成功率 67% → 55%）。要解决的是"同一模型自己审自己、错误相关"。

### 6.2 RoboMemory 的 planner-critic 是什么

planner 与 critic 是同一 VLM、不同 prompt；planner 一次生成一串动作，第一个直接执行，之后每个动作执行前由 critic 结合新观测和记忆检查是否仍合适，不合适就停下重新规划。本质是"计划还有效吗"的重新规划闸门。

### 6.3 让 verifier 与 planner 真正不同

1. 问题不同：planner 答开放题（下一步做什么）；verifier 答具体判断题（碗是否在托盘上）。
2. 看的图不同：verifier 看执行前后对比图、腕部近景，必要时 `inspect` 放大。
3. 辅助线索：夹爪宽度等本体感觉以文字形式提供。
4. 条件允许时换更强的模型或专门的成功判别器。

### 6.4 循环

```
planner：任务 → 子目标列表，每个子目标附一个看得见的完成条件
    例："抓起碗" → 碗离开桌面且在夹爪里

对每个子目标：
  planner 选技能调用 → 执行前检查（安全、预算、存快照）→ 执行 → 写入 Ledger
  verifier（每个子目标结束调用一次，不是每个原语一次）：
    输入：执行前后对比图、腕部近景、夹爪状态
    输出：子目标是否完成 + 剩余计划是否仍成立
  → 完成：下一个子目标
  → 未完成：第一次直接重试；再次失败或重试用完 → 触发 reflect
  → 计划失效：重新规划
```

- 两种模式：**探索模式**（无任务记忆，一步一步做）；**执行模式**（有成功动作序列，按序列执行并按当前场景重新确定物体和位置，每个子目标后由 verifier 决定继续或重规划）。
- verifier 的每次判断和证据写入 Ledger；dreaming 离线复核，误判成功的案例是最有价值的失败样本；"在线 verifier 准确率 vs dreaming 复核后准确率"作为指标；dreaming 产出的判定规则（如"判断抓取看腕部相机"）注入 verifier 上下文（先例：SERA 的判定标准 A 类修改）。

### 6.5 reflect：需要，但要轻

dreaming 只帮下一个回合，帮不了当前回合；部署时没有复位，回合内恢复决定成功率。Robo-Cortex 消融：回合内短期反思第一轮即有提升（IGNav 36.1% → 40.2%，AEQA 25.6 → 30.8，轨迹更短），跨回合长期记忆到第三轮才明显，两者互补（导航/问答任务，仅作参考）。

```
verifier 判定子目标失败
  → 第一次：不反思，直接重试
  → 再次失败或重试用完：reflect（一次 VLM 调用）
       输入：该子目标的几次尝试、verifier 判定和证据、当前工作记忆
       输出（结构化、简短）：失败现象 / 推测原因（标为假设）/ 下一步换什么
  → 写入本回合工作记忆（类似 VISTA 的 WORKING.md），同时写入 Ledger
```

- reflect 的输出是 dreaming 的输入（标出失败位置、当时的猜测、换做法后是否成功 → 现成的成功-失败对照）。
- reflect 的结论在 dreaming 里**只算线索不算证据**，必须回 Ledger 原始数据核对；回合结束工作记忆清空，是否保留由 dreaming 决定。

## 7. 命名：verify / reflect / dream

"critic" 在 RL 里指价值函数，论文后面有残差 RL，所以除 RL 部分外不用 critic。reflection 在文献里指失败后总结教训（Reflexion），不适合命名在线判断模块。

| 名字 | 时机 | 回答什么 | 产出 |
|---|---|---|---|
| verify（在线核验） | 每个子目标结束 | 子目标完成了吗？计划还成立吗？ | 继续 / 重试 / 重规划，写入 Ledger |
| reflect（在线反思） | 子目标再次失败或重试用完 | 为什么失败？本回合接下来怎么改？ | 本回合工作记忆 |
| dream（离线整理） | 任务结束后批量 | 哪些判断错了？失败归哪类？什么长期保留、什么进权重？ | 长期规则库 + 训练数据池 |

dreaming 内部角色：analyzer（单回合核对与归因）→ **reviewer**（原 critic；看不到 analyzer 推理，只按证据判 accepted / hypothesis / rejected）→ organizer（去重、索引、升级到顶层）。

论文中需明确：reflect 只指回合内；EmbodiSkill 式的回合后 reflection 在本框架里属于 dream。

### 7.1 已读文章里的 reflect

| 文章 | 有无 | 内容 |
|---|---|---|
| EmbodiSkill | 有，核心 | 回合后的技能感知反思，分 `S_NEW` / `S_BETTER` / `FAIL_SKILL` / `FAIL_EXECUTION`；更接近 dream |
| Robo-Cortex | 有 | 回合内短期反思记忆（滑动窗口总结进展与失败模式）；另有回合后长期原则记忆 |
| SERA | 无同名模块 | 改写 harness：规划指导 G / 判定标准 A / 控制规则 C；A 类与 verifier 直接相关 |
| ProactiveVLA | 无 | 验证结果 + 整合记忆；引用了 REFLECT |
| Harness VLA | 无 | 成功后直接写记忆 |
| RoboMemory | 无 | planner-critic |
| VISTA | 无此词 | 更新 GUIDE.md / WORKING.md |
| Claude dreaming | 无此词 | 核对 → 补充 → 整理 |
| Reflexion | 有，起源 | 失败后语言总结教训 |

需补充的相关工作：
- **REFLECT**（Liu、Bahety、Song，CoRL 2023，*Summarizing Robot Experiences for Failure Explanation and Correction*）：多模态感知 → 分层摘要 → LLM 失败解释与纠正。与"多模态 Ledger + 失败归因"最接近，必须对比。
- **Goal2Skill**（arXiv 2604.13942，*Long-Horizon Manipulation with Adaptive Planning and Reflection*）。

## 8. 可做的实验（在线部分）

**循环对比**（同一任务集）：
| 配置 | 说明 |
|---|---|
| A | 只有 planner，成功由模型自判 |
| B | A + RoboMemory 式同模型 critic，每步检查 |
| C | A + 子目标级视觉 verifier（前后对比、腕部近景） |
| D | C + 本体感觉辅助线索 + 按需 `inspect` |

指标：成功率、误判成功比例、VLM 调用次数、总耗时。

**reflect 与 dream 的分工**：都没有 / 只有 reflect / 只有 dream / 两者都有。预期 reflect 提升第一次遇到某类失败时的回合内恢复率；dream 提升多轮后的整体成功率与同类失败复发率。

## 参考
- Harness VLA：https://arxiv.org/abs/2607.08448 ，代码 https://github.com/RLinf/RPent
- OpenClaw 记忆架构：https://docs.openclaw.ai/concepts/memory-architecture ；Gateway：https://docs.openclaw.ai/architecture
- DeepSeek Harness：https://github.com/deepseek-ai/deepseek-harness ；源码分析：https://martianlee.github.io/posts/2026-09-05-deepseek-harness-architecture
- DSH 社区 dreaming 插件：https://github.com/natgurlain/dsh-dreaming ，https://github.com/muuuuuuuuuer/dsh-cc-dream-memory ，https://github.com/Cliping2077/somnia
- RoboMemory（CoRL 2026）：https://arxiv.org/abs/2508.01415
- Robo-Cortex：https://arxiv.org/abs/2605.18729
- SERA：https://arxiv.org/abs/2610.29560
- REFLECT（CoRL 2023）；Goal2Skill：arXiv 2604.13942
- sleep-time compute：arXiv 2504.13171
