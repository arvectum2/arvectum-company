"""Compare declared stack records only; no scanning, persistence or live claims.

Source: AEC-001-033, pure aggregation extracted from draft PR #47.
Input is caller-supplied declaration evidence, not runtime inventory.
"""
from collections import defaultdict
import re

TECH = {
 "fastapi":"FastAPI", "flask":"Flask", "django":"Django",
 "uvicorn":"Uvicorn", "sqlalchemy":"SQLAlchemy", "alembic":"Alembic",
 "psycopg":"Psycopg", "asyncpg":"Asyncpg", "redis":"Redis client",
 "celery":"Celery", "httpx":"HTTPX", "pydantic-settings":"Pydantic Settings",
 "openai":"OpenAI SDK", "langchain":"LangChain",
 "sentence-transformers":"Sentence Transformers", "llama-cpp-python":"llama.cpp",
 "arvectum-data-client":"Data Platform HTTP SDK",
 "arvectum-data":"Data Platform in-process library",
 "@arvectum/data-platform-client":"Data Platform JS HTTP SDK",
 "pytest":"pytest", "ruff":"Ruff", "playwright":"Playwright",
 "next":"Next.js", "react":"React", "vite":"Vite",
 "typescript":"TypeScript", "tailwindcss":"Tailwind CSS",
 "laravel/framework":"Laravel", "moonshine/moonshine":"MoonShine CMS",
 "phpunit/phpunit":"PHPUnit", "prisma":"Prisma", "express":"Express",
}

_REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*")
_ACTION = re.compile(r"actions/[A-Za-z0-9][A-Za-z0-9_.-]*")
_VERSION = re.compile(r"(?:v[0-9]+(?:\.[0-9]+){0,2}|[0-9a-f]{40})")


def compare_declared_stacks(records):
    """Return deterministic overlap; reject malformed or ambiguous inputs."""
    if not isinstance(records, (list, tuple)):
        raise ValueError("records must be a list or tuple")
    shared = defaultdict(set)
    action_refs = defaultdict(lambda: defaultdict(set))
    seen = set()
    unclassified = 0
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("invalid declaration record")
        repo = record.get("repository")
        dependencies = record.get("dependency_names")
        actions = record.get("common_github_action_refs")
        if (not isinstance(repo, str) or not _REPOSITORY.fullmatch(repo)
                or not isinstance(dependencies, (list, tuple))
                or not isinstance(actions, dict)):
            raise ValueError("incomplete declaration record")
        key = repo.casefold()
        if key in seen:
            raise ValueError("duplicate repository declaration")
        seen.add(key)
        if any(not isinstance(dep, str) for dep in dependencies):
            raise ValueError("invalid dependency declaration")
        for dep in set(dependencies) & TECH.keys():
            shared[dep].add(key)
        for action, versions in actions.items():
            if not isinstance(action, str) or not isinstance(versions, (list, tuple)):
                raise ValueError("invalid action declaration")
            if any(not isinstance(ref, str) for ref in versions):
                raise ValueError("invalid action reference")
            for ref in set(versions):
                if not _ACTION.fullmatch(action) or not _VERSION.fullmatch(ref):
                    unclassified += 1
                    continue
                action_refs[action][ref].add(key)
    drift = []
    for action, refs in sorted(action_refs.items()):
        consumers = {repo for repos in refs.values() for repo in repos}
        if len(refs) > 1 and len(consumers) > 1:
            drift.append({
                "action": action,
                "reference_versions": sorted(refs),
                "consumer_repo_count": len(consumers),
            })
    return {
        "schema": "aec001-declared-stack-overlap-v1",
        "scope": "declared_input_only",
        "repo_count": len(seen),
        "shared_dependency_names": [
            {"package": dep, "display": TECH[dep], "consumers": sorted(repos)}
            for dep, repos in sorted(shared.items()) if len(repos) >= 2
        ],
        "ci_action_version_drift": drift,
        "unclassified_action_references": unclassified,
        "no_runtime_claim": True,
        "no_semantic_duplication_claim": True,
    }
