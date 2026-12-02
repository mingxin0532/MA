# 用户硕士论文（公司内完成，毕业后找工作）方向笔记

## 当前确定的方向
- 主题：robotic harness + RL，场景为 long-horizon 任务。
- dreaming 只聚焦 memory 的 dreaming（不做世界模型 dreaming）。
- 用户的决定：**重点、并且最先完成的是 harness 的 memory 部分**。RL 部分放在后面衔接。

## 讨论过的框架
- 推荐的连接方式：harness 告诉 RL 学什么 → memory dreaming 找瓶颈子技能和失败状态 → 定向 RL（子任务级奖励、从失败状态起步、harness 负责复位）→ 把新的能力边界写回 memory。
- memory 的研究深度：记忆整合（consolidation）、记忆可信度和验证闭环（核心）、机器人多模态记忆、迁移和扩展性。
- 区分任务内的工作记忆与跨任务的长期记忆。
- 需要对比的已有工作：Harness VLA、SEAR、GaP、ENPIRE、HARBOR、Reflexion、Voyager。
- 实验以仿真为主（LIBERO-Long、RoboCasa），真机少量演示；RL 用现成算法（残差 RL、SERL、RL Token 式）。

## memory 部分的第一步
- 先设计 Skill API 的返回格式和日志格式：技能名和参数、失败原因分类、执行前后状态快照（供以后 RL 从失败状态起步）、关键帧和力信号。
- 仿真和真机共用同一套 Skill API。

## 参考论文：VISTA（MIT / Kaiming He 组，arXiv 2610.02200）
- 纯 harness、无训练：无损视觉记忆 + inspect 工具 + GUIDE.md（长期规则）/ WORKING.md（工作记忆），ARC-AGI-3 达到 100。
- 消融：加笔记 65.8→70.1；加无损记忆和 inspect →94.1。结论：有损压缩的记忆是瓶颈，应保留原始证据并按需检索。
- 对论文的启发：dreaming 不应只做压缩，而是"抽象规则 + 指向原始证据的索引"，规则可回溯证据并重新验证。
- 迁移到机器人的空白点：执行本身会失败、随机性、多模态（力/本体感觉）、离线跨任务 dreaming、记忆规模与检索索引。
- 是否纯 agentic 的判断标准：任务瓶颈在"理解/记忆/规划"（纯 agentic 足够）还是"执行能力"（需要 RL）。

## 用户的三个顾虑（11/27）及讨论出的方向
- 顾虑：游戏 agent 难以迁移到真机；VLM 能力是否够；不想丢掉 VLA 微调的优势。
- 方向：memory 作为 agent 推理和 VLA 微调之间的桥梁。
  - 在线：agent 只在技能边界决策，VLA 负责控制；全程无损记录多模态数据。
  - 离线 dreaming：VLM 慢速分析（不受实时限制），用物理检查工具（力曲线、夹爪宽度、深度、位姿）弥补 VLM 的弱点；做失败归因。
  - 输出两路：给 harness 的规则；给 VLA 的训练信号（数据筛选、子任务切分标注、hindsight 重标注、失败状态定向采集/RL、把 harness 的恢复行为蒸馏进 VLA）。
- 可以把"VLM 失败归因准确率"本身作为一个评测贡献。

## 实施方案（12/01）
- 详见 `thesis-dreaming-plans.md`：方案 A（证据校验型 dreaming harness，VLA 基本冻结）与方案 B（dreaming → 权重闭环，归因驱动双通道）。
- 建议：共享基础层，以 A 为起点、B 为目标，按检查点递进。
- HiMEM 不纳入参考。

## Harness 设计（12/02）
- 详见 `thesis-harness-design.md`：harness 的 8 个组成部分；Harness VLA / OpenClaw / DeepSeek Harness 对比；Ledger 定义；在线循环；命名。
- 基础设施：不用 OpenClaw / DeepSeek Harness 当底座，自写轻量 Python harness（openpi π0.5 + Skill API + Ledger），dreaming 用 Agent SDK + 自写 MCP 工具。
- 用户的两点修正（已采纳）：任务完成主要靠视觉判断，物理信号只作辅助线索；planner 输出子目标 + 跟进模块的结构合理。
- 命名：verify（在线、子目标级核验）/ reflect（在线、失败时、回合内）/ dream（离线、跨回合）；dreaming 内的 critic 改名 reviewer（critic 留给 RL）。
- reflect 需要但要轻：第二次失败才触发，结论只算线索，回合结束清空。
- 新增必须对比的相关工作：REFLECT（CoRL 2023）。

## 沟通偏好
- 总是用中文回复用户（Exposé 正文用英文）。

## 仓库与写作（12/02）
- 仓库：https://github.com/mingxin0532/MA 。`notes/` 存记忆文档和完整对话记录，`expose/` 存 LaTeX Exposé（英文），`AGENTS.md` 是给 agent 的入口。
- 用户希望在本地 Cursor 里写，并延续这个 agent 的对话。以后更新记忆时，store 和仓库 `notes/` 两边同步。

## 题目候选（12/02，未定）
- 三个关键词必须包含：Memory Consolidation、Self-Improvement、VLA-Based Harness。
- 对外展示首选：Lucid Dreaming for Robots: Evidence-Grounded Memory Consolidation for Self-Improving VLA-Based Harnesses
- 学校登记首选：Memory Consolidation for Self-Improvement of VLA-Based Robotic Harnesses
- 其他：Dream to Improve: ...；From Dreams to Weights: ...（适合方案 B 做成时）；Remember, Consolidate, Improve: ...
- 用 Self-Improvement 就必须在评测里给出"多轮后成功率提升"和"同类失败复发率下降"；做到权重通道再加"去掉规则后成功率仍提升"。

## 本地写作环境（12/02）
- 本地仓库：`C:\Users\13370\Desktop\MA\MA`（在 Cursor 里打开里面这层，`AGENTS.md` 才在工作区根目录）。
- 公司电脑的应用控制策略拦截了 TinyTeX；改用 MiKTeX。MiKTeX 的 latexmk 需要 Perl（建议 `winget install StrawberryPerl.StrawberryPerl`），否则用 pdflatex → bibtex → pdflatex ×2 的编译方式。
- 日常写作用本地 agent（直接改本地文件）；云端 agent 只能通过 GitHub 推送，用户再 `git pull`。两边改同一文件前先同步，避免冲突。

## 待确认
- 公司的 GPU 资源、真机时间、是否有现成的 VLA。
