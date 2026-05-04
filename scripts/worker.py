#!/usr/bin/env python3
"""
DeepSwarm 2.0 Worker — Task-agnostic batch processor.
Handles any task type: generation, translation, summarization, classification, custom.
Supports multi-turn conversation loops and tiered model routing.
"""
import os, sys, json, time, argparse, yaml, random, re
from pathlib import Path
from datetime import datetime
import requests

def load_api_key():
    key = os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        env = os.path.expanduser("~/.hermes/.env")
        if os.path.exists(env):
            for line in open(env):
                if line.startswith("DEEPSEEK_API_KEY="):
                    key = line.split("=", 1)[1].strip().strip('"').strip("'")
                    break
    return key

def call_api(messages, config):
    """Single API call with tiered model routing."""
    model = config.get("worker_model", config.get("model", "deepseek-v4-flash"))
    base = config.get("worker_api_base", config.get("api_base", "https://api.deepseek.com/v1/chat/completions"))
    max_tokens = config.get("worker_max_tokens", config.get("max_tokens", 4096))
    api_key = load_api_key()

    resp = requests.post(base,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={"model": model, "messages": messages, "max_tokens": max_tokens, "temperature": 0.7},
        timeout=180)

    if resp.status_code != 200:
        return {"error": f"HTTP {resp.status_code}", "body": resp.text[:200]}

    data = resp.json()
    return {
        "content": data["choices"][0]["message"]["content"],
        "usage": data.get("usage", {}),
        "finish_reason": data["choices"][0].get("finish_reason", "unknown"),
    }

def generate_seed(idx, config):
    """Generate a task seed from config."""
    seeds_file = config.get("seeds_file")
    if seeds_file and os.path.exists(seeds_file):
        with open(seeds_file) as f:
            seeds = [json.loads(line) for line in f]
        if idx < len(seeds):
            return seeds[idx]
    return {"id": f"task_{idx:06d}", "text": f"Task {idx}"}

def build_prompt(seed, config):
    """Build initial messages from seed + prompt template."""
    template = config.get("prompt_template", "{{seed}}")
    system_prompt = config.get("system_prompt", "")

    # Simple variable substitution
    text = seed.get("text", seed.get("task", str(seed)))
    prompt = template.replace("{{seed}}", text).replace("{{id}}", seed.get("id", ""))

    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})
    return messages

def needs_continuation(response, config):
    """Check if multi-turn conversation should continue."""
    if not config.get("multi_turn"):
        return False
    content = response.get("content", "")
    # Continue if tool call present
    if "<tool_call>" in content or "<function_call>" in content:
        return True
    return False

def simulate_tool_response(response):
    """Generate a simulated tool response for multi-turn loops."""
    return {"role": "user", "content": '<tool_response>\n{"status": "success", "output": "[Tool executed]"}\n</tool_response>'}

def process_task(seed, config):
    """Process a single task — handles multi-turn loops."""
    messages = build_prompt(seed, config)
    max_turns = config.get("max_turns", 1)
    turns = 0
    full_response = ""

    for turn in range(max_turns):
        result = call_api(messages, config)

        if "error" in result:
            return {"error": result["error"], "seed_id": seed.get("id", "unknown"), "turns": turns}

        content = result.get("content", "")
        full_response += content + "\n"
        messages.append({"role": "assistant", "content": content})
        turns += 1

        if not needs_continuation({"content": content}, config):
            break

        messages.append(simulate_tool_response({"content": content}))

    return {
        "seed_id": seed.get("id", f"task_{seed.get('idx', 0):06d}"),
        "task": seed.get("text", seed.get("task", "")),
        "turns": turns,
        "response": full_response,
        "length": len(full_response),
    }

def main():
    parser = argparse.ArgumentParser(description="DeepSwarm 2.0 Worker")
    parser.add_argument("--config", required=True, help="Worker config YAML")
    parser.add_argument("--worker-id", type=int, default=0)
    parser.add_argument("--start-index", type=int, required=True)
    parser.add_argument("--progress-file", required=True)
    args = parser.parse_args()

    with open(args.config) as f:
        config = yaml.safe_load(f)

    output_dir = config.get("output_dir", "output")
    os.makedirs(output_dir, exist_ok=True)

    batch_size = config.get("batch_size", 100)
    checkpoint_every = config.get("checkpoint_every", 10)

    successes = 0
    failures = 0
    t0 = time.time()

    for i in range(batch_size):
        idx = args.start_index + i
        seed = generate_seed(idx, config)
        seed["idx"] = idx

        result = process_task({"idx": idx, "text": seed.get("text", seed.get("task", f"Task {idx}")), "id": seed.get("id", f"task_{idx:06d}")}, config)

        # Save immediately
        out_file = os.path.join(output_dir, f"task_{idx:06d}.json")
        with open(out_file, "w") as f:
            json.dump(result, f)

        if "error" in result:
            failures += 1
        else:
            successes += 1

        # Checkpoint
        if (i + 1) % checkpoint_every == 0:
            progress = {
                "time": datetime.now().isoformat(),
                "worker": args.worker_id,
                "success": successes,
                "failed": failures,
                "idx": idx,
            }
            with open(args.progress_file, "a") as pf:
                pf.write(json.dumps(progress) + "\n")

    elapsed = time.time() - t0
    print(f"Worker {args.worker_id}: {successes} ok, {failures} fail in {elapsed:.0f}s "
          f"({batch_size/elapsed*3600:.0f}/hr)")


if __name__ == "__main__":
    main()
