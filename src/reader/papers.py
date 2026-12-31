"""Look up papers in OpenAlex, a free index of research. Every reply is saved, so repeats cost nothing."""
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

API = "https://api.openalex.org/works"
FIELDS = "id,title,publication_year,doi,abstract_inverted_index,referenced_works,cited_by_count,type,authorships"


@dataclass
class Paper:
    id: str
    title: str
    year: int | None = None
    abstract: str = ""
    doi: str | None = None
    authors: list = field(default_factory=list)
    references: list = field(default_factory=list)
    cited_by: int = 0
    type: str = ""

    def text(self):
        return f"{self.title}. {self.abstract}"

    def short_cite(self):
        names = [a.split()[-1] for a in self.authors if a.split()]
        who = names[0] if len(names) == 1 else f"{names[0]} et al." if names else "Unknown"
        return f"{who} ({self.year or 'no date'})"


def rebuild_abstract(index):
    """OpenAlex stores abstracts as {word: [positions]}."""
    placed = sorted((p, w) for w, positions in (index or {}).items() for p in positions)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", " ".join(w for _, w in placed))).strip()


def to_paper(record):
    return Paper(
        id=record["id"].rsplit("/", 1)[-1],
        title=re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", record.get("title") or "")).strip(),
        year=record.get("publication_year"), doi=record.get("doi"),
        abstract=rebuild_abstract(record.get("abstract_inverted_index")),
        authors=[a["author"]["display_name"] for a in record.get("authorships") or [] if a.get("author", {}).get("display_name")],
        references=[r.rsplit("/", 1)[-1] for r in record.get("referenced_works") or []],
        cited_by=record.get("cited_by_count") or 0, type=record.get("type") or "")


class OpenAlex:
    def __init__(self, cache="cache", pause=0.3):
        self.cache, self.pause, self.requests = Path(cache), pause, 0

    def _get(self, params):
        url = f"{API}?{urllib.parse.urlencode({**params, 'select': FIELDS})}"
        saved = self.cache / (hashlib.sha256(url.encode()).hexdigest()[:24] + ".json")
        if saved.exists():
            return json.loads(saved.read_text(encoding="utf-8"))
        full = url + (f"&api_key={os.environ['OPENALEX_API_KEY']}" if os.environ.get("OPENALEX_API_KEY") else "")
        for attempt in range(3):
            try:
                time.sleep(self.pause)
                self.requests += 1
                request = urllib.request.Request(full, headers={"User-Agent": "literature-review-using-ai-agent/0.1"})
                with urllib.request.urlopen(request, timeout=30) as r:
                    body = json.load(r)
                break
            except urllib.error.HTTPError as e:
                if e.code not in (429, 500, 502, 503) or attempt == 2:
                    raise RuntimeError(f"OpenAlex replied with error {e.code}") from None
                time.sleep(2 ** (attempt + 1))
        self.cache.mkdir(parents=True, exist_ok=True)
        saved.write_text(json.dumps(body), encoding="utf-8")
        return body

    def search(self, query, limit=100, before=None):
        params = {"search": query, "per-page": min(limit, 100)}
        if before:
            params["filter"] = f"to_publication_date:{before - 1}-12-31"
        return [to_paper(r) for r in self._get(params)["results"]]

    def fetch(self, ids):
        out = []
        for i in range(0, len(ids), 100):
            batch = ids[i:i + 100]
            out += [to_paper(r) for r in self._get({"filter": "openalex:" + "|".join(batch), "per-page": 100})["results"]]
        return out
