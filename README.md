# Research Literature Agent

A tool-using AI agent that helps researchers search, screen and summarise academic papers, with a source for every statement.

> **Status: planned.** This repo holds the design and roadmap. No code or results yet.

## Goal

Take a research question, find relevant open-access papers, screen them against the researcher's inclusion criteria, and produce an evidence table that can be checked line by line.

## Design

| Tool | Purpose |
|---|---|
| `search_papers` | Query open scholarly APIs (OpenAlex, arXiv) |
| `fetch_paper` | Get metadata and open-access full text |
| `screen` | Apply the inclusion criteria and record the reason |
| `extract` | Fill a fixed schema: method, data, findings, limitations |
| `cite_check` | Confirm that each cited passage exists in the source |

The agent loop will be written directly first, so its behaviour is easy to inspect. The tools will then be exposed through a Model Context Protocol (MCP) server for reuse in other clients.

## Roadmap

- [ ] Tool functions with typed inputs, tests and rate limiting
- [ ] Agent loop with step and cost limits
- [ ] Human approval step after screening
- [ ] Citation checker that rejects unsupported statements
- [ ] MCP server and a small REST API
- [ ] Trace log of every tool call

## Evaluation plan

- Screening recall and precision against a published systematic review
- Share of citations that exist and support the statement
- Comparison with a single-prompt baseline on accuracy, cost and latency

## Responsible use

The agent supports a literature review and does not replace one. It uses open-access content, follows API terms, and is not designed for confidential or unpublished material.
