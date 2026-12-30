"""Can the agent find what human experts found?

For each topic, take a published systematic review and hide it. Ask the agent the review's question,
limited to papers from before the review came out, then count how many of the review's own references
the agent found. The reviews are picked by a fixed rule, not by hand.
"""
import json
import random
from pathlib import Path

from .agent import RulePlanner, run
from .evidence import check_quote, extract
from .papers import OpenAlex
from .rank import bm25
from .tools import Notebook, Tools

TOPICS = [
    "greenwashing", "telehealth for older adults", "gamification in education", "urban green space and mental health",
    "machine learning for sepsis prediction", "food waste in households", "remote work and productivity", "microplastics in drinking water",
]


def pick_review(source, topic):
    """The first search result from 2015 to 2023 titled as a systematic review, with 30 to 150 references."""
    for p in source.search(f"{topic} systematic review", before=2024):
        if "systematic" in p.title.lower() and "review" in p.title.lower() and (p.year or 0) >= 2015 and 30 <= len(p.references) <= 150:
            return p
    return None


def recall(found, truth, k):
    return len(set(found[:k]) & truth) / len(truth)


def corrupt(quote, rng):
    """Small changes that a careless reader would miss."""
    words = quote.split()
    i = rng.randrange(1, len(words) - 1)
    how = rng.choice(["drop", "swap", "replace"])
    if how == "drop":
        words.pop(i)
    elif how == "swap":
        words[i], words[i + 1] = words[i + 1], words[i]
    else:
        words[i] = rng.choice(["not", "significantly", "42%", "rarely"])
    changed = " ".join(words)
    return changed if changed.lower() != quote.lower() else None


def main():
    source, rows, papers = OpenAlex(), [], {}
    for topic in TOPICS:
        review = pick_review(source, topic)
        if review is None:
            print(f"{topic}: no review matched the rule")
            continue
        truth = {p.id for p in source.fetch(review.references) if p.title and (p.year or 9999) <= review.year}
        book = Notebook(topic, {"to_year": review.year}, never={review.id})
        history = run(RulePlanner(), Tools(source, book))
        single = [p for p in source.search(" ".join(topic.split()), before=review.year + 1) if p.id != review.id]
        order = sorted(zip(bm25(topic, [p.text() for p in single]), range(len(single))), key=lambda r: (-r[0], r[1]))
        baseline, agent = [single[i].id for _, i in order], [r["id"] for r in book.screened]
        rows.append({"topic": topic, "review": review.id, "title": review.title, "year": review.year, "references": len(truth),
                     "one_search_100": round(recall(baseline, truth, 100), 3), "agent_100": round(recall(agent, truth, 100), 3),
                     "agent_all": round(recall(agent, truth, len(agent)), 3), "agent_found": len(agent),
                     "finished": history[-1]["tool"] == "finish" and history[-1]["ok"], "steps": len(history)})
        papers.update(book.papers)
        print(rows[-1], flush=True)
    mean = {k: round(sum(r[k] for r in rows) / len(rows), 3) for k in ("one_search_100", "agent_100", "agent_all")}

    rng, real, fake_caught, fakes = random.Random(0), 0, 0, 0
    quotes = [(q, p) for p in papers.values() for q in extract(p).values()]
    rng.shuffle(quotes)
    quotes = quotes[:1000]
    for q, p in quotes:
        real += check_quote(q, p)
        if bad := corrupt(q, rng):
            fakes += 1
            fake_caught += not check_quote(bad, p)
    report = {"topics": rows, "mean_recall": mean, "requests_to_openalex": source.requests,
              "quote_check": {"real_quotes": len(quotes), "accepted": real, "altered_quotes": fakes, "caught": fake_caught}}
    Path("results").mkdir(exist_ok=True)
    Path("results/metrics.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "topics"}, indent=2))


if __name__ == "__main__":
    main()
