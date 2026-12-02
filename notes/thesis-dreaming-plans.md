# 硕士论文实施方案：Robotic Harness + 无损多模态记忆 + Dreaming

> 依据：VISTA 代码、Claude Dreams / cookbook、ProactiveVLA、EmbodiSkill、Robo-Cortex、SERA、PEAM、Sleeping Robots、PLD 的调研（2026-12-01）。HiMEM 不纳入参考。

## 0. 调研结论（决定方案的几条事实）

1. **VISTA 的检索不靠算法**：原始帧按 `turn/frame` 落盘，模型通过 `history`（文字日志定位）→ `inspect`（裁剪放大）→ `read_pixels`（精确数值）自己决定回看哪里。工具描述就是说明书，关掉其他通用工具。
2. **Claude dreaming 的工程形态**：记忆 = 挂载的 Markdown 文件夹；analyzer（每个 transcript 一个，并发）+ organizer（最后一次）+ lead（只编排）；核心方法是 Verify → Enrich → Organize；只用通用文件工具；cron 定时。价值点：纠错、建索引/wiki、把少量规则提升到每次加载的顶层。
3. **ProactiveVLA 最接近本项目**（Harness VLA 栈 + 冻结 VLA + 无损存档 + 整合 + 独立证据审查）。工程关键是每个工具结果带 `ledger_call_id`，规则必须引用真实证据，独立审查判 accepted / hypothesis / rejected。
4. **但它的消融显示整合本身收益小**：LIBERO-Pro Goal-S 完整 71%，去掉记忆整合 67%，去掉结构化探索 42%。→ **dreaming 必须影响"下一轮收集什么经验"或"写进什么权重"，只做文本归纳不够。**
5. **失败归因要分类**：EmbodiSkill 区分"技能写错"与"执行没照做"；SERA 区分物理执行与进度推理。本项目再加第三类"VLA 能力边界"。
6. **写入权重的触发可形式化**：PEAM 用参数化价值 PV（成本节省、稳定性、冗余、遗忘风险）+ 自触发 z 检验 STC 决定"写什么、何时写"。
7. **现有空白**：文本型 dreaming（ProactiveVLA、Robo-Cortex、EmbodiSkill）只有视觉/动作证据、没有力与本体感觉、只输出文本；权重型整合（Sleeping Robots、PEAM）没有 VLM 失败归因，且不在真实机器人操作 / VLA 上。**没有工作同时做"多模态物理证据校验 + 失败归因 + 双通道输出（规则 / VLA 训练数据）"。**

---

## 1. 两个方案共用的基础层（先做，也是 memory 优先的落点）

### 1.1 系统结构
```
在线：planner（子目标 + 完成条件）→ verifier（子目标级视觉核验）→ reflect（失败时，回合内）
  ├─ 解析原语：move_to / rotate / set_gripper / perceive
  └─ vla_act(instruction)  → π0.5（冻结或后续微调），接触阶段 20 Hz action chunk
Skill API：每次调用返回 skill_call_id + 结构化结果
无损记忆（Ledger）：按 skill_call_id 落盘原始数据
Dreaming（离线）：analyzer / reviewer / organizer
输出：规则库（给 harness）+ 训练数据池（给 VLA）
```

在线循环、Ledger、命名的详细设计见 `thesis-harness-design.md`。

### 1.2 无损记忆（Ledger）schema（每次 Skill 调用一条）
- `skill_call_id`, `episode_id`, `task`, `subtask_prompt`, `skill_name`, `params`
- `t_start/t_end`；原始数据路径：RGB-D（主相机 + 腕部）、本体感觉、执行的 action chunk、力/力矩、夹爪宽度
- `pre_state_snapshot` / `post_state_snapshot`（仿真可存完整状态，供"从失败状态起步"）
- `outcome_online`（运行时 VLM 判断）、`postcondition_expected` vs `postcondition_measured`
- `mismatch_flag`（预期后置条件与实测不一致时由 harness 自动置位）

### 1.3 Dreaming 用的工具（专用、可审计，不给通用 write）
- 只读：`history(episode, range)`、`inspect(call_id, t, region)`、`read_signal(call_id, signal, t0, t1)`（力、夹爪、深度、位姿 → 精确数值）
- 写入：`propose_rule(content, conditions, evidence_refs)`（代码检查 refs 存在）、`relabel_outcome(call_id, label, evidence_refs)`、`mark_for_training(call_id, label, reason)`、`propose_practice(start_state_ref, subgoal, reason)`
- 最终提交：`submit_attribution(...)` / `submit_review(...)`（函数调用 schema 约束输出）

### 1.4 Dreaming 流水线（Python 编排，夜间批处理）
1. **analyzer（每个 episode 一个，可并发）**：对照原始数据做 Verify（重标注在线判断错误的结果）→ 失败归因（三类：规划/规则错误、执行偏离规则、VLA 能力边界）→ 提出候选规则与训练/练习标记。
2. **reviewer（独立、看不到 analyzer 推理；不叫 critic，避免与 RL 价值函数混淆）**：只看候选 + 证据索引，判 accepted / hypothesis / rejected；单证据只能支持窄范围结论；跨 ≥2 独立证据或成功-失败对照才提高置信度。
3. **organizer（最后一次）**：去重合并、建 `_index.md`、只把少量 accepted 规则提升到 harness 顶层（控制长度）。
4. 规则带版本与 `evidence_refs`，可回溯、可降级；权重内化后对应规则可降级/剪枝。

### 1.5 共用评测指标
- 任务成功率；VLA 调用次数 / 总动作数（效率）
- **失败归因准确率**（仿真里有真值：可由仿真状态谓词自动标注失败类别）→ 可作为独立贡献
- 在线结果判断 vs dreaming 重标注的准确率差
- 规则库规模、accepted 比例、规则被违反/被推翻的次数

---

## 2. 方案 A：证据校验型 Dreaming Harness（Agent 主线，VLA 基本冻结）

### 核心主张
dreaming 不只是总结，而是用**多模态证据（视觉为主、物理信号辅助）**校验记忆，并**决定下一轮练什么**；VLA 保持冻结（最后只做一次轻量 SFT 作为附加实验）。

### 做什么
1. 基础层全部实现（Ledger + 工具 + 流水线）。
2. **证据校验（视觉为主、物理信号为辅）**：任务/子目标是否完成主要靠视觉（执行前后对比、腕部近景、`inspect` 放大）；夹爪宽度、力/深度只用于少数底层条件（空抓、掉落、接触/卡住）作为辅助线索，不替代视觉。
3. **dreaming 驱动定向练习**：`propose_practice` 从失败状态快照恢复，只练瓶颈子目标（利用 ProactiveVLA 消融的结论：收益来自经验选择）。
4. **跨任务长期记忆**：规则在多任务间共享，按条件检索；组织方式参考 Claude（小文件 + 索引 + 顶层提升）。
5. 附加实验：把 dreaming 标记的成功 `vla_act` 片段做一次 LoRA SFT，看是否减少 VLA 调用次数。

### 实验
- 环境：LIBERO-Pro（与 Harness VLA / ProactiveVLA 同协议，可直接对比公开数字）+ RoboCasa365 Composite-Seen。
- 基线：Harness VLA、ProactiveVLA（公开结果）、自己的"无 dreaming / 只有在线笔记 / 只有视觉证据"版本。
- 消融：去掉物理辅助线索；去掉 reviewer；去掉定向练习（只被动整合）；全量注入 vs 顶层提升。
- 分析：失败归因准确率、规则错误被 dreaming 纠正的案例（类似 Claude 的 Mt. Moon 案例）。

### 优点
- 工程量可控，全在仿真里，主线不依赖大规模 GPU 训练。
- 和 VISTA / Claude dreaming / ProactiveVLA 的叙事一致，相关工作清楚。
- memory 优先的计划可以直接落在这里。

### 风险
- 与 ProactiveVLA 很近，必须靠"多模态证据 + 归因 + 定向练习"拉开差距。
- LIBERO 类仿真里力信号的信息量可能有限（需要先验证力/夹爪信号对判定成功是否真有增益）。
- 对"VLA 后训练"求职方向的支撑偏弱（只有附加 SFT）。

---

## 3. 方案 B：Dreaming → 权重的闭环（双通道，面向 VLA 后训练）

### 核心主张
dreaming 是**数据策展与训练触发器**：被归因为"规则/规划问题"的失败写回文本规则；被归因为"VLA 能力边界"的失败进入权重通道，对 π0.5 做定向改进，内化后剪掉对应规则。

### 做什么
1. 基础层全部实现（同上）。
2. **归因驱动的分流**：
   - 规划/规则错误 → `propose_rule`（文本通道）
   - 执行偏离规则 → 规则"强调"附录（EmbodiSkill 式）
   - VLA 能力边界（接触阶段稳定失败）→ `mark_for_training` / `propose_practice`（权重通道）
3. **权重通道（分两级）**：
   - B1（必做）：按 `vla_act` 边界切片的成功片段 + 原始 demo 混合，对 π0.5 做 LoRA SFT。
   - B2（可选）：对接触阶段瓶颈用 PLD 式残差 RL（冻结 π0.5 + 小 MLP 高斯残差 actor，从失败状态快照起步，dreaming 生成子目标奖励），再把残差策略的成功轨迹蒸馏回 π0.5。
4. **触发机制**（借鉴 PEAM）：某技能近期失败率相对自身基线显著升高（z 检验）且"参数化价值"排前列时才触发训练；内化后若规则不再被需要（去掉规则成功率不降）则剪枝。
5. 选任务：π0.5 基线整体成功率约 30–70%、staging 之后接触阶段仍有可学空间的任务。

### 实验
- 环境：LIBERO-Pro / RoboCasa（可加扰动）中筛出的目标任务子集。
- 对比：冻结 VLA + harness；+ 全量 rollout SFT；+ dreaming 策展 SFT（核心对比：策展 vs 不策展）；+ 残差 RL（B2）。
- 指标：任务成功率、接触阶段成功率、VLA 调用次数、去掉 harness 规则后的成功率（检验能力是否真的进了权重）、遗忘（原任务成功率）。

### 优点
- 正好对应求职目标（VLA post-training、数据策展、残差 RL）。
- 回答"为什么写进权重"：只有接触阶段的能力边界才进权重，其余留在文本层，并有可测的判据。
- 与现有工作差异最清楚（文本型 dreaming 不写权重，权重型整合没有 VLM 归因）。

### 风险
- 训练环路长、算力需求高（LoRA SFT 需要多卡；残差 RL 需要稳定的仿真吞吐）。
- 若基线任务的接触阶段成功率太低，SFT 没有足够成功样本，残差 RL 也难收敛。
- 两条通道都要做好，工程面更宽；B2 可能来不及。

---

## 4. 对比与建议

| | 方案 A：证据校验型 Dreaming Harness | 方案 B：Dreaming → 权重闭环 |
|---|---|---|
| 主贡献 | 多模态证据校验 + 失败归因 + 定向练习 | 归因驱动的双通道（规则 / VLA 训练）+ 训练触发 |
| VLA | 冻结（附加一次 SFT） | LoRA SFT 必做，残差 RL 可选 |
| 算力 | 低（主要是 VLM API + 仿真） | 中到高（多卡微调 + RL 仿真） |
| 最接近的工作 | ProactiveVLA | PEAM（Minecraft）、PLD |
| 求职匹配 | Agent / harness 方向 | VLA 后训练方向 |
| 主要风险 | 与 ProactiveVLA 区分度 | 训练环路长、可能做不完 B2 |

**建议：以 A 为起点、以 B 为目标的递进路线**，两者共享同一套基础层，按阶段设检查点而不是二选一：

1. **阶段一（必须）**：基础层——Skill API + Ledger + 只读检查工具；在 LIBERO-Pro 上跑通 harness 并能稳定记录。
2. **阶段二（必须）**：dreaming 流水线（analyzer / reviewer / organizer）+ 失败归因；用仿真真值测归因准确率。
   - 检查点 1：物理信号是否提升了结果判定/归因准确率？否 → 方案 A 的差异点需要改为"跨任务记忆 + 定向练习"。
3. **阶段三（应该）**：dreaming 驱动定向练习 + 权重通道 B1（策展 SFT）。
   - 检查点 2：策展 SFT 是否优于全量 rollout SFT？公司算力是否够？是 → 进入 B2；否 → 收束为方案 A + SFT 附加实验。
4. **阶段四（可以）**：B2 残差 RL 与"内化后剪枝规则"。

这样即使停在阶段三，也是一篇完整的方案 A 论文；做到阶段四就是方案 B。

## 5. 待确认
- 公司 GPU 资源（决定 B1/B2 是否可行）、是否有真机及时间、是否已有 π0.5 微调管线。
- 选定任务子集前，先测 π0.5 在 LIBERO-Pro / RoboCasa 各任务的基线成功率与接触阶段成功率。

## 参考
- VISTA：https://github.com/joshhhhhan/VISTA ，arXiv 2610.02200
- Anthropic, The components of agent memory：https://www.anthropic.com/research/components-of-agent-memory
- Claude cookbook（dreaming with a dynamic workflow）：https://platform.claude.com/cookbook/managed-agents-cma-dreaming-with-a-dynamic-workflow
- ProactiveVLA：https://arxiv.org/abs/2610.06999
- EmbodiSkill：https://arxiv.org/abs/2605.10332 ，代码 https://github.com/air-embodied-brain/EmbodiSkill
- Robo-Cortex：https://arxiv.org/html/2605.18729
- SERA：https://arxiv.org/abs/2610.29560
- PEAM：https://arxiv.org/html/2605.27762v2
- When Robots Sleep：https://arxiv.org/abs/2606.17493
- PLD（ICLR 2026）：残差 RL 数据生成 + LoRA SFT
- REFLECT（CoRL 2023，多模态机器人经验摘要 + 失败解释，必须对比）
- Harness 设计、在线循环、OpenClaw / DeepSeek Harness 对比：见 `thesis-harness-design.md`
