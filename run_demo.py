"""Command-line demonstration of the agent (no web server required).

Runs a few instructions through the agent and prints the final answer and the
tool-execution trace for each. Useful for quick testing and for capturing the
"testing results" evidence required by the report.

Usage:
    python run_demo.py
"""
from __future__ import annotations

from app.agent import Agent
from app.config import settings
from app.database import init_db

DEMO_PROMPTS = [
    "calculate (15 + 7) * 3",
    "what time is it in Asia/Karachi?",
    "save a note: submit the SNA assignment today",
    "list my notes",
    "word count of the quick brown fox jumps over the lazy dog",
    "calculate sqrt(144) and tell me the current UTC time",
]


def main() -> None:
    init_db()
    agent = Agent()
    print("=" * 70)
    print(f"Agentic AI demo  |  provider={settings.llm_provider}  model={settings.llm_model}")
    print("=" * 70)
    for prompt in DEMO_PROMPTS:
        result = agent.run(prompt)
        print(f"\n>>> {prompt}")
        print(f"    status : {result['status']}  (request #{result['request_id']})")
        for t in result["trace"]:
            print(f"    tool   : step {t['step']} {t['tool_name']}({t['arguments']})"
                  f" -> {t['result']}  [{t['duration_ms']} ms]")
        print(f"    answer : {result['response']}")
    print("\n" + "=" * 70)
    print("Done. Every request and tool call above was written to the database.")


if __name__ == "__main__":
    main()
