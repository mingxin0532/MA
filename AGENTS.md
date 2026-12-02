# AGENTS.md

Master's thesis project (company-based, Agile Robots): a robotic harness with lossless multimodal memory and offline dreaming, coupled with targeted VLA (π0.5) post-training.

## Read first
Before answering questions about the thesis, read these in order:
1. `notes/thesis-notes.md`: the user's decisions and the current direction (short).
2. `notes/thesis-harness-design.md`: harness components, comparison with Harness VLA / OpenClaw / DeepSeek Harness, Ledger definition, online loop (planner → verifier → reflect), naming (verify / reflect / dream).
3. `notes/thesis-dreaming-plans.md`: dreaming design and the two implementation plans (A: evidence-checked dreaming harness, frozen VLA; B: dreaming → weights).
4. `notes/conversation-log.md`: the full earlier discussion with the cloud agent (large; search it rather than reading it whole).

## Standing decisions
- The memory part of the harness comes first; RL comes later.
- Dreaming means memory consolidation only, not world-model dreaming.
- Task and subgoal completion is judged mainly from vision; physical signals (gripper width, force) are auxiliary hints only.
- Naming: verify (online, per subgoal), reflect (online, within an episode, on repeated failure), dream (offline, across episodes). Inside dreaming the roles are analyzer / reviewer / organizer. "critic" is reserved for the RL value function.
- HiMEM is excluded from references.
- Do not use OpenClaw or DeepSeek Harness as the base; write a lightweight Python harness (openpi π0.5 + Skill API + Ledger).

## Working conventions
- Reply to the user in Chinese unless asked otherwise; the Exposé is written in English.
- Update `notes/` when the user asks to record a decision; do not rewrite notes unprompted.
- Citations go in `expose/references.bib`; prefer entries from arxiv.org/bibtex/<id> and verify the title before adding.

## Layout
- `notes/`: memory documents and the conversation log.
- `expose/`: LaTeX Exposé (`main.tex`, `references.bib`, `figures/`).
- `scripts/export_conversation.py`: regenerates `notes/conversation-log.md` from a cloud agent `transcript.json`.

## Building the Exposé
From `expose/`: `latexmk -pdf main.tex` (TeX Live / TinyTeX + LaTeX Workshop), or `tectonic main.tex`.
