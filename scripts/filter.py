#!/usr/bin/env python3
"""
DeepSwarm 2.0 — Quality filter with JSON repair.

Pipeline (3 passes):
  1. JSON repair: fix malformed tool_call blocks from API output (~17% error rate)
  2. Structural validation: think blocks, balanced tags, completeness
  3. Length filter: min/max character thresholds

Takes raw worker output and produces clean JSONL for downstream use.

Input:  --input-dir  (directory of task_XXXXXX.json files)
        --input      (single JSONL file)
Output: --output     (JSONL file of passing traces)
        --errors     (JSONL file of failed traces with reasons)

Architecture diagram target: 28% raw pass → 62% pass with repair.
"""
import os, sys, json, argparse, re
from pathlib import Path


# ── JSON REPAIR ──────────────────────────────────────────────────────

def repair_tool_call_block(content):
    """Fix common JSON errors in tool call blocks from API-generated output.

    Error 1: Missing "name" key — {"terminal", "arguments": {...}}
             → {"name": "terminal", "arguments": {...}}

    Error 2: Unescaped newlines in string values within JSON blocks.
    """
    # Error 1: Missing "name" key — find objects starting with the tool name
    # Pattern: {"TOOL_NAME", "arguments": ...} where TOOL_NAME is a bare string
    pattern = r'\{\s*"([a-z_]+)"\s*,\s*"arguments"'
    def fix_missing_name(m):
        tool = m.group(1)
        return f'{{"name": "{tool}", "arguments"'
    content = re.sub(pattern, fix_missing_name, content)

    # Error 2: Unescaped newlines inside JSON strings
    # Find JSON blocks (between <tool_call> tags or standalone {...})
    # and fix newlines within string values
    def fix_unescaped_newlines_in_json(match):
        block = match.group(0)
        # Find strings with embedded newlines and escape them
        # Only fix inside quoted strings that span multiple lines
        fixed = re.sub(
            r'"([^"\\]*\n[^"]*)"',
            lambda m: '"' + m.group(1).replace('\n', '\\n') + '"',
            block
        )
        return fixed

    # Fix tool_call blocks
    content = re.sub(
        r'<tool_call>\s*(\{.*?\})\s*</tool_call>',
        fix_unescaped_newlines_in_json,
        content,
        flags=re.DOTALL
    )

    return content


def validate_json_blocks(content):
    """Try to parse all JSON blocks in tool_calls. Returns (valid, errors)."""
    errors = []
    blocks = re.findall(r'\{[^{}]*"(?:name|arguments)"[^{}]*"arguments"\s*:\s*\{.*?\}\s*\}', content, re.DOTALL)

    if not blocks:
        if '<tool_call>' in content or '<function_call>' in content:
            errors.append("tool_call_present_but_unparseable")

    return len(errors) == 0, errors


# ── STRUCTURAL VALIDATION ────────────────────────────────────────────

def check_think_blocks(content):
    """Every response should have at least one <think> block for reasoning traces."""
    count = len(re.findall(r'<think>', content))
    if count == 0:
        return False, "no_think_blocks"
    return True, None


def check_tag_balance(content):
    """Ensure <think> and <tool_call> tags are balanced."""
    issues = []
    for tag in ['think', 'tool_call', 'tool_response']:
        opens = len(re.findall(f'<{tag}>', content))
        closes = len(re.findall(f'</{tag}>', content))
        if opens != closes:
            issues.append(f"unbalanced_{tag}_tags({opens}o/{closes}c)")
    if issues:
        return False, "; ".join(issues)
    return True, None


def check_has_tool_calls(content):
    """Trace should include at least one tool call."""
    if '<tool_call>' not in content:
        return False, "no_tool_calls"
    return True, None


def check_not_truncated(content):
    """Ensure response wasn't truncated mid-parse."""
    # Truncation indicators
    if content.rstrip().endswith(','):
        return False, "trailing_comma"
    if len(re.findall(r'"[^"]*$', content.strip()[-200:])) > 0:
        # Check for unclosed quote at end
        last_200 = content.strip()[-200:]
        if last_200.count('"') % 2 != 0:
            return False, "unclosed_quote"
    return True, None


# ── LENGTH FILTER ────────────────────────────────────────────────────

def check_length(content, min_chars=100, max_chars=50000):
    """Filter by response length."""
    length = len(content)
    if length < min_chars:
        return False, f"too_short({length}<{min_chars})"
    if length > max_chars:
        return False, f"too_long({length}>{max_chars})"
    return True, None


# ── MAIN FILTER PIPELINE ─────────────────────────────────────────────

def filter_trace(result, min_chars=100, max_chars=50000):
    """Run full 3-pass filter pipeline. Returns (passed, repaired_content, reasons)."""
    content = result.get("response", "")
    if not content and "error" in result:
        return False, "", [f"worker_error:{result.get('error')}"]

    if not content:
        return False, "", ["empty_response"]

    original = content
    repaired = repair_tool_call_block(content)
    was_repaired = (repaired != original)

    # Determine mode: trace format (has <think>/<tool_call>) vs general format
    is_trace = '<think>' in repaired or '<tool_call>' in repaired

    reasons = []

    # Pass 1: JSON repair validity (only for traces with tool_call blocks)
    if is_trace:
        valid, json_errors = validate_json_blocks(repaired)
        if json_errors:
            reasons.extend(json_errors)

    # Pass 2: Structural checks (only for traces)
    if is_trace:
        for check_fn in [check_think_blocks, check_tag_balance,
                         check_has_tool_calls, check_not_truncated]:
            ok, reason = check_fn(repaired)
            if not ok:
                reasons.append(reason)

    # Pass 3: Length filter (always applied)
    ok, reason = check_length(repaired, min_chars, max_chars)
    if not ok:
        reasons.append(reason)

    passed = len(reasons) == 0

    return passed, repaired, reasons, was_repaired


# ── CLI ──────────────────────────────────────────────────────────────

def load_traces(input_dir=None, input_file=None):
    """Load traces from directory of JSON files or a JSONL file."""
    traces = []
    if input_dir:
        for f in sorted(Path(input_dir).glob("task_*.json")):
            with open(f) as fh:
                traces.append(json.load(fh))
    elif input_file:
        with open(input_file) as fh:
            for line in fh:
                line = line.strip()
                if line:
                    traces.append(json.loads(line))
    return traces


def main():
    parser = argparse.ArgumentParser(description="DeepSwarm 2.0 — Quality Filter")
    parser.add_argument("--input-dir", help="Directory of task_XXXXXX.json files")
    parser.add_argument("--input", help="Single JSONL file")
    parser.add_argument("--output", default="filtered.jsonl", help="Output JSONL for passing traces")
    parser.add_argument("--errors", default="errors.jsonl", help="Output JSONL for failed traces with reasons")
    parser.add_argument("--min-chars", type=int, default=100, help="Minimum response length")
    parser.add_argument("--max-chars", type=int, default=50000, help="Maximum response length")
    parser.add_argument("--quiet", action="store_true", help="Suppress progress output")
    args = parser.parse_args()

    if not args.input_dir and not args.input:
        parser.error("Must specify --input-dir or --input")

    traces = load_traces(input_dir=args.input_dir, input_file=args.input)

    if not traces:
        print("No traces found.", file=sys.stderr)
        sys.exit(1)

    passed_traces = []
    failed_traces = []
    repaired_count = 0

    for trace in traces:
        ok, repaired, reasons, was_repaired = filter_trace(
            trace, min_chars=args.min_chars, max_chars=args.max_chars
        )

        trace["_content"] = repaired  # store repaired version
        trace["_was_repaired"] = was_repaired

        if was_repaired:
            repaired_count += 1

        if ok:
            passed_traces.append(trace)
        else:
            trace["_fail_reasons"] = reasons
            failed_traces.append(trace)

    # Write outputs
    with open(args.output, "w") as f:
        for t in passed_traces:
            # Strip internal filter fields from clean output
            clean = {k: v for k, v in t.items() if not k.startswith("_")}
            f.write(json.dumps(clean) + "\n")

    with open(args.errors, "w") as f:
        for t in failed_traces:
            f.write(json.dumps({k: v for k, v in t.items() if not k.startswith("_fail_reasons") and not k == "_was_repaired"} | {
                "reasons": t.get("_fail_reasons", [])
            }) + "\n")

    total = len(traces)
    pass_rate = len(passed_traces) / total * 100 if total > 0 else 0

    if not args.quiet:
        print(f"Total: {total} traces")
        print(f"Passed: {len(passed_traces)} ({pass_rate:.1f}%)")
        print(f"Failed: {len(failed_traces)} ({100-pass_rate:.1f}%)")
        print(f"Repaired: {repaired_count} traces ({repaired_count/total*100:.1f}%)")
        print(f"Output: {args.output}")
        print(f"Errors: {args.errors}")

    # Print top failure reasons
    if failed_traces and not args.quiet:
        from collections import Counter
        reason_counts = Counter()
        for t in failed_traces:
            for r in t.get("_fail_reasons", []):
                reason_counts[r] += 1
        print(f"\nTop failure reasons:")
        for reason, count in reason_counts.most_common(5):
            print(f"  {reason}: {count}")


if __name__ == "__main__":
    main()
