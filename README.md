# DeepSwarm — Parallel AI Worker Orchestration for Hermes Agent

Spawn N parallel API workers with configurable stagger. 96 workers, 99.95% success rate. Packaged from the [DeepSeek Hermes Reasoning Traces](https://huggingface.co/datasets/ning423/deepseek-hermes-reasoning-traces) project (19,331 traces, 192K tool calls).

## Install

```bash
hermes skills tap add ning423/deepswarm
```

## Quick Start

```bash
export DEEPSEEK_API_KEY=sk-...

# 8 workers, 1000 tasks, 5s stagger
python3 scripts/swarm.py --total 1000 --workers 8 --stagger 5
```

## What It Does

```
Orchestrator
  ├─ Worker 0 ─── API ─── output/trace_000000.json
  ├─ Worker 1 ─── API ─── output/trace_000125.json   (+5s)
  ├─ Worker 2 ─── API ─── output/trace_000250.json   (+10s)
  └─ ...
```

## Structure

```
deepswarm/
├── SKILL.md              # Hermes skill definition
├── README.md             # This file
├── scripts/
│   ├── swarm.py          # Orchestrator
│   └── worker.py         # Single worker
├── templates/
│   └── prompts.py        # Task templates
└── references/
    ├── api-rate-limits.md
    └── generation-patterns.md
```

## Key Findings

- 8 workers/batch + 5s stagger = 99.95% API success
- 144 workers simultaneous = 74% failure (402/429 flood)
- JSON repair filter: 28% → 62% pass rate
- v2 prompts: 2.7× more standard traces, 4.7× more spark traces
