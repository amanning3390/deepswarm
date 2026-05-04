#!/usr/bin/env python3
"""
DeepSwarm Orchestrator — launch N parallel workers with configurable stagger.

Usage:
  python3 swarm.py --total 1000 --workers 8 --stagger 5
  python3 swarm.py --total 1000 --workers 8 --stagger 5 --start-index 0

Environment:
  DEEPSEEK_API_KEY (or set in ~/.hermes/.env)
"""
import os, sys, time, subprocess, argparse
from pathlib import Path
from datetime import datetime

def main():
    parser = argparse.ArgumentParser(description="DeepSwarm parallel worker orchestrator")
    parser.add_argument("--total", type=int, default=1000, help="Total traces/tasks to generate")
    parser.add_argument("--workers", type=int, default=8, help="Number of parallel workers")
    parser.add_argument("--stagger", type=int, default=5, help="Seconds between worker launches")
    parser.add_argument("--start-index", type=int, default=0, help="Starting index")
    parser.add_argument("--per-worker", type=int, default=None, help="Tasks per worker (auto-calculated)")
    parser.add_argument("--output-dir", type=str, default="output", help="Output directory")
    args = parser.parse_args()

    per_worker = args.per_worker or (args.total // args.workers)
    total = per_worker * args.workers

    print(f"DeepSwarm: {args.workers} workers × {per_worker} = {total} total")
    print(f"Stagger: {args.stagger}s between launches")
    print(f"Output: {args.output_dir}/")
    print(f"Start: {datetime.now().isoformat()}")
    print()

    os.makedirs(args.output_dir, exist_ok=True)

    workers = []
    t0 = time.time()

    for i in range(args.workers):
        start_idx = args.start_index + i * per_worker
        progress_file = f"{args.output_dir}/.progress_w{i}.jsonl"

        cmd = [
            sys.executable, "-u",
            str(Path(__file__).parent / "worker.py"),
            "--total", str(per_worker),
            "--start-index", str(start_idx),
            "--progress-file", progress_file,
        ]

        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        workers.append({"proc": proc, "id": i, "start_idx": start_idx, "progress": progress_file})
        print(f"  Worker {i} launched (indices {start_idx}-{start_idx+per_worker-1}, PID {proc.pid})")

        if i < args.workers - 1:
            time.sleep(args.stagger)

    print(f"
All {args.workers} workers launched. Waiting for completion...")
    print(f"(Check {args.output_dir}/.progress_w*.jsonl for per-worker status)")
    print()

    # Wait for all workers
    for w in workers:
        w["proc"].wait()

    elapsed = time.time() - t0
    print(f"
Done: {total} tasks in {elapsed:.0f}s ({elapsed/3600:.1f}hr)")
    print(f"Rate: {total/elapsed*3600:.0f} tasks/hr")
    print(f"Output: {args.output_dir}/")

if __name__ == "__main__":
    main()
