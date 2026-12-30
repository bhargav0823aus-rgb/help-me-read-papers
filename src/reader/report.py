"""Write the evidence table as Markdown. Everything in quotation marks is copied from the abstract."""


def cell(text):
    return text.replace("|", "\\|").replace("\n", " ")


def markdown(book, history):
    finished = bool(history) and history[-1]["tool"] == "finish" and history[-1]["ok"]
    out = [f"# {book.question}", "", f"{len(book.papers)} papers found, {sum(r['include'] for r in book.screened)} met the "
           f"criteria, {len(book.approved or [])} approved.", ""]
    if not finished:
        out += ["**The agent stopped before finishing. Treat this as incomplete.**", ""]
    out += ["Quotes come from abstracts only. Read the full paper before relying on any of them.", "",
            "| Paper | Aim | Method | Finding | Limitation |", "|---|---|---|---|---|"]
    for row in book.table:
        p = book.papers[row["id"]]
        name = f"[{p.short_cite()}]({p.doi})" if p.doi else p.short_cite()
        cells = [f"“{cell(row[k])}”" if k in row else "not stated" for k in ("aim", "method", "finding", "limitation")]
        out.append(f"| {name}<br>{cell(p.title)} | " + " | ".join(cells) + " |")
    out += ["", "## Left out", "", "| Paper | Reason |", "|---|---|"]
    out += [f"| {cell(book.papers[r['id']].title)} | {r['reason']} |" for r in book.screened if not r["include"]][:20]
    out += ["", "## Steps taken", ""]
    out += [f"{h['step']}. `{h['tool']}` {'' if h['ok'] else '(failed) '}{h['result']}" for h in history]
    return "\n".join(out) + "\n"
