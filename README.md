# Help Me Read Papers

An agent that takes a research question, finds papers, screens them against your criteria and fills in an evidence table. Every statement in the table is an exact quote, checked against its source.

It is meant to give a literature review a head start. It does not replace one, and the results below show why.

## What it does

```
question ─► search twice ─► follow shared references ─► screen ─► YOU approve ─► extract quotes ─► check quotes ─► table
```

1. **Searches** [OpenAlex](https://openalex.org), then again with extra words learned from the first results.
2. **Follows references** that several good papers share, to find work that uses different wording.
3. **Screens** on your criteria and records a reason for every paper it leaves out.
4. **Stops and asks you** to approve the shortlist.
5. **Extracts** the aim, method, finding and limitation as exact quotes, or writes "not stated".
6. **Checks** each quote against the abstract. One wrong word and it is rejected.

## Does it work?

I picked eight topics, found a published systematic review for each using a fixed rule, and hid that review from the agent. Then I counted how many of the review's own references the agent found.

| Topic | One search (100 papers) | Agent, top 100 | Agent, everything it found |
|---|---|---|---|
| Greenwashing | 32% | 32% | **60%** |
| Food waste in households | 25% | 22% | **46%** |
| Urban green space and mental health | 18% | 25% | **41%** |
| Microplastics in drinking water | 15% | 19% | **26%** |
| Machine learning for sepsis | 19% | 12% | **23%** |
| Telehealth for older adults | 11% | 11% | **14%** |
| Gamification in education | 2% | 3% | **6%** |
| Remote work and productivity | 0% | 0% | **2%** |
| **Average** | **15%** | **15%** | **27%** |

What this means:

- **Following references finds more**, but the agent looks at about 220 papers to do it. Compared at 100 papers each, it is no better than one good search.
- **It misses most of what experts include.** Never use it as the only search in a systematic review.
- The lowest scores come partly from the test itself. The rule matched "remote work and productivity" to a review about wellbeing, and "gamification in education" to one about physical education. I kept them rather than choosing topics that look better.

**Quote checker:** accepted 1,000 of 1,000 real quotes and rejected 1,000 of 1,000 with one word dropped, swapped or replaced. It proves a quote is real. It cannot tell whether the quote is fair or in context.

## Two ways to run the agent

| | Rules (default) | Language model |
|---|---|---|
| Decides the next step | a fixed plan | the model |
| Needs | nothing | any server with an OpenAI-style API |
| Tested | on the eight topics above | with scripted replies only, not yet with a real model |

Both have the same limits, enforced in code and not in the prompt: only six known actions, a maximum number of steps, your approval before extraction, and quotes that must exist. The [tests](tests/test_reader.py) include a model that asks for a shell command, replies with nonsense and tries to change a number in a quote. All three are refused.

## Code map

![Every file and function](docs/code-map.png)

Each box is a file. Orange boxes are the ones you run, and arrows show which file uses which. **[Read the full guide](docs/CODE_MAP.md)** for what each of the 54 functions, classes and methods does, why it is there, and what uses it.

## Run it

It needs Python 3.10 or later and no other packages.

```bash
pip install -e .[dev]
python -m pytest                 # 23 tests, no internet needed
read-papers "how do companies greenwash" --from-year 2015 --must-mention greenwash
python -m reader.evaluate        # repeats the test above
```

Reports are saved in `runs/`, with a list of every step taken. To use a language model, set `READER_LLM_URL` and `READER_LLM_MODEL`.

### Use it from an AI app

`read-papers-mcp` is a Model Context Protocol server with three read-only tools: `search_papers`, `paper_evidence` and `check_quote`. Add it to any app that supports MCP:

```json
{"mcpServers": {"papers": {"command": "read-papers-mcp"}}}
```

## Limits

- It reads abstracts, not full papers. Many limitations are only stated in the full text.
- OpenAlex has no abstract for some papers. Those are left out, with that reason recorded.
- Quotes are chosen by cue words such as "results show", which can pick the wrong sentence.
- Your question is sent to OpenAlex. Do not include confidential details.
