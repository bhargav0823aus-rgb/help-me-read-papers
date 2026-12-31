# Code map: Literature Review Using an AI Agent

Every file, class, method and function in this project: what it does, and why it is there.

![Code map](code-map.png)


## Files

| File | What it is for | Uses |
|---|---|---|
| [papers.py](../src/reader/papers.py) | Looks up research papers in OpenAlex. | nothing else here |
| [rank.py](../src/reader/rank.py) | Decides which papers fit a question best. | nothing else here |
| [evidence.py](../src/reader/evidence.py) | Picks quotes and checks them. | nothing else here |
| [tools.py](../src/reader/tools.py) | The only things the agent is allowed to do. | [evidence.py](#evidencepy), [rank.py](#rankpy) |
| [agent.py](../src/reader/agent.py) | Decides what to do next, again and again. | [rank.py](#rankpy), [tools.py](#toolspy) |
| [report.py](../src/reader/report.py) | Writes the result as a readable page. | nothing else here |
| [cli.py](../src/reader/cli.py) | The command you type. | [agent.py](#agentpy), [papers.py](#paperspy), [report.py](#reportpy), [tools.py](#toolspy) |
| [mcp.py](../src/reader/mcp.py) | Lets AI apps use the paper tools. | [evidence.py](#evidencepy), [papers.py](#paperspy), [rank.py](#rankpy) |
| [evaluate.py](../src/reader/evaluate.py) | Tests the agent against published reviews. | [agent.py](#agentpy), [evidence.py](#evidencepy), [papers.py](#paperspy), [rank.py](#rankpy), [tools.py](#toolspy) |

## papers.py

Looks up research papers in OpenAlex.

OpenAlex answers a limited number of requests a day without a key, and more with a free one. Every reply is saved on your computer under a name made from the question. If you ask the same again, no request is sent, and the test can be repeated with the same data.

OpenAlex does not store abstracts as text. It stores a list of words with their positions, and `rebuild_abstract` puts them back in order.

| Name | What it does | Why it is there | Used by |
|---|---|---|---|
| [`class Paper`](../src/reader/papers.py#L18) | One paper: title, year, abstract, authors and references | Everything the agent knows about a paper | `to_paper` |
| [`.text()`](../src/reader/papers.py#L29) | The title and abstract together | Used for ranking and for checking quotes | `RulePlanner.next` in agent.py, `main` in evaluate.py, `check_quote` in evidence.py, `Server.call` in mcp.py and 4 more |
| [`.short_cite()`](../src/reader/papers.py#L32) | Writes a short reference such as "Lee et al. (2020)" | Keeps the tables in the report readable | `ask_person` in cli.py, `Server.call` in mcp.py, `markdown` in report.py |
| [`rebuild_abstract()`](../src/reader/papers.py#L38) | Puts an abstract back in order<br>*Takes* `index` | OpenAlex stores words with their positions | `to_paper` |
| [`to_paper()`](../src/reader/papers.py#L44) | Turns a reply from OpenAlex into a Paper<br>*Takes* `record` | Keeps the rest of the code independent of their format | `OpenAlex.fetch`, `OpenAlex.search` |
| [`class OpenAlex`](../src/reader/papers.py#L55) | Sends requests and saves every reply | A repeated question costs nothing | `Server.__init__` in mcp.py, `main` in cli.py, `main` in evaluate.py |
| [`.__init__()`](../src/reader/papers.py#L56) | Sets the folder for saved replies and the pause between requests<br>*Takes* `cache='cache'`, `pause=0.3` | Polite to a free service | runs when you create one |
| [`._get()`](../src/reader/papers.py#L59) | Fetches one page, trying again if the service is busy<br>*Takes* `params` | The only place that contacts OpenAlex. Every reply is saved, so nothing is asked twice | `.search()`, `.fetch()` |
| [`.search()`](../src/reader/papers.py#L81) | Finds papers for a query<br>*Takes* `query`, `limit=100`, `before=None` | Can be limited to papers before a certain year | `main` in evaluate.py, `pick_review` in evaluate.py, `Server.call` in mcp.py, `Tools.search` in tools.py |
| [`.fetch()`](../src/reader/papers.py#L87) | Gets papers by their numbers<br>*Takes* `ids` | Used for following references | `main` in evaluate.py, `Server.call` in mcp.py, `Tools.follow_references` in tools.py |

## rank.py

Decides which papers fit a question best.

The question is reduced to its important words. *How do companies greenwash?* becomes *company* and *greenwash*. Then BM25 counts how often they appear in each paper and gives more weight to rare ones.

`distinctive_terms` finds the words for the second search. It looks for words that many of the best papers use and that the question did not contain.

| Name | What it does | Why it is there | Used by |
|---|---|---|---|
| [`terms()`](../src/reader/rank.py#L11) | Splits text into simple word stems<br>*Takes* `text` | "Studies" and "study" should match | `RulePlanner.next` in agent.py, `bm25`, `distinctive_terms` |
| [`bm25()`](../src/reader/rank.py#L16) | Scores texts against a question<br>*Takes* `question`, `texts`, `k=1.2`, `b=0.75` | The standard formula for keyword search | `RulePlanner.next` in agent.py, `Server.call` in mcp.py, `Tools.ranked` in tools.py, `Tools.screen` in tools.py and 1 more |
| [`fuse()`](../src/reader/rank.py#L27) | Combines several rankings<br>*Takes* `*score_lists`, `k=60` | Mixes "matches the words" with "often cited by good results" | `Tools.screen` in tools.py |
| [`distinctive_terms()`](../src/reader/rank.py#L36) | Finds words that good results share but the question lacks<br>*Takes* `question`, `papers`, `n=3` | Makes a better second search | `RulePlanner.next` in agent.py |

## evidence.py

Picks quotes and checks them.

An abstract usually follows a pattern: first the aim, then the method, then the results. Each heading has its own signal words, and the position of the sentence decides between two that fit equally well.

`check_quote` is short but it carries the whole project. Spaces, capitals and the shape of quotation marks may differ. Everything else has to be the same.

| Name | What it does | Why it is there | Used by |
|---|---|---|---|
| [`sentences()`](../src/reader/evidence.py#L13) | Cuts an abstract into sentences<br>*Takes* `text` | Quotes are whole sentences | `extract` |
| [`extract()`](../src/reader/evidence.py#L17) | Finds the aim, method, finding and limitation<br>*Takes* `paper` | Fills the evidence table with exact quotes | `Server.call` in mcp.py, `Tools.extract` in tools.py, `main` in evaluate.py |
| [`normalise()`](../src/reader/evidence.py#L34) | Ignores differences in spaces, capitals and quotation marks<br>*Takes* `text` | These do not change what was said | `check_quote` |
| [`check_quote()`](../src/reader/evidence.py#L38) | Confirms that a quote is really in the source<br>*Takes* `quote`, `paper` | The most important safety check here | `Server.call` in mcp.py, `Tools.extract` in tools.py, `Tools.finish` in tools.py, `main` in evaluate.py |

## tools.py

The only things the agent is allowed to do.

Whatever the planner wants, it has to go through `run`. The name must be one of six, and the inputs must have exactly the right names and types. Otherwise nothing happens, and the planner gets a message that says what was wrong.

The tools also depend on each other. `extract` refuses to work before a person has approved the list, and `finish` refuses quotes that are not in the paper.

| Name | What it does | Why it is there | Used by |
|---|---|---|---|
| [`class Notebook`](../src/reader/tools.py#L11) | Holds the papers, screening decisions, approvals and quotes so far | Every tool reads from it and writes to it, so nothing gets lost | `main` in cli.py, `main` in evaluate.py |
| [`class ToolError`](../src/reader/tools.py#L22) | An action that was refused, with a reason | The agent can read the reason and try again | `LLMPlanner.next` in agent.py, `Tools.ask_approval`, `Tools.extract`, `Tools.finish` and 4 more |
| [`class Tools`](../src/reader/tools.py#L26) | The six actions and their limits | The limits are in code, so no model can talk its way past them | `main` in cli.py, `main` in evaluate.py |
| [`.__init__()`](../src/reader/tools.py#L27) | Connects the source, the notebook and the person<br>*Takes* `source`, `notebook`, `approve=None` | Tests can use a made-up source | runs when you create one |
| [`.run()`](../src/reader/tools.py#L39) | Checks the name and inputs of an action, then runs it<br>*Takes* `name`, `args` | It is the only way in, so no action can skip the checks | `run` in agent.py |
| [`._add()`](../src/reader/tools.py#L50) | Adds new papers to the notebook<br>*Takes* `papers` | Skips papers that are already there | `.search()`, `.follow_references()` |
| [`.ranked()`](../src/reader/tools.py#L55) | Lists the papers by how well they match | Used by two of the actions | `.follow_references()`, `.screen()` |
| [`.search()`](../src/reader/tools.py#L60) | Sends a query to OpenAlex and adds the results to the notebook<br>*Takes* `query` | Action 1. Replies are saved, so repeating a search costs nothing | `.run()`, when the agent asks for it |
| [`.follow_references()`](../src/reader/tools.py#L67) | Adds papers that several good results cite<br>*Takes* `sources=25`, `take=100` | Action 2: finds work that uses other words | `.run()`, when the agent asks for it |
| [`.screen()`](../src/reader/tools.py#L73) | Applies your criteria and records a reason for each paper | Action 3. You can see why every paper was kept or left out | `.run()`, when the agent asks for it |
| [`._decide()`](../src/reader/tools.py#L85) | Judges one paper against the criteria<br>*Takes* `p`, `c` | Returns yes or no, with the reason | `.screen()` |
| [`.ask_approval()`](../src/reader/tools.py#L100) | Shows you the shortlist and records which papers you keep<br>*Takes* `limit` | Action 4. Taking quotes is refused until this has happened | `.run()`, when the agent asks for it |
| [`.extract()`](../src/reader/tools.py#L108) | Takes exact quotes from each approved paper and fills in the evidence table | Action 5. It works only on papers that you approved | `.run()`, when the agent asks for it |
| [`.finish()`](../src/reader/tools.py#L117) | Checks every final quote and ends the work<br>*Takes* `quotes` | Action 6: one bad quote rejects the answer | `.run()`, when the agent asks for it |

## agent.py

Decides what to do next, again and again.

`run` is the loop itself, and it is short: ask the planner, carry out the action, write down what happened, repeat. There are two planners with the same method `next`, so that the loop does not need to know which one it has.

`RulePlanner` follows a fixed order. `LLMPlanner` sends the current state to a language model and expects one JSON object back.

| Name | What it does | Why it is there | Used by |
|---|---|---|---|
| [`class RulePlanner`](../src/reader/agent.py#L17) | Follows a fixed plan, with no language model | Works for everyone, at no cost | `main` in cli.py, `main` in evaluate.py |
| [`.__init__()`](../src/reader/agent.py#L18) | Sets the length of the shortlist<br>*Takes* `shortlist=10` | You can change it on the command line | runs when you create one |
| [`.next()`](../src/reader/agent.py#L21) | Chooses the next action from what has been done<br>*Takes* `book`, `history` | Search, search again, follow references, screen and so on | `run` |
| [`class LLMPlanner`](../src/reader/agent.py#L47) | Lets a language model choose the next action | Optional. It gets the same tools and the same limits as the fixed plan | `main` in cli.py |
| [`.__init__()`](../src/reader/agent.py#L50) | Writes the instructions for the model<br>*Takes* `tools`, `ask=None` | Lists the tools and the rules | runs when you create one |
| [`.next()`](../src/reader/agent.py#L55) | Asks the model and reads its reply<br>*Takes* `book`, `history` | A muddled reply becomes an error it can recover from | `run` |
| [`call_model()`](../src/reader/agent.py#L67) | Sends the messages to a language model<br>*Takes* `messages` | Works with any server in the common format | `LLMPlanner.__init__` |
| [`run()`](../src/reader/agent.py#L78) | The loop: choose, act, record<br>*Takes* `planner`, `tools`, `max_steps=15`, `log=None` | Stops at a step limit, so it can never run forever | `main` in cli.py, `main` in evaluate.py |

## report.py

Writes the result as a readable page.

The report also lists papers that were left out (up to 20 of them), with the reason, and every step that was taken. If the agent stopped early, a warning at the top says so.

| Name | What it does | Why it is there | Used by |
|---|---|---|---|
| [`cell()`](../src/reader/report.py#L4) | Makes text safe for a table<br>*Takes* `text` | A stray mark would break the layout | `markdown` |
| [`markdown()`](../src/reader/report.py#L8) | Writes the table, what was left out, and every step taken<br>*Takes* `book`, `history` | You can see how the answer was reached | `main` in cli.py |

## cli.py

The command you type.

This is where a person comes in. The program prints the list, waits, and you type the numbers of the papers that should go.

| Name | What it does | Why it is there | Used by |
|---|---|---|---|
| [`ask_person()`](../src/reader/cli.py#L14) | Shows the shortlist and lets you remove papers<br>*Takes* `papers` | This is the approval step | `main` |
| [`main()`](../src/reader/cli.py#L25) | Reads your question, runs the agent and saves the report | Every run gets its own folder, so nothing is overwritten | you, from the command line |

## mcp.py

Lets AI apps use the paper tools.

The Model Context Protocol lets an AI app use tools that were written by somebody else. The messages are JSON, one per line. This server offers three tools, and all of them only read.

| Name | What it does | Why it is there | Used by |
|---|---|---|---|
| [`schema()`](../src/reader/mcp.py#L15) | Describes the inputs of a tool<br>*Takes* `**props` | AI apps need this to know how to call it | `TOOLS` |
| [`class Server`](../src/reader/mcp.py#L30) | Answers messages from an AI app | Offers three read-only tools | `main` |
| [`.__init__()`](../src/reader/mcp.py#L31) | Connects to OpenAlex, or to a source that you pass in<br>*Takes* `source=None` | The tests use a made-up source, so they need no internet | runs when you create one |
| [`.call()`](../src/reader/mcp.py#L34) | Runs one of three tools: search, get evidence or check a quote<br>*Takes* `name`, `args` | All three only read, so an AI app cannot change anything | `.handle()` |
| [`.handle()`](../src/reader/mcp.py#L47) | Reads one message and writes the reply<br>*Takes* `message` | Follows the Model Context Protocol | `main` |
| [`main()`](../src/reader/mcp.py#L77) | Reads messages line by line and answers them | Started by the AI app | you, from the command line |

## evaluate.py

Tests the agent against published reviews.

The test uses reviews that experts have already published. The list of papers behind such a review serves as the answer key. The review itself is hidden from the agent, and only papers from before it came out are searched.

The topics and the rule for choosing a review were fixed before the scores were known. Two of them turned out to fit badly, and they stayed in.

| Name | What it does | Why it is there | Used by |
|---|---|---|---|
| [`pick_review()`](../src/reader/evaluate.py#L23) | Chooses a published review with a fixed rule<br>*Takes* `source`, `topic` | So that I could not pick the easy ones | `main` |
| [`recall()`](../src/reader/evaluate.py#L31) | Works out how many of the review's papers the agent found<br>*Takes* `found`, `truth`, `k` | The main score: experts already decided which papers matter | `main` |
| [`corrupt()`](../src/reader/evaluate.py#L35) | Makes a small change to a quote<br>*Takes* `quote`, `rng` | Tests whether the checker notices | `main` |
| [`main()`](../src/reader/evaluate.py#L50) | Runs eight topics and 1,000 quote checks | Produces the numbers in the README | you, from the command line |

## Tests

Each test checks one promise that the code makes.

**[test_reader.py](../tests/test_reader.py)**

- Rule planner finishes with checked quotes
- Nothing is extracted without approval
- The person can remove papers but not add them
- Criteria
- Bad actions are refused
- Language model planner recovers from mistakes and cannot invent quotes
- The loop stops at the step limit
- Extracted quotes are exact and in the right place
- Quote check forgives spacing but not wording
- Openalex records
- Ranking
- Command line copes with names a windows terminal cannot print
- Mcp messages
- Mcp server as a real process
