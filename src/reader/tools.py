"""The actions the agent may take. Each one checks its inputs and updates the shared notebook."""
import re
from collections import Counter
from dataclasses import dataclass, field

from .evidence import check_quote, extract
from .rank import bm25, fuse


@dataclass
class Notebook:
    question: str
    criteria: dict = field(default_factory=dict)  # from_year, to_year, must_mention, must_not_mention
    papers: dict = field(default_factory=dict)
    screened: list = field(default_factory=list)  # {"id", "include", "reason", "score"}, best first
    approved: list | None = None
    table: list = field(default_factory=list)
    summary: list = field(default_factory=list)  # {"paper", "quote"}
    never: set = field(default_factory=set)  # papers that must be ignored


class ToolError(ValueError):
    pass


class Tools:
    def __init__(self, source, notebook, approve=None):
        self.source, self.book, self.approve = source, notebook, approve or (lambda papers: papers)

    SCHEMA = {
        "search": {"about": "Search for papers.", "args": {"query": str}},
        "follow_references": {"about": "Add the papers most often cited by the best results so far.", "args": {}},
        "screen": {"about": "Apply the inclusion criteria and rank what is left.", "args": {}},
        "ask_approval": {"about": "Show the person the shortlist. Needed before extracting.", "args": {"limit": int}},
        "extract": {"about": "Copy the aim, method, finding and limitation from each approved paper.", "args": {}},
        "finish": {"about": "End with quotes that answer the question.", "args": {"quotes": list}},
    }

    def run(self, name, args):
        if name not in self.SCHEMA:
            raise ToolError(f"unknown tool {name!r}. Choose from {', '.join(self.SCHEMA)}")
        expected = self.SCHEMA[name]["args"]
        if not isinstance(args, dict) or set(args) != set(expected):
            raise ToolError(f"{name} needs exactly these arguments: {sorted(expected) or 'none'}")
        for key, kind in expected.items():
            if not isinstance(args[key], kind) or isinstance(args[key], bool):
                raise ToolError(f"{key} must be of type {kind.__name__}")
        return getattr(self, name)(**args)

    def _add(self, papers):
        new = [p for p in papers if p.id not in self.book.papers and p.id not in self.book.never and p.title]
        self.book.papers.update((p.id, p) for p in new)
        return new

    def ranked(self):
        papers = list(self.book.papers.values())
        return [p for _, _, p in sorted(zip(bm25(self.book.question, [p.text() for p in papers]), range(len(papers)), papers),
                                        key=lambda r: (-r[0], r[1]))]

    def search(self, query):
        if not 2 <= len(query) <= 300:
            raise ToolError("query must be between 2 and 300 characters")
        limit = self.book.criteria.get("to_year")
        found = self.source.search(query, before=limit + 1 if limit else None)
        return f"{len(found)} results, {len(self._add(found))} new"

    def follow_references(self, sources=25, take=100):
        """Papers cited by several good results are probably relevant, even if their wording is different."""
        shared = Counter(r for p in self.ranked()[:sources] for r in set(p.references))
        wanted = [r for r, n in shared.most_common() if n >= 2 and r not in self.book.papers and r not in self.book.never][:take]
        return f"{len(self._add(self.source.fetch(wanted) if wanted else []))} new papers from shared references"

    def screen(self):
        c, papers = self.book.criteria, list(self.book.papers.values())
        if not papers:
            raise ToolError("nothing to screen yet. Search first")
        shared = Counter(r for p in self.ranked()[:25] for r in set(p.references))
        scores = fuse(bm25(self.book.question, [p.text() for p in papers]), [shared[p.id] for p in papers])
        self.book.screened = sorted(({"id": p.id, "score": s, **dict(zip(("include", "reason"), self._decide(p, c)))}
                                     for p, s in zip(papers, scores)), key=lambda r: -r["score"])
        kept = sum(r["include"] for r in self.book.screened)
        return f"{kept} papers meet the criteria, {len(papers) - kept} do not"

    @staticmethod
    def _decide(p, c):
        def mentions(words):
            return next((w for w in words if re.search(rf"\b{re.escape(w)}", p.text(), re.I)), None)

        if not p.abstract:
            return False, "no abstract available to check"
        if p.year is None or not c.get("from_year", 0) <= p.year <= c.get("to_year", 9999):
            return False, f"published in {p.year}, outside the date range"
        if c.get("must_not_mention") and (word := mentions(c["must_not_mention"])):
            return False, f"mentions {word!r}"
        if c.get("must_mention"):
            word = mentions(c["must_mention"])
            return (True, f"mentions {word!r}") if word else (False, "mentions none of the required words")
        return True, "within the date range"

    def ask_approval(self, limit):
        shortlist = [self.book.papers[r["id"]] for r in self.book.screened if r["include"]][:max(1, min(limit, 50))]
        if not shortlist:
            raise ToolError("no included papers to approve")
        offered = {p.id for p in shortlist}
        self.book.approved = [p.id for p in self.approve(shortlist) if p.id in offered]
        return f"{len(self.book.approved)} of {len(shortlist)} approved: {', '.join(self.book.approved)}"

    def extract(self):
        if self.book.approved is None:
            raise ToolError("a person must approve the shortlist first")
        self.book.table = []
        for pid in self.book.approved:
            paper = self.book.papers[pid]
            self.book.table.append({"id": pid, **{k: q for k, q in extract(paper).items() if check_quote(q, paper)}})
        return f"extracted from {len(self.book.table)} papers"

    def finish(self, quotes):
        """Every quote is checked. One bad quote rejects the whole answer."""
        for q in quotes:
            if not isinstance(q, dict) or set(q) != {"paper", "quote"} or not isinstance(q["quote"], str):
                raise ToolError('each quote must look like {"paper": id, "quote": text}')
            if q["paper"] not in (self.book.approved or []):
                raise ToolError(f"{q['paper']} is not an approved paper")
            if not check_quote(q["quote"], self.book.papers[q["paper"]]):
                raise ToolError(f"this quote is not in {q['paper']}: {q['quote'][:80]!r}")
        self.book.summary = quotes
        return "done"
