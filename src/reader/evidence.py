"""Pull quotes from abstracts, and confirm that every quote really is in its source."""
import re

CUES = {
    "aim": r"\b(aims?|objectives?|purpose|investigates?|examines?|explores?|this (?:study|paper|article|review)|we (?:study|ask|propose))\b",
    "method": r"\b(methods?|survey(?:ed)?|interviews?|experiments?|regression|randomi[sz]ed|participants|sample|dataset|data (?:from|were)|"
              r"we (?:used|collected|analy[sz]ed|conducted)|searched|databases?)\b",
    "finding": r"\b(results?|findings?|found|shows?|showed|suggests?|indicates?|reveals?|revealed|conclu\w+|demonstrates?)\b",
    "limitation": r"\b(limitations?|limited (?:by|to)|future research|further research|caution|small sample|bias)\b",
}


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text) if len(s.split()) > 4]


def extract(paper):
    """The best sentence for each heading, copied exactly. A heading with no clear sentence is left out."""
    parts, out, used = sentences(paper.abstract), {}, set()
    for name, cue in CUES.items():
        scored = []
        for i, s in enumerate(parts):
            hits = len(re.findall(cue, s, re.I))
            place = i / max(len(parts) - 1, 1)  # aims come early in an abstract, findings and limits late
            if hits and i not in used:
                scored.append((hits + {"aim": 1 - place, "method": 0.5, "finding": place, "limitation": place}[name], -i))
        if scored:
            i = -max(scored)[1]
            used.add(i)
            out[name] = parts[i]
    return out


def normalise(text):
    return " ".join(re.sub(r"[‘’]", "'", re.sub(r"[“”]", '"', text)).split()).lower()


def check_quote(quote, paper):
    """True only if the words appear in the source, in the same order, with nothing changed."""
    return bool(normalise(quote)) and normalise(quote) in normalise(paper.text())
