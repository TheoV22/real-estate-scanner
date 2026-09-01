import ast
from pathlib import Path

FORBIDDEN_PACKAGES = {
    "fastapi",
    "starlette",
    "httpx",
    "requests",
    "openpyxl",
    "pandas",
    "sqlalchemy",
    "bs4",
    "playwright",
    "pydantic",
}


def test_core_has_zero_infrastructure_imports():
    core_path = Path("backend/src/core")
    python_files = list(core_path.rglob("*.py"))
    assert len(python_files) > 0, "No python files found in core"

    violations = []
    for file_path in python_files:
        tree = ast.parse(file_path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    pkg = alias.name.split(".")[0]
                    if pkg in FORBIDDEN_PACKAGES or "adapters" in alias.name:
                        violations.append(f"{file_path}: imports {alias.name}")
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    pkg = node.module.split(".")[0]
                    if pkg in FORBIDDEN_PACKAGES or "adapters" in node.module:
                        violations.append(f"{file_path}: imports from {node.module}")

    assert not violations, f"Architecture violations detected: {violations}"
