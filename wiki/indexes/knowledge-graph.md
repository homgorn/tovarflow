---
id: "knowledge-graph"
title: "Knowledge graph"
tags:
  - graph
  - index
sources: []
confidence: "measured"
updated: "2026-11-30"
---

# Knowledge graph

**Nodes:** 459 · **Edges:** 515 · Generated: 2026-11-30

Merged from the Q-Parser corpus graph and the research graph. JSON and GraphML are in `data/`.

## Node types

| Type | Count |
|---|---|
| `page` | 128 |
| `format` | 72 |
| `platform` | 71 |
| `marketplace` | 68 |
| `concept` | 19 |
| `asset` | 18 |
| `endpoint` | 16 |
| `claim` | 15 |
| `research_track` | 12 |
| `limit` | 7 |
| `adr` | 7 |
| `plan` | 4 |
| `entity` | 3 |
| `layer` | 3 |
| `risk` | 3 |
| `mcp_server` | 2 |
| `plugin` | 1 |
| `site` | 1 |
| `cms` | 1 |
| `commerce` | 1 |
| `theme` | 1 |
| `seo` | 1 |
| `project` | 1 |
| `storefront` | 1 |
| `spec` | 1 |
| `diagnostic` | 1 |
| `queue` | 1 |

## Edge types

| Relation | Count |
|---|---|
| `CONTAINS` | 119 |
| `DOCUMENTS` | 92 |
| `EXPORTS_TO` | 72 |
| `IN_CATEGORY` | 72 |
| `IN_LAYER` | 68 |
| `OPERATES_ON` | 21 |
| `REUSED_IN` | 18 |
| `HAS_CLAIM` | 15 |
| `EVIDENCED_BY` | 15 |
| `LIMITS` | 4 |
| `INCLUDES` | 3 |
| `USES` | 3 |
| `AFFECTS` | 3 |
| `RUNS` | 2 |
| `IMPLEMENTS` | 2 |
| `ACTIVATES` | 1 |
| `EXPOSES` | 1 |
| `APPLIES_TO` | 1 |
| `INHERITS_TO` | 1 |
| `CONSUMES` | 1 |
| `HAS_REPORT` | 1 |

## Files

- `data/knowledge.graph.json` — machine-readable.
- `data/knowledge.graphml` — Gephi / yEd.
- `data/qparser.graph.json` — corpus only.
- `data/research.graph.json` — research only.

## Query examples

```bash
python -c "import json; g=json.load(open('data/knowledge.graph.json')); print([n for n in g['nodes'] if n['type']=='marketplace'][:5])"
```
