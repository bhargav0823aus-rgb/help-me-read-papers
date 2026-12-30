"""Score how well papers match a question (BM25), and combine several rankings into one."""
import math
import re
from collections import Counter

STOP = set("a an and are as at be been by can do does for from had has have how in into is it its of on or that the their "
           "there these this those to used using was were what when where which who why will with within about between "
           "effect effects impact study studies review systematic literature".split())


def terms(text):
    words = re.findall(r"[a-z][a-z0-9-]+", text.lower())
    return [re.sub(r"(?<=[a-z]{3})(ies|es|s)$", lambda m: "y" if m[1] == "ies" else "", w) for w in words if w not in STOP]


def bm25(question, texts, k=1.2, b=0.75):
    docs = [Counter(terms(t)) for t in texts]
    lengths = [sum(d.values()) for d in docs]
    mean = sum(lengths) / max(len(docs), 1) or 1
    wanted = set(terms(question))
    df = {t: sum(t in d for d in docs) for t in wanted}
    idf = {t: math.log(1 + (len(docs) - n + 0.5) / (n + 0.5)) for t, n in df.items()}
    return [sum(idf[t] * d[t] * (k + 1) / (d[t] + k * (1 - b + b * n / mean)) for t in wanted if d[t])
            for d, n in zip(docs, lengths)]


def fuse(*score_lists, k=60):
    """Reciprocal rank fusion. Equal scores share a rank."""
    total = [0.0] * len(score_lists[0])
    for scores in score_lists:
        rank = {s: i for i, s in enumerate(sorted(set(scores), reverse=True), 1)}
        total = [t + 1 / (k + rank[s]) for t, s in zip(total, scores)]
    return total


def distinctive_terms(question, papers, n=3):
    """Words that are common in the best papers but missing from the question."""
    known = set(terms(question))
    counts = Counter(t for p in papers for t in set(terms(p.text())))
    return [t for t, c in counts.most_common() if t not in known and len(t) > 3 and c >= 2][:n]
