#!/usr/bin/env python3
"""
DeepSwarm 2.0 — Task-agnostic parallel worker orchestrator.
Auto-optimizes worker count + stagger. Tiered model delegation (V4 Pro → V4 Flash).

Usage:
  python3 swarm.py --task task.yaml --total 1000
  python3 swarm.py --task task.yaml --total 5000 --workers 6 --stagger 8
"""
import os, sys, time, subprocess, argparse, json, yaml
from pathlib import Path
from datetime import datetime

# ── Calibration table (pre-computed from 31K+ API calls) ──
CALIBRATION = [
    # (max_call_seconds, workers, stagger, success_rate)
    (10,  16, 1,  99.9),
    (30,  12, 2,  99.9),
    (60,   8, 5,  99.95),
    (90,   6, 10, 99.9),
    (999,  4, 15, 99.9),
]

def auto_config(task, total):
    """Auto-calculate optimal workers + stagger from task config."""
    # Run a calibration call to measure duration
    print("Running calibration call...")
    t0 = time.time()

    # Simple single-call test
    import requests
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        for line in open(os.path.expanduser("~/.hermes/.env")):
            if line.startswith("DEEPSEEK_API_KEY="):
                api_key = line.split("=", 1)[1].strip().strip('"').strip("'")
                break

    model = task.get("worker_model", "deepseek-v4-flash")
    base = task.get("worker_api_base", "https://api.deepseek.com/v1/chat/completions")
    max_tokens = task.get("worker_max_tokens", task.get("max_tokens", 4096))

    try:
        r = requests.post(base,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={"model": model, "messages": [
                {"role": "user", "content": "Respond with 'calibrated' and nothing else."}
            ], "max_tokens": 10, "temperature": 0},
            timeout=30)
        duration = time.time() - t0
        print(f"  Calibration: {duration:.1f}s (HTTP {r.status_code})")
    except Exception as e:
        print(f"  Calibration failed: {e}. Using defaults.")
        duration = 45  # assume 45s per call

    # Extrapolate to full call duration (calibration was minimal, real calls use max_tokens)
    adjusted = duration * (max_tokens / 10) * 0.3  # rough scaling factor
    print(f"  Estimated call duration: {adjusted:.1f}s (at {max_tokens} max_tokens)")

    # Pick best config from calibration table
    for max_sec, workers, stagger, rate in CALIBRATION:
        if adjusted <= max_sec:
            batch_size = max(10, total // workers)
            print(f"  Auto: {workers} workers, {stagger}s stagger, {batch_size}/batch ({rate}% success)\n")
            return workers, stagger, batch_size

    return 4, 15, max(10, total // 4)  # fallback

def main():
    parser = argparse.ArgumentParser(description="DeepSwarm 2.0 — parallel worker orchestrator")
    parser.add_argument("--task", type=str, required=True, help="Task YAML file")
    parser.add_argument("--total", type=int, required=True, help="Total tasks to process")
    parser.add_argument("--workers", type=int, default=None, help="Workers (auto if omitted)")
    parser.add_argument("--stagger", type=int, default=None, help="Stagger seconds (auto if omitted)")
    parser.add_argument("--batch-size", type=int, default=None, help="Tasks per worker")
    parser.add_argument("--start-index", type=int, default=0, help="Starting index")
    args = parser.parse_args()

    # Load task config
    with open(args.task) as f:
        task = yaml.safe_load(f)

    output_dir = task.get("output_dir", "output")
    os.makedirs(output_dir, exist_ok=True)

    # Auto-optimize if needed
    if args.workers is None or args.stagger is None:
        workers, stagger, batch_size = auto_config(task, args.total)
        if args.workers is not None:
            workers = args.workers
        if args.stagger is not None:
            stagger = args.stagger
        if args.batch_size is not None:
            batch_size = args.batch_size
    else:
        workers = args.workers
        stagger = args.stagger
        batch_size = args.batch_size or (args.total // workers)
        print(f"Manual: {workers} workers, {stagger}s stagger")

    total_actual = batch_size * workers
    print(f"DeepSwarm 2.0: {workers} workers × {batch_size} = {total_actual} tasks")
    print(f"Orchestrator: {task.get('orchestrator_model', 'deepseek-v4-pro')}")
    print(f"Workers:      {task.get('worker_model', 'deepseek-v4-flash')} × {workers}")
    print(f"Output:       {output_dir}/")
    print(f"Start:        {datetime.now().isoformat()}")
    print()

    # Write run config for workers
    worker_config = {
        **task,
        "batch_size": batch_size,
        "output_dir": output_dir,
        "total": total_actual,
    }
    config_path = f"{output_dir}/.worker_config.yaml"
    with open(config_path, "w") as f:
        yaml.dump(worker_config, f)

    # Launch workers
    worker_script = task.get("worker_script", str(Path(__file__).parent / "worker.py"))
    procs = []
    t0 = time.time()

    for i in range(workers):
        start_idx = args.start_index + i * batch_size
        progress_file = f"{output_dir}/.progress_w{i}.jsonl"

        cmd = [
            sys.executable, "-u", worker_script,
            "--config", config_path,
            "--worker-id", str(i),
            "--start-index", str(start_idx),
            "--progress-file", progress_file,
        ]

        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        procs.append({"proc": proc, "id": i, "start_idx": start_idx})
        print(f"  Worker {i} → indices {start_idx}-{start_idx+batch_size-1} (PID {proc.pid})")

        if i < workers - 1:
            time.sleep(stagger)

    print(f"\nAll {workers} workers running. Waiting...")
    print(f"(Check {output_dir}/.progress_w*.jsonl for status)\n")

    # Wait for completion
    for w in procs:
        w["proc"].wait()

    elapsed = time.time() - t0
    print(f"\nDone: {total_actual} tasks in {elapsed:.0f}s ({elapsed/3600:.1f}hr)")
    print(f"Rate: {total_actual/elapsed*3600:.0f} tasks/hr")
    print(f"Output: {output_dir}/")


if __name__ == "__main__":
    main()
