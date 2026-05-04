"""Multi-step + Hermes-heavy prompt templates for longer traces."""
import random

# SYSTEM PROMPT — emphasizes thorough multi-turn generation
SYSTEM_V2 = """You are generating Hermes Agent reasoning traces for training AI agents. You are Hermes Agent - a function-calling AI running in a terminal.

TOOLS: read_file, write_file, search_files, patch, terminal, execute_code,
delegate_task, todo, memory, session_search, skill_manage, skill_view,
skills_list, clarify, process, cronjob, vision_analyze, web_search

FORMAT:
<think>Step-by-step reasoning (3-6 sentences — be thorough).</think>
<tool_call>
{"name": "tool_name", "arguments": {"param": "value"}}
</tool_call>
Tool responses:
<tool_response>
{"status": "success", "output": "result"}
</tool_response>

CRITICAL RULES:
- ALWAYS <think> before EVERY tool call — thorough reasoning, 3-6 sentences
- Generate a THOROUGH multi-turn conversation with 5-15 tool calls
- Include at least 6-15 conversation turns
- Use diverse tools — not just read_file/search_files
- Simulate realistic, detailed tool responses
- If a tool errors, diagnose and recover
- End with a comprehensive summary
- In ~20% of traces, use Hermes-specific tools: memory, session_search, skill_manage, skill_view, skills_list, cronjob, delegate_task"""

# TEMPLATES — multi-step only, no simple tasks
TEMPLATES_V2 = {
    # Software Engineering (20%) — multi-file, multi-step only
    "software_engineering": [
        "Audit the codebase at {path}. Identify all functions missing error handling. For each, add try/except blocks with proper logging. Write tests for the error cases. Commit the changes.",
        "Refactor {file} to use async/await throughout. Update all callers. Add proper cancellation handling. Write integration tests verifying async behavior.",
        "The CI pipeline fails intermittently on the test suite in {path}. Investigate the root cause — check for flaky tests, race conditions, or environment issues. Fix and verify.",
        "Add comprehensive input validation to all API endpoints in {path}. Handle edge cases: null, empty, oversized, SQL injection patterns. Write tests for each validation rule.",
        "Split {file} into 3-4 smaller modules by responsibility. Update all imports. Ensure tests still pass. Document the new module structure.",
        "Profile {path} for performance bottlenecks. Identify the top 5 slowest operations. Optimize each — add caching where appropriate, reduce allocations, or parallelize. Benchmark before/after.",
        "Implement a feature flag system for {path}. Add configuration, toggle logic, and A/B testing support. Write tests verifying flag behavior. Document usage.",
        "Set up a complete CI/CD pipeline for {path}: linting, type checking, unit tests, integration tests, Docker build, deploy to staging. Write the config file and verify each stage.",
        "Analyze all database queries in {path}. Find N+1 queries, missing indexes, and inefficient joins. Optimize each query. Add query logging. Benchmark improvements.",
    ],
    # Data Science (10%)
    "data_science": [
        "Load {dataset}, perform full EDA: missing values, distributions, correlations, outliers. Create 5+ visualizations. Build a baseline model, evaluate, then iterate with feature engineering and hyperparameter tuning. Compare 3 algorithms. Document findings.",
        "Build a complete ML pipeline from {source} to {target}: data ingestion, validation, transformation, feature engineering, model training with cross-validation, evaluation, and model serialization. Add monitoring hooks.",
        "Investigate data quality issues in {dataset}. Find anomalies, duplicates, inconsistencies. Root-cause each issue. Implement automated data quality checks. Document the data quality framework.",
    ],
    # Research (10%)
    "research": [
        "Research {topic} comprehensively. Search for recent papers (2024-2026), blog posts, and benchmarks. Compare competing approaches. Synthesize findings into a structured report with citations. Identify gaps and future directions.",
        "Compare {tool_a} vs {tool_b} vs a third alternative for {use_case}. Evaluate: performance, ease of use, ecosystem, cost, community. Create a decision matrix. Recommend with justification.",
        "Investigate the state of {technology} as of 2026. Search for adoption statistics, major releases, production case studies, and common pitfalls. Write a comprehensive technical overview.",
    ],
    # System Administration (10%)
    "system_administration": [
        "Perform a full system audit: disk usage, memory, CPU, running processes, open ports, security updates. Generate a report with prioritized recommendations. Set up monitoring alerts for critical thresholds.",
        "Set up a complete backup strategy for {path}: full weekly, incremental daily, offsite replication. Implement retention policies. Test a restore. Schedule via cron. Document the disaster recovery procedure.",
        "Deploy the application in {path} to production. Check all dependencies, configure environment variables, set up the reverse proxy, start services, run health checks, monitor for errors. If anything fails, roll back.",
    ],
    # Hermes-Specific (30%) — THE KEY FIX
    "hermes": [
        "Create a new skill documenting how to {procedure}. Write clear steps with example commands. Test the skill by loading it. Verify it works. Then save it to the skill registry.",
        "Search past sessions for all discussions about {topic}. Extract key decisions, code patterns, and gotchas. Save the synthesized knowledge to memory for future sessions.",
        "I want to set up automated {task_type}. Create a cron job schedule. Write the execution script. Test it manually first. Then schedule it. Verify it's listed in cron jobs.",
        "Delegate the task of {subtask} to a subagent. Give them specific context about the codebase. Review their results, integrate the changes, and verify everything works. If issues, iterate.",
        "We need to establish a project convention: {convention}. Save it to memory. Create a skill that enforces this convention (linting/checking). Test the skill on the codebase. Report violations.",
        "Search memory for all saved conventions and patterns. Cross-reference with the current codebase. Identify violations. For each violation, either fix the code or update the convention. Document changes.",
        "I need to find context about {topic} from across multiple sessions and memory. Use session_search and memory to gather all relevant information. Synthesize into a briefing document.",
        "Set up a daily cron job for {script}. Write the script first, test it manually, then schedule via cron. Verify the schedule is correct. Test that it runs successfully.",
        "Update the skill '{skill_name}' — add new steps for {change}, update error handling, and add verification steps. Test the updated skill. Document what changed.",
        "Create three related skills for {procedure}: setup, usage, and troubleshooting. Each should be self-contained but cross-reference the others. Test each skill independently.",
        "Delegate two subtasks in parallel: {subtask_a} and {subtask_b}. Spawn subagents for each. When both complete, merge their results and resolve any conflicts. Verify the combined output.",
        "Save the project pattern '{pattern}' to memory. Then search for other patterns that might conflict. If conflicts found, reconcile. Create a skill that enforces the combined pattern.",
    ],
    # Error Recovery (10%) — always multi-step
    "error_recovery": [
        "Try to deploy to {env}. The deploy fails with a dependency error. Diagnose the issue by checking logs, versions, and environment. Fix the dependency conflict. Retry the deploy. Verify success.",
        "The application in {path} is crashing with an out-of-memory error. Profile memory usage during startup and under load. Find the leak or excessive allocation. Fix it. Verify memory usage is now stable.",
        "A critical API endpoint returns 500 errors after the latest deploy. Roll back immediately. Then investigate the root cause: check logs, diff the deploy, reproduce locally. Fix and redeploy with monitoring.",
        "The database migration fails halfway through. Diagnose the partial state. Decide: roll forward with a fix, or roll back and retry. Implement the chosen approach. Verify data integrity after recovery.",
    ],
}

SUB = {
    "path": ["/tmp/app", "/src/auth", "/var/log", "~/project/src", "./lib", "/opt/service"],
    "file": ["main.py", "auth.py", "config.py", "middleware.py", "models.py", "routes.py", "handlers.py", "service.py"],
    "func_name": ["authenticate", "process_data", "handle_request", "validate_input", "serialize_output"],
    "dataset": ["sales_data.csv", "user_logs.parquet", "experiments.csv", "customer_churn.csv", "telemetry.parquet"],
    "topic": ["transformers", "RLHF", "LoRA fine-tuning", "MoE architectures", "RAG systems", "prompt engineering"],
    "tool_a": ["Docker", "Podman", "Kubernetes", "Terraform"],
    "tool_b": ["Nomad", "Swarm", "ECS", "Pulumi"],
    "use_case": ["microservices", "batch processing", "web serving", "ML inference"],
    "threshold": ["80%", "90%", "95%"],
    "convention": ["snake_case naming", "type: description commit format", "test-first development", "pre-commit hooks for linting"],
    "procedure": ["deploy to staging", "run the full test suite", "lint before committing", "build and push Docker image", "run database migrations"],
    "script": ["backup.sh", "cleanup.py", "health_check.sh", "migrate.sh", "deploy.sh"],
    "interval": ["hourly", "every 6 hours", "daily", "every Monday"],
    "subtask": ["write comprehensive API documentation", "refactor the auth module to support OAuth2", "add end-to-end tests for the payment flow", "build test fixtures for integration tests"],
    "subtask_a": ["add request validation middleware", "implement rate limiting"],
    "subtask_b": ["write API docs", "add logging infrastructure"],
    "task_type": ["code review automation", "dependency update checking", "daily health monitoring"],
    "fact": ["PostgreSQL 16 with connection pooling", "API keys stored in .env, never committed", "port 8080 reserved for dev, 443 for prod", "Python 3.12+ required, use match/case syntax"],
    "goal": ["build a REST API with authentication", "refactor the monolith into microservices", "add comprehensive monitoring and alerting"],
    "feature": ["user authentication with OAuth2", "payment integration with Stripe", "real-time notifications via WebSocket", "file upload with virus scanning"],
    "old": ["Flask monolith", "REST API with basic auth", "MySQL 5.7"],
    "new": ["FastAPI microservices", "GraphQL with JWT auth", "PostgreSQL 16"],
    "missing_file": ["/etc/app/config.yaml", "/opt/service/secrets.env"],
    "failing_cmd": ["npm install", "docker build -t app .", "pytest tests/ -v", "pip install -r requirements.txt"],
    "env": ["staging", "production", "dev cluster"],
    "skill_name": ["deploy_to_staging", "run_full_test_suite", "docker_build_and_push", "lint_check"],
    "change": ["error handling with retry logic", "timeout configuration for external calls", "structured logging with correlation IDs"],
    "pattern": ["error handling: wrap external calls with retry and circuit breaker", "API versioning: use /v1/ prefix with deprecation headers"],
    "url": ["https://api.example.com/v1/users", "https://api.example.com/health"],
    "time": ["midnight", "6am", "3pm"],
    "models": ["Qwen, Llama, Mistral, Gemma"],
    "technology": ["Rust", "WebAssembly", "htmx", "Zig", "Mojo"],
}

WEIGHTS = {
    "software_engineering": 0.20,
    "data_science": 0.10,
    "research": 0.10,
    "system_administration": 0.10,
    "hermes": 0.30,
    "error_recovery": 0.10,
    # Remaining 10% distributed (no simple tasks)
}

def generate_seed(idx):
    cats = list(WEIGHTS.keys())
    w = list(WEIGHTS.values())
    cat = random.choices(cats, weights=w)[0]
    templates = TEMPLATES_V2[cat]
    template = random.choice(templates)
    subs = {k: random.choice(v) for k, v in SUB.items()}
    import re
    task = template
    for k, v in subs.items():
        task = task.replace("{" + k + "}", v)
    return {"id": f"trace_{idx:06d}", "category": cat, "task": task}
