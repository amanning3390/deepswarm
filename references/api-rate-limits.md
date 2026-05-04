# API Rate Limit Lessons

From generating 31,000+ DeepSeek API calls across 12 batches:

## Failure Modes

### 144 workers simultaneous launch → 74% failure
- Error: HTTP 429 (rate limit) or connection pool exhaustion
- Root cause: All workers hitting API within same 100ms window
- Fix: 8/batch + 5s stagger → 99.95% success

### HTTP 402 → API balance depleted
- Error: HTTP 402 Payment Required
- Root cause: Account ran out of credits mid-generation
- Fix: Monitor balance, add funds before large runs

### 1s stagger insufficient at 8192 max_tokens
- Error: Progressively increasing 429 errors after ~30 traces
- Root cause: Longer calls (70s+) overlap despite 1s stagger
- Fix: 5s stagger for calls >30s, 10s for calls >60s

## Proven Configurations

| Workers | Stagger | Max Tokens | Success | Trace Rate |
|---------|---------|------------|---------|------------|
| 8 | 5s | 4096 | 99.9% | 55/hr/worker |
| 8 | 5s | 8192 | 99.95% | 35/hr/worker |
| 16 | 5s | 4096 | 99.8% | 55/hr/worker |
| 16 | 1s | 4096 | 95% | 55/hr/worker |
| 144 | 0s | 4096 | 26% | — |
