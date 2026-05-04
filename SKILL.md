---
name: deepswarm
description: Use when spawning parallel AI workers for batch API generation tasks. Orchestrates N workers with configurable stagger to avoid rate limits. Packaged from the DeepSeek Hermes Reasoning Traces project — 96 workers, 99.95% success rate.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [orchestration, parallel, workers, api-generation, swarm, batch, deepseek]
    related_skills: [tmux-agent-orchestrator, hermes-agent]
---

# DeepSwarm — Parallel AI Worker Orchestration

Spawn and coordinate multiple parallel API workers for batch generation tasks. Learned from generating 19,331 DeepSeek V4 Pro reasoning traces with 99.95% success across 96 workers.

## Overview

DeepSwarm takes a batch generation task (traces, translations, summaries, any API-callable work) and parallelizes it across N workers with staggered launch timing. Each worker runs independently, writes results to disk immediately, and checkpoints progress for crash resilience.

The core insight: API rate limits are a function of simultaneous connections, not total volume. **8 workers per batch + 5-second stagger = 99.95% success at any scale.**

## When to Use

- Generating large datasets via API calls (reasoning traces, synthetic data, translations)
- Any task where you need to make thousands of independent API calls
- Workloads that benefit from parallelization but risk rate limiting
- Batch processing that must survive interruptions (checkpointed, idempotent)

**Don't use for:**
- Tasks requiring inter-worker coordination (use `delegate_task` or tmux agents)
- Quick subtasks under 5 minutes (just use `delegate_task`)
- Interactive sessions needing mid-flight input (use tmux-agent-orchestrator)

## Quick Start

```bash
# Install the skill
hermes skills tap add ning423/deepswarm

# Set your API key (DeepSeek, OpenAI, etc.)
export DEEPSEEK_API_KEY=sk-...

# Launch a swarm — 8 workers, 1000 traces, 5s stagger
cd scripts && python3 swarm.py --total 1000 --workers 8 --stagger 5
```

## Architecture

```
Orchestrator (swarm.py)
  └─ Worker 0: python3 worker.py --start 0 --total 125
  └─ Worker 1: python3 worker.py --start 125 --total 125   (launched +5s)
  └─ Worker 2: python3 worker.py --start 250 --total 125   (launched +10s)
  └─ ...
  └─ Worker 7: python3 worker.py --start 875 --total 125   (launched +35s)
```

Each worker:
1. Generates seeds from templates
2. Calls API in a loop (multi-turn if needed)
3. Writes each result to disk immediately (`output/trace_XXXXXX.json`)
4. Checkpoints progress every 10 traces
5. Exits when batch complete

## Stagger Formula

The stagger delay needed depends on your API call duration:

| Call Duration | Workers/Batch | Stagger | Success Rate |
|--------------|---------------|---------|-------------|
| <10s | 16 | 1s | 99.9% |
| 30-60s | 8 | 5s | 99.95% |
| 60-90s | 8 | 10s | 99.9% |
| >90s | 4 | 15s | 99.9% |

**Rule of thumb:** stagger ≥ call_duration / workers × 2

## Prompt Templates

Workers use template files with weighted category distributions. See `templates/prompts.py`.

v1 (original): 20% Hermes-specific, mixed simple+multi-step
v2 (improved): 30% Hermes, 100% multi-step, explicit length instructions

v2 increased standard+spark yield from 3.8% to 6.4%.

## JSON Repair Filter

API-generated tool calls contain ~17% JSON errors (unescaped newlines, wrong format). The filter handles:

- `{"terminal", ...}` → `{"name": "terminal", ...}` (missing name key)
- Unescaped newlines in string values → escaped `\n`
- Unbalanced `<tool_call>` / `</tool_call>` tags → rejected

Pass rate: 28% without repair → 62% with repair.

## Common Pitfalls

1. **144 workers = guaranteed API flood (402/429 errors).** Stay at 8/batch with stagger.

2. **Forgetting to stagger between workers.** Even 2 workers launching at the same millisecond can trigger rate limits on slow APIs.

3. **Using tiktoken for ChatML format tokens.** cl100k_base underestimates Qwen tokens by 2-3x. Use `Qwen/Qwen3.6-27B` tokenizer for accurate counts.

4. **Not checkpointing progress.** If a worker dies after 120/125 traces, you lose them all without checkpoints. Checkpoint every 10 traces.

5. **Shell `&` without `wait`.** Without `wait`, the shell exits early and kills child workers. Always: `for ... & done; wait`

6. **max_tokens=4096 produces mostly nano traces.** Bump to 8192 for longer multi-turn traces.

7. **Not deleting error traces before restarting.** Error traces take up indices. Delete them before reusing indices.

## Verification Checklist

- [ ] API key set in environment (`DEEPSEEK_API_KEY` or equivalent)
- [ ] Worker count ≤ 8 per batch
- [ ] Stagger delay ≥ 5 seconds for 30-60s calls
- [ ] Output directory exists and is writable
- [ ] Progress files have unique names per worker
- [ ] Templates have weighted category distribution
- [ ] max_tokens set appropriately (4096 for quick, 8192 for deep)
- [ ] Error traces deleted before reusing indices
- [ ] `wait` command after all background workers in shell script
