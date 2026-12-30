import argparse
import json
import os
import sys
import time
from pathlib import Path

from .agent import LLMPlanner, RulePlanner, run
from .papers import OpenAlex
from .report import markdown
from .tools import Notebook, Tools


def ask_person(papers):
    print("\nShortlist:")
    for i, p in enumerate(papers, 1):
        print(f"{i:3}. {p.short_cite()} {p.title}")
    reply = input("\nNumbers to leave out (Enter keeps all, q stops): ").strip()
    if reply.lower() == "q":
        return []
    out = {int(n) for n in reply.replace(",", " ").split() if n.isdigit()}
    return [p for i, p in enumerate(papers, 1) if i not in out]


def main():
    p = argparse.ArgumentParser(prog="read-papers", description="Find, screen and summarise research papers.")
    p.add_argument("question")
    p.add_argument("--from-year", type=int)
    p.add_argument("--to-year", type=int)
    p.add_argument("--must-mention", nargs="*")
    p.add_argument("--must-not-mention", nargs="*")
    p.add_argument("--shortlist", type=int, default=10)
    p.add_argument("--yes", action="store_true", help="approve the shortlist without asking")
    p.add_argument("--out", default="runs")
    a = p.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # names like Yıldız crash some Windows terminals
    criteria = {k: v for k, v in (("from_year", a.from_year), ("to_year", a.to_year), ("must_mention", a.must_mention),
                                  ("must_not_mention", a.must_not_mention)) if v}
    book = Notebook(a.question, criteria)
    tools = Tools(OpenAlex(), book, None if a.yes else ask_person)
    planner = LLMPlanner(tools) if os.environ.get("READER_LLM_URL") else RulePlanner(a.shortlist)
    history = run(planner, tools, log=lambda h: print(f"{h['step']}. {h['tool']}: {h['result']}"))
    folder = Path(a.out, time.strftime("%Y%m%d-%H%M%S"))
    folder.mkdir(parents=True)
    (folder / "report.md").write_text(markdown(book, history), encoding="utf-8")
    (folder / "steps.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
    print(f"\nSaved {folder / 'report.md'}")


if __name__ == "__main__":
    main()
