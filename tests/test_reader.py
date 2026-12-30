import json
import subprocess
import sys
from pathlib import Path

import pytest

from reader.agent import LLMPlanner, RulePlanner, run
from reader.evidence import check_quote, extract
from reader.mcp import Server
from reader.papers import Paper, rebuild_abstract, to_paper
from reader.rank import bm25, fuse, terms
from reader.report import markdown
from reader.tools import Notebook, ToolError, Tools

ABSTRACT = ("This study examines whether green roofs cool cities. We used temperature data from 40 buildings. "
            "Results show that green roofs lowered roof temperature by 12 degrees. Further research is needed in dry climates.")


class FakeSource:
    def __init__(self):
        self.papers = [Paper("W1", "Green roofs and city heat", 2019, ABSTRACT, "https://doi.org/1", ["Ann Lee"], ["W9", "W8"]),
                       Paper("W2", "Cooling cities with green roofs", 2021, ABSTRACT.replace("40", "15"), None, ["Bo Ray", "Cy Fox"], ["W9"]),
                       Paper("W3", "Green roofs in the 1980s", 1985, ABSTRACT), Paper("W4", "Green roofs without a summary", 2020)]
        self.linked = {"W9": Paper("W9", "Vegetation and heat", 2010, ABSTRACT), "W8": Paper("W8", "Bricks", 2010, ABSTRACT)}

    def search(self, query, before=None):
        return self.papers

    def fetch(self, ids):
        return [self.linked[i] for i in ids if i in self.linked]


def setup(approve=None, **criteria):
    book = Notebook("do green roofs cool cities", criteria)
    return book, Tools(FakeSource(), book, approve)


def test_rule_planner_finishes_with_checked_quotes():
    book, tools = setup(from_year=2000)
    history = run(RulePlanner(), tools)
    assert history[-1]["tool"] == "finish" and all(h["ok"] for h in history)
    assert book.summary and all(check_quote(q["quote"], book.papers[q["paper"]]) for q in book.summary)
    assert "W9" in book.papers and "W8" not in book.papers  # only references shared by two papers are followed
    page = markdown(book, history)
    assert "lowered roof temperature by 12 degrees" in page and "outside the date range" in page and "no abstract" in page


def test_nothing_is_extracted_without_approval():
    book, tools = setup()
    tools.run("search", {"query": "green roofs"})
    with pytest.raises(ToolError, match="approve"):
        tools.run("extract", {})


def test_the_person_can_remove_papers_but_not_add_them():
    book, tools = setup(approve=lambda papers: [papers[0], Paper("W99", "Sneaky")])
    run(RulePlanner(), tools)
    assert len(book.approved) == 1 and "W99" not in book.approved


@pytest.mark.parametrize("criteria, reason", [
    ({"must_mention": ["asphalt"]}, "required words"), ({"must_not_mention": ["cool"]}, "mentions 'cool'"), ({"from_year": 2022}, "date range")])
def test_criteria(criteria, reason):
    book, tools = setup(**criteria)
    tools.run("search", {"query": "green roofs"})
    tools.run("screen", {})
    assert reason in next(r for r in book.screened if r["id"] == "W1")["reason"]


@pytest.mark.parametrize("name, args", [
    ("delete_files", {}), ("search", {}), ("search", {"query": 5}), ("search", {"query": "x"}), ("search", {"query": "ok", "url": "x"}),
    ("ask_approval", {"limit": True}), ("screen", {}), (None, {})])
def test_bad_actions_are_refused(name, args):
    with pytest.raises(ToolError):
        setup()[1].run(name, args)


def scripted(*replies):
    replies = iter(replies)
    return lambda messages: next(replies)


def act(tool, **args):
    return json.dumps({"tool": tool, "args": args})


def test_language_model_planner_recovers_from_mistakes_and_cannot_invent_quotes():
    book, tools = setup(from_year=2000)
    real = "Results show that green roofs lowered roof temperature by 12 degrees."
    ask = scripted("Sure! I will start.", act("run_shell", command="x"), "Here you go: " + act("search", query="green roofs"),
                   act("screen"), act("ask_approval", limit=2), act("extract"),
                   act("finish", quotes=[{"paper": "W1", "quote": real.replace("12", "20")}]),
                   act("finish", quotes=[{"paper": "W1", "quote": real}]))
    history = run(LLMPlanner(tools, ask), tools)
    assert [h["ok"] for h in history] == [False, False, True, True, True, True, False, True]
    assert "not in W1" in history[6]["result"] and book.summary[0]["quote"] == real


def test_the_loop_stops_at_the_step_limit():
    book, tools = setup()
    history = run(LLMPlanner(tools, lambda m: "no idea"), tools, max_steps=4)
    assert len(history) == 4 and "stopped before finishing" in markdown(book, history)


def test_extracted_quotes_are_exact_and_in_the_right_place():
    e = extract(Paper("W1", "t", 2020, ABSTRACT))
    assert e["aim"].startswith("This study") and e["method"].startswith("We used")
    assert e["finding"].startswith("Results") and e["limitation"].startswith("Further")
    assert extract(Paper("W1", "t", 2020, "")) == {}


def test_quote_check_forgives_spacing_but_not_wording():
    p = Paper("W1", "Title", 2020, ABSTRACT)
    assert check_quote("results  show that green roofs", p)
    assert not check_quote("Results show that green roofs raised", p) and not check_quote("  ", p)


def test_openalex_records():
    assert rebuild_abstract({"world": [1], "Hello": [0]}) == "Hello world"
    p = to_paper({"id": "https://openalex.org/W5", "title": "A <i>B</i>", "referenced_works": ["https://openalex.org/W6"],
                  "authorships": [{"author": {"display_name": "Ann Lee"}}], "publication_year": 2020})
    assert (p.id, p.title, p.references, p.short_cite()) == ("W5", "A B", ["W6"], "Lee (2020)")


def test_ranking():
    s = bm25("green roof cooling", ["Green roofs help", "Bricks and mortar", "Roof repair"])
    assert s[0] > s[2] > s[1] == 0
    assert fuse([3, 1, 2], [3, 2, 1])[0] == max(fuse([3, 1, 2], [3, 2, 1]))
    assert terms("The studies of cities") == ["city"]


def test_command_line_copes_with_names_a_windows_terminal_cannot_print(tmp_path, monkeypatch):
    import io

    from reader import cli
    source = FakeSource()
    source.papers[0].authors = ["Ayşe Yıldız"]
    screen = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    monkeypatch.setattr(cli, "OpenAlex", lambda: source)
    monkeypatch.setattr("builtins.input", lambda _: "")
    monkeypatch.setattr(sys, "stdout", screen)
    monkeypatch.setattr(sys, "argv", ["read-papers", "do green roofs cool cities", "--out", str(tmp_path)])
    cli.main()
    assert "Yıldız" in next(tmp_path.rglob("report.md")).read_text(encoding="utf-8")


def test_mcp_messages():
    server = Server(FakeSource())

    def send(method, **params):
        return server.handle({"jsonrpc": "2.0", "id": 1, "method": method, "params": params})

    assert send("initialize")["result"]["capabilities"] == {"tools": {}}
    assert len(send("tools/list")["result"]["tools"]) == 3
    found = send("tools/call", name="search_papers", arguments={"query": "green roofs"})["result"]
    assert not found["isError"] and json.loads(found["content"][0]["text"])[0]["id"].startswith("W")
    good = send("tools/call", name="check_quote", arguments={"paper_id": "W9", "quote": "green roofs cool cities"})
    assert json.loads(good["result"]["content"][0]["text"]) == {"in_source": True}
    assert send("tools/call", name="check_quote", arguments={"paper_id": "W9"})["result"]["isError"]
    assert send("tools/call", name="paper_evidence", arguments={"paper_id": "W0"})["result"]["isError"]
    assert send("tools/call", name="nope")["error"]["code"] == -32602 and send("nope")["error"]["code"] == -32601
    assert server.handle({"method": "notifications/initialized"}) is None


def test_mcp_server_as_a_real_process():
    lines = '{"jsonrpc":"2.0","id":1,"method":"initialize"}\nnot json\n{"jsonrpc":"2.0","id":2,"method":"tools/list"}\n'
    done = subprocess.run([sys.executable, "-m", "reader.mcp"], input=lines, capture_output=True, text=True, timeout=30,
                          cwd=Path(__file__).parents[1] / "src")
    replies = [json.loads(line) for line in done.stdout.splitlines()]
    assert [r["id"] for r in replies] == [1, None, 2] and replies[1]["error"]["code"] == -32700
