#!/usr/bin/env python3
"""
Repository Inspector for AGENTS.md Generator.
Scans the current repository to identify project type, package managers,
test suites, linters, directory structures, and documentation locations.
"""

import json
import os
import sys
from pathlib import Path

def inspect_repository(root_dir: str = ".") -> dict:
    root = Path(root_dir).resolve()
    report = {
        "root": str(root),
        "package_managers": [],
        "languages": set(),
        "frameworks": [],
        "linters_formatters": [],
        "test_runners": [],
        "scripts": {},
        "documentation_dirs": [],
        "structure": [],
        "config_files": []
    }

    # Check common config files and markers
    markers = {
        "pyproject.toml": ("Python", "pyproject"),
        "uv.lock": ("Python", "uv"),
        "poetry.lock": ("Python", "poetry"),
        "Pipfile": ("Python", "pipenv"),
        "requirements.txt": ("Python", "pip"),
        "package.json": ("JavaScript/TypeScript", "npm/yarn/pnpm/bun"),
        "pnpm-lock.yaml": ("JavaScript/TypeScript", "pnpm"),
        "yarn.lock": ("JavaScript/TypeScript", "yarn"),
        "bun.lockb": ("JavaScript/TypeScript", "bun"),
        "Cargo.toml": ("Rust", "cargo"),
        "go.mod": ("Go", "go modules"),
        "pom.xml": ("Java", "maven"),
        "build.gradle": ("Java/Kotlin", "gradle"),
        "Makefile": ("Build", "make"),
        "Dockerfile": ("DevOps", "docker"),
        "docker-compose.yml": ("DevOps", "docker-compose"),
        "compose.yaml": ("DevOps", "docker-compose"),
    }

    # Walk top-level and first-level subdirectories (excluding hidden/.git/node_modules/.venv)
    ignore_dirs = {".git", "node_modules", ".venv", "venv", "__pycache__", ".pytest_cache", "dist", "build", ".next", ".nuxt"}

    for dirpath, dirnames, filenames in os.walk(root):
        # Filter dirnames in-place
        dirnames[:] = [d for d in dirnames if d not in ignore_dirs and not d.startswith(".")]
        rel_dir = Path(dirpath).relative_to(root)
        
        # Limit depth to 2
        if len(rel_dir.parts) > 2:
            continue

        if rel_dir.parts and rel_dir.parts[-1] in ("docs", "doc", "documentation"):
            report["documentation_dirs"].append(str(rel_dir))

        for fname in filenames:
            rel_file = rel_dir / fname if str(rel_dir) != "." else Path(fname)
            
            if fname in markers:
                lang, mgr = markers[fname]
                report["languages"].add(lang)
                report["config_files"].append(str(rel_file))
                if mgr not in report["package_managers"]:
                    report["package_managers"].append(mgr)

            # Inspect package.json
            if fname == "package.json":
                try:
                    with open(Path(dirpath) / fname, "r", encoding="utf-8") as f:
                        pkg = json.load(f)
                        scripts = pkg.get("scripts", {})
                        if scripts:
                            report["scripts"][str(rel_file)] = scripts
                        deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
                        if "react" in deps:
                            report["frameworks"].append("React")
                        if "vue" in deps:
                            report["frameworks"].append("Vue")
                        if "next" in deps:
                            report["frameworks"].append("Next.js")
                        if "tailwindcss" in deps:
                            report["frameworks"].append("Tailwind CSS")
                        if "vite" in deps:
                            report["frameworks"].append("Vite")
                        if "oxlint" in deps:
                            report["linters_formatters"].append("oxlint")
                        if "eslint" in deps:
                            report["linters_formatters"].append("eslint")
                        if "prettier" in deps:
                            report["linters_formatters"].append("prettier")
                        if "vitest" in deps:
                            report["test_runners"].append("vitest")
                        if "jest" in deps:
                            report["test_runners"].append("jest")
                except Exception:
                    pass

            # Inspect pyproject.toml
            if fname == "pyproject.toml":
                try:
                    with open(Path(dirpath) / fname, "r", encoding="utf-8") as f:
                        content = f.read()
                        if "fastapi" in content.lower():
                            report["frameworks"].append("FastAPI")
                        if "django" in content.lower():
                            report["frameworks"].append("Django")
                        if "flask" in content.lower():
                            report["frameworks"].append("Flask")
                        if "ruff" in content.lower():
                            report["linters_formatters"].append("ruff")
                        if "pytest" in content.lower():
                            report["test_runners"].append("pytest")
                        if "black" in content.lower():
                            report["linters_formatters"].append("black")
                        if "mypy" in content.lower():
                            report["linters_formatters"].append("mypy")
                except Exception:
                    pass

            # Inspect linter configs
            if fname in (".oxlintrc.json", ".eslintrc", ".eslintrc.json", ".eslintrc.js", "biome.json"):
                report["linters_formatters"].append(fname)
            if fname in ("ruff.toml", ".ruff.toml"):
                report["linters_formatters"].append("ruff")

    # Deduplicate lists
    report["languages"] = sorted(list(report["languages"]))
    report["frameworks"] = sorted(list(set(report["frameworks"])))
    report["linters_formatters"] = sorted(list(set(report["linters_formatters"])))
    report["test_runners"] = sorted(list(set(report["test_runners"])))
    report["documentation_dirs"] = sorted(list(set(report["documentation_dirs"])))

    return report

if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "."
    result = inspect_repository(target)
    print(json.dumps(result, indent=2))
