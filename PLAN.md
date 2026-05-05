# DeepSwarm — Shareable Hermes Skill Plan

## What It Packages

The multi-worker parallel orchestration method from the DeepSeek reasoning traces project, packaged as a reusable Hermes skill that any user can install and use with their own API keys and tasks.

## Skill Structure

```
deepswarm/
├── SKILL.md                    # Main skill doc (triggers, usage, patterns)
├── references/
│   ├── api-rate-limits.md      # Lessons learned: stagger, batch size, error handling
│   └── generation-patterns.md  # v1 vs v2 prompts, JSON repair, template design
├── scripts/
│   ├── seed.py                # Seed generator CLI (simple + rich templates)
│   ├── swarm.py                # Core orchestrator: launch N workers with stagger
│   ├── worker.py               # Single worker: generates batch of traces via API
│   └── filter.py               # Quality filter with JSON repair
└── templates/
    └── prompts.py              # v2 prompt templates (30% Hermes, multi-step)
```

## SKILL.md Outline

Following hermes-agent-skill-authoring conventions:
- `name: deepswarm`
- `description: Use when spawning parallel AI workers for batch API generation.`
- Version 1.0.0, MIT license
- Tags: orchestration, parallel, workers, api-generation, swarm, batch
- Related skills: tmux-agent-orchestrator, hermes-agent

Sections:
1. Overview — what DeepSwarm is, when to use
2. Quick Start — 3-command install + run
3. Patterns — staggered launch, batch sizing, error recovery
4. Configuration — API keys, worker count, stagger delay
5. Common Pitfalls — 144 workers = 402 flood, 8+batch+5s = 99.95%
6. Verification Checklist

## GitHub Repo

- Repo: `ning423/deepswarm`
- Users install via: `hermes skills tap add ning423/deepswarm`
- Or via: `hermes skills install deepswarm` from registry
- README.md with quick-start, examples, configuration

## Key Learnings to Encode

1. **8 workers max per batch** — 16 overloads API connections
2. **5-second stagger between workers** — prevents simultaneous connection flood
3. **JSON repair is essential** — V4 Pro produces ~17% malformed JSON
4. **v2 prompts double standard/spark yield** — 30% Hermes, length instructions
5. **8192 max_tokens for longer traces** — 4096 produces mostly nano
6. **Qwen tokenizer for accurate token counting** — tiktoken underestimates 2-3x
7. **Progress files per worker** — crash-resilient checkpointing
8. **Shell-loop with `&` and `sleep 5`** — simple, reliable, no dependencies
