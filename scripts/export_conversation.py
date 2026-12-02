"""Convert a Cursor Cloud Agent transcript.json into a readable Markdown log.

Usage:
    python scripts/export_conversation.py <transcript.json> [notes/conversation-log.md]

Keeps user messages, visible assistant replies and the names of tools called;
drops model-internal reasoning and raw tool output.
"""

import json
import sys

AGENT_URL = "https://cursor.com/agents/bc-27e51952-290b-429e-bedc-07742e6680a4"


def tool_names(message):
    names = []
    for call in message["tool_calls"]:
        names.append(call.get("name") or call.get("tool_name") or call.get("function", {}).get("name", "tool"))
    return names


def convert(messages):
    out = [
        "# 对话记录：硕士论文方向讨论（Cloud Agent）",
        "",
        f"> 来源：{AGENT_URL}",
        "> 只保留用户消息、助手的可见回复和调用过的工具名（不含模型内部推理和工具原始输出）。",
        "> 由 `scripts/export_conversation.py` 生成。",
        "",
    ]
    turn = 0
    for m in messages:
        if m["role"] == "user":
            turn += 1
            out += ["---", "", f"## 第 {turn} 轮 · 用户", "", m["text"].strip(), "", "### 助手", ""]
        elif m["role"] == "assistant" and "text" in m:
            out += [m["text"].strip(), ""]
        elif m["role"] == "assistant" and "tool_calls" in m:
            out += [f"*（工具：{', '.join(tool_names(m))}）*", ""]
    return "\n".join(out)


def main():
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else "notes/conversation-log.md"
    with open(src) as f:
        messages = json.load(f)["messages"]
    with open(dst, "w") as f:
        f.write(convert(messages))


if __name__ == "__main__":
    main()
