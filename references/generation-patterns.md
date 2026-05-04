# Generation Pattern Lessons

## v1 vs v2 Prompts

v1: 20% Hermes-specific, mixed simple+multi-step, 4096 max_tokens
- 85% nano, 11% budget, 3.4% standard, 0.5% spark
- 10.5% Hermes-specific tools

v2: 30% Hermes-specific, 100% multi-step, 8192 max_tokens, length instructions
- 82% nano, 11% budget, 5.1% standard, 1.3% spark  
- 12.6% Hermes-specific tools
- standard traces: 2.7x increase, spark traces: 4.7x increase

## JSON Repair

API-generated tool calls contain ~17% JSON errors:
1. `{"terminal", "arguments": {...}}` → missing `"name":` key
2. Unescaped newlines in multi-line strings
3. Unescaped quotes in shell commands

Repair function handles errors 1-2. Error 3 (unescaped quotes) is too complex for reliable repair — trace is rejected.
