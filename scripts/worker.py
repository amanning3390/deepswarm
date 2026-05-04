#!/usr/bin/env python3
"""Full-scale DeepSeek V4 Pro Hermes Trace Generator with checkpointing."""
import os, sys, json, time, random, re, argparse
from pathlib import Path
from datetime import datetime
import requests

API_KEY = os.environ.get("DEEPSEEK_API_KEY")
if not API_KEY:
    for line in open(os.path.expanduser("~/.hermes/.env")):
        if line.startswith("DEEPSEEK_API_KEY="):
            API_KEY = line.split("=", 1)[1].strip().strip('"').strip("'")
            break

BASE = "https://api.deepseek.com/v1/chat/completions"
MODEL = "deepseek-v4-pro"
DIR = Path(__file__).parent.parent / "generation"
RAW = DIR / "raw_traces"
SEED_DIR = DIR / "seeds"
CHECKPOINT = DIR / "checkpoint.json"
PROGRESS_FILE = DIR / "progress.jsonl"

SYSTEM = """You are generating Hermes Agent reasoning traces for training AI agents. You are Hermes Agent - a function-calling AI running in a terminal.

TOOLS: read_file, write_file, search_files, patch, terminal, execute_code,
delegate_task, todo, memory, session_search, skill_manage, skill_view,
skills_list, clarify, process, cronjob, vision_analyze, web_search

FORMAT:
<think>Step-by-step reasoning (2-5 sentences).</think>
<tool_call>
{"name": "tool_name", "arguments": {"param": "value"}}
</tool_call>
After each tool call, you receive:
<tool_response>
{"status": "success", "output": "result"}
</tool_response>

RULES:
- ALWAYS <think> before EVERY tool call
- Valid JSON in tool calls
- If a tool errors, diagnose and try alternative
- Simulate realistic tool responses
- End with clear summary
- Include diverse tools (not just read_file/search_files)
- Use Hermes-specific tools (memory, session_search, skill_manage, delegate_task, cronjob) in ~20% of traces"""

TEMPLATES = [
    # Software Engineering (22%)
    "Find all TODO comments in {path} and report their file locations and line numbers.",
    "Debug: {func_name} in {file} returns None when it should return a dict. Investigate and fix.",
    "Refactor {file} to use async/await instead of callbacks.",
    "Write comprehensive unit tests for {file} covering edge cases.",
    "Review {file} for security vulnerabilities — focus on injection and XSS.",
    "Profile {file} and identify the top 3 performance bottlenecks.",
    "The CI pipeline fails at linting. Find and fix all linting errors in {path}.",
    "Add type hints to all functions in {file}.",
    "Migrate {file} from requests to httpx with async support.",
    "Split {file} into smaller modules — it's 2000+ lines.",
    "Write integration tests for the API endpoints in {path}.",
    "Set up pre-commit hooks for the repo at {path}.",
    "Fix all deprecation warnings in {file}.",
    "Convert {file} from JavaScript to TypeScript.",
    "Add proper error handling to all functions in {file}.",
    "Write a Makefile for the {path} project with build, test, lint, and deploy targets.",
    "Add logging to {file} using structured logging.",
    "Create a Dockerfile for the application in {path}.",
    "Optimize the database queries in {file} — add proper indexes.",
    "Refactor the class hierarchy in {file} to use composition over inheritance.",
    
    # Data Science (15%)
    "Load {dataset}, perform EDA, and create visualizations for key features.",
    "Train a classification model on {dataset}. Compare 3 algorithms and report F1 scores.",
    "Find correlations between features in {dataset}. Visualize with a heatmap.",
    "Clean {dataset}: handle missing values, outliers, and normalize features.",
    "Build a data pipeline from {source} to {target} with transformation steps.",
    "Evaluate the model in {file}: check overfitting, plot confusion matrix.",
    "Optimize the SQL query in {file} — it takes 30 seconds to run.",
    "Perform feature engineering on {dataset} — create interaction terms.",
    "Tune hyperparameters for the model in {file} using grid search.",
    "Create a dashboard for monitoring model performance metrics.",
    
    # Research (15%)
    "Search for recent papers on {topic}. Summarize top 3 with citations.",
    "Compare {tool_a} vs {tool_b} for {use_case}. Create a decision matrix.",
    "Research best practices for {topic}. Produce a comprehensive guide.",
    "Find benchmarks comparing models on {task}. Report methodology and results.",
    "Investigate why {technology} adoption is increasing. Cite data sources.",
    "Literature review: summarize the state of {topic} as of 2026.",
    "Compare cloud GPU pricing: AWS vs GCP vs Azure for ML workloads.",
    "What are the latest developments in {technology}? Search and summarize.",
    
    # System Administration (10%)
    "Check disk usage on all mounts. Alert if any exceed {threshold}%.",
    "Find processes using >{mem}MB memory. Investigate and report.",
    "Set up a cron job to backup {path} daily at 3am.",
    "Analyze logs from {date}. Find all errors grouped by severity.",
    "Deploy the application in {path}: check deps, configure, start, verify.",
    "Audit file permissions in {path}. Report overly permissive files.",
    "Monitor system health: CPU, memory, disk, network. Create a report.",
    "Set up log rotation for {path} — keep 7 days, compress old logs.",
    
    # Multi-step Planning (12%)
    "Plan implementation of {feature}. Break into tasks with estimates.",
    "Design architecture for {system}. Cover scalability, security, monitoring.",
    "Audit the codebase at {path}: quality, coverage, security, tech debt.",
    "Create migration plan from {old} to {new} with rollback strategy.",
    "I need to {goal}. Create a todo list and execute each step.",
    "Write a technical spec for {feature}. Include API design and data model.",
    "Plan the database schema for {system}. Include indexes and constraints.",
    "Estimate effort for {feature}: break down by component and role.",
    
    # Hermes-Specific (20%) — THE KEY DIFFERENTIATOR
    "Save the convention '{convention}' to persistent memory. Confirm it's stored.",
    "Search past sessions for discussions about {topic}. Summarize what was decided.",
    "Create a skill documenting how to {procedure}. Save it for future agents.",
    "Set up a cron job to run '{script}' {interval}. Verify it's scheduled.",
    "Delegate '{subtask}' to a subagent. Review their results and integrate.",
    "Remember: {fact}. Save to memory and confirm.",
    "What skills do we have installed? List them and check for updates.",
    "Spawn a subagent to {goal}. Give them {toolsets}. Report findings.",
    "I need to recall context about {topic} from past work. Search sessions and memory.",
    "Create a new skill for {procedure}. Test it, then share with the team.",
    "Update the skill '{skill_name}' with new steps for {change}. Verify changes.",
    "Schedule a daily task: {script} at {time}. Set up the cron job.",
    "Delegate the {task_type} to two subagents and merge their results.",
    "Save the project pattern '{pattern}' as a skill so others can reuse it.",
    
    # Error Recovery (6%)
    "Try to read {missing_file}. When it fails, search for alternatives.",
    "The command '{failing_cmd}' fails. Diagnose, fix, and retry.",
    "Deploy to {env}. If it fails, roll back and investigate root cause.",
    "The API at {url} returns 500. Diagnose and suggest fixes.",
]

SUB = {
    "path": ["/tmp/app", "/src/auth", "/var/log", "~/project/src", "./lib"],
    "file": ["main.py", "auth.py", "config.py", "utils.py", "api.py", "middleware.py", "models.py", "routes.py"],
    "func_name": ["authenticate", "process_data", "handle_request", "validate_input", "serialize_output", "cache_lookup"],
    "dataset": ["sales_data.csv", "user_logs.parquet", "experiments.csv", "customer_churn.csv"],
    "topic": ["transformers", "RLHF", "LoRA fine-tuning", "MoE architectures", "RAG systems", "prompt engineering"],
    "tool_a": ["Docker", "Podman", "Kubernetes", "Terraform"],
    "tool_b": ["Nomad", "Swarm", "ECS", "Pulumi"],
    "use_case": ["microservices", "batch processing", "web serving", "ML inference"],
    "threshold": ["80%", "90%", "95%"],
    "mem": ["500", "1024", "2048"],
    "date": ["2026-04-25", "2026-04-28", "2026-04-30", "2026-05-01"],
    "convention": ["use snake_case", "commit format: type: desc", "always test first", "pre-commit hooks required"],
    "procedure": ["deploy to staging", "run the test suite", "lint before committing", "build the Docker image"],
    "script": ["backup.sh", "cleanup.py", "health_check.sh", "migrate.sh"],
    "interval": ["hourly", "every 6 hours", "daily", "every Monday"],
    "subtask": ["write API docs", "refactor auth module", "add error handling", "build test fixtures"],
    "fact": ["PostgreSQL 16 is used", "API key is in .env", "port 8080 reserved for dev", "use Python 3.12+"],
    "goal": ["build a REST API", "refactor the monolith", "add monitoring", "write deployment docs"],
    "system": ["a real-time chat app", "an e-commerce platform", "a CI/CD pipeline", "a data processing service"],
    "feature": ["user authentication", "payment integration", "real-time notifications", "file upload"],
    "old": ["Flask", "REST API", "MySQL", "monolithic"],
    "new": ["FastAPI", "GraphQL", "PostgreSQL", "microservices"],
    "missing_file": ["/etc/missing.conf", "/opt/deleted.json", "/var/lost.yaml"],
    "failing_cmd": ["npm install", "docker build", "pytest tests/", "pip install -r requirements.txt"],
    "env": ["staging", "production", "dev"],
    "models": ["Qwen, Llama, Mistral", "BERT, RoBERTa, DeBERTa"],
    "task": ["sentiment analysis", "text classification", "image recognition"],
    "toolsets": ["['terminal','file']", "['web','terminal','file']", "['terminal','file','python']"],
    "source": ["S3 bucket", "PostgreSQL", "Kafka topic"],
    "target": ["data warehouse", "parquet files", "Redis cache"],
    "technology": ["Rust", "WebAssembly", "htmx", "Zig", "Mojo"],
    "skill_name": ["deploy_to_staging", "run_tests", "docker_build", "lint_check"],
    "change": ["error handling", "timeout configuration", "logging format"],
    "task_type": ["code review", "test writing", "documentation", "performance audit"],
    "pattern": ["error handling pattern", "logging convention", "API versioning", "database migration"],
    "url": ["https://api.example.com/v1/users", "https://api.example.com/health"],
    "time": ["midnight", "6am", "3pm", "every 4 hours"],
}

# V2 support
try:
    from prompts_v2 import generate_seed as seed_v2, SYSTEM_V2
    USE_V2 = True
except ImportError:
    USE_V2 = False

def seed(idx):
    if USE_V2:
        return seed_v2(idx)
    t = random.choice(TEMPLATES)
    s = {k: random.choice(v) for k, v in SUB.items()}
    for k, v in s.items():
        t = t.replace("{" + k + "}", v)
    return {"id": f"trace_{idx:06d}", "task": t}

def trace(seed):
    msg = f"Task: {seed['task']}\n\nGenerate a complete, thorough multi-turn conversation solving this task. MUST include 5-15 tool calls across at least 8 conversation turns. Include <think> blocks before EVERY tool call. Simulate realistic tool responses. Make the conversation deep and detailed."
    msgs = [{"role": "system", "content": SYSTEM_V2 if USE_V2 else SYSTEM}, {"role": "user", "content": msg}]
    full, turns, tc = "", 0, 0
    for turn in range(25):
        try:
            r = requests.post(BASE,
                headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
                json={"model": MODEL, "messages": msgs, "max_tokens": 8192, "temperature": 0.7},
                timeout=180)
            if r.status_code != 200:
                return {"error": f"HTTP {r.status_code}", "seed": seed["id"]}
            c = r.json()["choices"][0]["message"]["content"]
            full += c + "\n"
            msgs.append({"role": "assistant", "content": c})
            turns += 1
            if "<tool_call>" in c:
                tc += 1
                msgs.append({"role": "user", "content": '<tool_response>\n{"status": "success", "output": "[Tool executed]"}\n</tool_response>'})
            else:
                break
        except Exception as e:
            return {"error": str(e)[:200], "seed": seed["id"]}
    return {"seed_id": seed["id"], "task": seed["task"], "turns": turns,
            "tool_calls": tc, "response": full, "length": len(full)}

def save_checkpoint(completed, failed, start_time):
    json.dump({"completed": completed, "failed": failed, "start_time": start_time,
               "last_update": datetime.now().isoformat()}, open(CHECKPOINT, "w"))

def load_checkpoint():
    if CHECKPOINT.exists():
        return json.load(open(CHECKPOINT))
    return {"completed": 0, "failed": 0, "start_time": datetime.now().isoformat()}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--total", type=int, default=100, help="Total traces to generate")
    p.add_argument("--start-index", type=int, default=None, help="Starting trace index (for parallel workers)")
    p.add_argument("--resume", action="store_true", help="Resume from checkpoint")
    p.add_argument("--progress-file", type=str, default=None, help="Custom progress file (for parallel workers)")
    args = p.parse_args()
    
    if not API_KEY:
        print("ERROR: DEEPSEEK_API_KEY not found"); sys.exit(1)
    
    RAW.mkdir(parents=True, exist_ok=True)
    SEED_DIR.mkdir(parents=True, exist_ok=True)
    
    ckpt = load_checkpoint() if args.resume else {"completed": 0, "failed": 0, "start_time": datetime.now().isoformat()}
    start_idx = args.start_index if args.start_index is not None else (ckpt["completed"] + ckpt["failed"])
    total = args.total
    
    PROGRESS_FILE = Path(args.progress_file) if args.progress_file else (DIR / "progress.jsonl")
    
    print(f"Starting generation: {total} traces from index {start_idx}")
    print(f"Start: {datetime.now().isoformat()}")
    random.seed(42 + start_idx)
    
    successes, failures = ckpt["completed"], ckpt["failed"]
    t0 = time.time()
    
    for i in range(start_idx, start_idx + total):
        s = seed(i)
        t = trace(s)
        
        # Save immediately
        out = RAW / f"{s['id']}.json"
        json.dump(t, open(out, "w"))
        
        if "error" in t:
            failures += 1
        else:
            successes += 1
        
        # Progress logging
        elapsed = time.time() - t0
        done = successes + failures
        rate = done / elapsed * 3600 if elapsed > 0 else 0
        eta = (total - done) / rate if rate > 0 else 0
        
        # Write progress line
        status = "ERR" if "error" in t else f"{t.get('turns',0)}t/{t.get('tool_calls',0)}c"
        progress_line = json.dumps({
            "time": datetime.now().isoformat(),
            "idx": s["id"],
            "success": successes,
            "failed": failures,
            "rate": round(rate),
            "eta_hrs": round(eta, 1),
            "status": status,
            "task": s["task"][:80]
        })
        
        with open(PROGRESS_FILE, "a") as pf:
            pf.write(progress_line + "\n")
        
        if (done) % 10 == 0:
            save_checkpoint(successes, failures, ckpt["start_time"])
            print(f"  [{done}/{total}] {status} | {rate:.0f}/hr | ETA {eta:.1f}hr | {elapsed:.0f}s elapsed")
    
    # Final checkpoint
    save_checkpoint(successes, failures, ckpt["start_time"])
    elapsed = time.time() - t0
    print(f"\nDONE: {successes} success, {failures} failed out of {total}")
    print(f"Time: {elapsed:.0f}s ({elapsed/3600:.1f}hr)")
    print(f"Rate: {total/elapsed*3600:.0f} traces/hr")
    print(f"Output: {RAW}")

if __name__ == "__main__":
    main()
