"""Command-line chat simulator.

Usage:
    python3 simulator_cli.py           # interactive chat (Ctrl-C / 'quit')
    python3 simulator_cli.py --demo    # run the 3-act demo script, both languages
"""

import sys
import tempfile
from pathlib import Path

from assistant import TaskAssistant

DATA = Path(__file__).parent / "data" / "tasks.json"

DEMO_ZH = [
    "明天下午三点提醒我交作业",
    "我今天还有什么没做完？",
    "第一件做完了",
]
DEMO_EN = [
    "Remind me to submit my homework tomorrow at 3pm",
    "What's left today?",
    "The first one is done",
]


def run_demo() -> str:
    """Run the 3-act script in Chinese and English on throwaway stores."""
    out = []
    for label, script in (("中文演示", DEMO_ZH), ("English demo", DEMO_EN)):
        out.append(f"=== {label} ===")
        with tempfile.TemporaryDirectory() as tmp:
            bot = TaskAssistant(Path(tmp) / "tasks.json")
            for line in script:
                out.append(f"User: {line}")
                out.append(f"Assistant: {bot.handle(line)}")
        out.append("")
    return "\n".join(out)


def main() -> None:
    if "--demo" in sys.argv:
        print(run_demo())
        return
    bot = TaskAssistant(DATA)
    print("SMS task assistant simulator. Type 'quit' to exit.")
    print("Try: 明天下午三点提醒我交作业")
    while True:
        try:
            line = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if line.lower() in ("quit", "exit"):
            break
        if line:
            print(f"Assistant: {bot.handle(line)}")


if __name__ == "__main__":
    main()
