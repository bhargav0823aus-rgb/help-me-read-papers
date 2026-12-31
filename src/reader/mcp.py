"""A small Model Context Protocol server, so AI apps can use the paper tools.

It speaks JSON-RPC over standard input and output, one message per line. It offers read-only tools.
"""
import json
import sys

from .evidence import check_quote, extract
from .papers import OpenAlex
from .rank import bm25

VERSION = "2025-06-18"


def schema(**props):
    return {"type": "object", "properties": {k: {"type": "string", "description": v} for k, v in props.items()},
            "required": list(props), "additionalProperties": False}


TOOLS = [
    {"name": "search_papers", "description": "Search OpenAlex for research papers. Returns the ten best matches.",
     "inputSchema": schema(query="What to look for")},
    {"name": "paper_evidence", "description": "Exact quotes from one abstract: aim, method, finding and limitation.",
     "inputSchema": schema(paper_id="OpenAlex id, such as W3029489574")},
    {"name": "check_quote", "description": "Check whether a quote appears word for word in a paper's title or abstract.",
     "inputSchema": schema(paper_id="OpenAlex id", quote="The exact words to check")},
]


class Server:
    def __init__(self, source=None):
        self.source = source or OpenAlex()

    def call(self, name, args):
        if name == "search_papers":
            papers = self.source.search(args["query"])
            order = sorted(zip(bm25(args["query"], [p.text() for p in papers]), range(len(papers))), key=lambda r: (-r[0], r[1]))
            return [{"id": papers[i].id, "title": papers[i].title, "cite": papers[i].short_cite(), "doi": papers[i].doi}
                    for _, i in order[:10]]
        found = self.source.fetch([args["paper_id"]])
        if not found:
            raise ValueError("no paper with that id")
        if name == "paper_evidence":
            return {"title": found[0].title, "cite": found[0].short_cite(), "quotes": extract(found[0])}
        return {"in_source": check_quote(args["quote"], found[0])}

    def handle(self, message):
        """Returns the reply, or None when the message does not need one."""
        method, mid = message.get("method"), message.get("id")
        if mid is None:
            return None
        if method == "initialize":
            result = {"protocolVersion": VERSION, "capabilities": {"tools": {}},
                      "serverInfo": {"name": "literature-review-using-ai-agent", "version": "0.1.0"}}
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            params = message.get("params") or {}
            tool = next((t for t in TOOLS if t["name"] == params.get("name")), None)
            args = params.get("arguments") or {}
            if not tool:
                return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": "unknown tool"}}
            try:
                if set(args) != set(tool["inputSchema"]["required"]) or not all(isinstance(v, str) for v in args.values()):
                    raise ValueError(f"needs these text arguments: {tool['inputSchema']['required']}")
                body, failed = json.dumps(self.call(tool["name"], args), ensure_ascii=False), False
            except (ValueError, RuntimeError, OSError) as e:
                body, failed = str(e), True
            result = {"content": [{"type": "text", "text": body}], "isError": failed}
        else:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "method not found"}}
        return {"jsonrpc": "2.0", "id": mid, "result": result}


def main():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    server = Server()
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            message = json.loads(line)
            reply = server.handle(message) if isinstance(message, dict) else None
        except json.JSONDecodeError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "not valid JSON"}}
        if reply:
            print(json.dumps(reply, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
