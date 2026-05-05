#!/usr/bin/env python3
"""
DeepSwarm 2.0 — Seed generator for batch task pipelines.

Two modes:
  1. Simple: python3 seed.py --count 50 --template "Write about {{seed}}" > seeds.jsonl
  2. Task-aware: python3 seed.py --task task.yaml --count 50 > seeds.jsonl
     (uses the rich multi-step templates from templates/prompts.py)
"""
import os, sys, json, argparse, random, yaml
from pathlib import Path

# Lightweight inline substitutions for simple mode
SIMPLE_TOPICS = [
    "async/await patterns in Python",
    "Docker multi-stage builds",
    "Rust vs Go for web services",
    "LoRA fine-tuning best practices",
    "Mixture of Experts architectures",
    "RAG system design patterns",
    "prompt engineering for code generation",
    "WebAssembly in production",
    "htmx and hypermedia patterns",
    "SQL query optimization techniques",
    "Redis caching strategies",
    "Kubernetes networking deep dive",
    "gRPC vs REST tradeoffs",
    "JWT authentication flows",
    "React Server Components",
    "vector database indexing",
    "Git rebase workflows",
    "CI/CD pipeline design",
    "Terraform module patterns",
    "PostgreSQL index types",
    "GraphQL schema design",
    "microservices observability",
    "TypeScript type system tricks",
    "load testing strategies",
    "API rate limiting patterns",
    "event sourcing vs CQRS",
    "WebSocket real-time patterns",
    "SSR vs SSG tradeoffs",
    "OAuth2 PKCE flow",
    "edge computing architectures",
    "WebRTC signaling",
    "distributed tracing with OpenTelemetry",
    "feature flag systems",
    "database migration strategies",
    "circuit breaker patterns",
    "idempotency keys in APIs",
    "message queue design patterns",
    "serverless cold start optimization",
    "container security best practices",
    "state machine implementations",
    "data pipeline orchestration",
    "API versioning strategies",
    "error handling in distributed systems",
    "service mesh architectures",
    "multi-tenant database design",
    "caching invalidation strategies",
    "zero-downtime deployments",
    "chaos engineering practices",
    "monorepo tooling and strategies",
    "webhook delivery reliability",
]


def simple_seed(idx, template):
    """Generate a seed by substituting {{seed}} in the template."""
    topic = random.choice(SIMPLE_TOPICS)
    task = template.replace("{{seed}}", topic).replace("{{id}}", f"task_{idx:06d}")
    return {"id": f"task_{idx:06d}", "text": task, "topic": topic}


def rich_seed(idx):
    """Generate a seed using templates/prompts.py (multi-step, weighted categories)."""
    # Add scripts dir to path
    scripts_dir = Path(__file__).parent
    sys.path.insert(0, str(scripts_dir.parent / "templates"))
    from prompts import generate_seed
    return generate_seed(idx)


def seed_from_task(idx, task_config):
    """Generate a seed from task.yaml's prompt_template with simple substitution."""
    template = task_config.get("prompt_template", "{{seed}}")
    text = template.replace("{{seed}}", random.choice(SIMPLE_TOPICS))
    return {"id": f"task_{idx:06d}", "text": text}


def main():
    parser = argparse.ArgumentParser(description="DeepSwarm 2.0 — Seed Generator")
    parser.add_argument("--count", type=int, default=50, help="Number of seeds to generate")
    parser.add_argument("--template", type=str, help="Simple template with {{seed}} substitution")
    parser.add_argument("--task", type=str, help="Task YAML file (reads prompt_template)")
    parser.add_argument("--rich", action="store_true",
                        help="Use rich multi-step templates from templates/prompts.py")
    parser.add_argument("--output", type=str, help="Output file (default: stdout)")
    parser.add_argument("--seed", type=int, default=None, help="Random seed for reproducibility")
    args = parser.parse_args()

    if args.seed is not None:
        random.seed(args.seed)

    # Determine mode
    if args.rich:
        # Rich multi-step seeds from prompts.py
        seeds = [rich_seed(i) for i in range(args.count)]
    elif args.task:
        # Task-aware: read template from task.yaml
        with open(args.task) as f:
            task_config = yaml.safe_load(f)
        seeds = [seed_from_task(i, task_config) for i in range(args.count)]
    else:
        template = args.template or "Write a comprehensive guide about {{seed}}. Include code examples and best practices."
        seeds = [simple_seed(i, template) for i in range(args.count)]

    # Output
    if args.output:
        with open(args.output, "w") as f:
            for seed in seeds:
                f.write(json.dumps(seed) + "\n")
        print(f"Generated {len(seeds)} seeds → {args.output}", file=sys.stderr)
    else:
        for seed in seeds:
            print(json.dumps(seed))


if __name__ == "__main__":
    main()
