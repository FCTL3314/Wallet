import ast
from pathlib import Path

import pytest

APP_ROOT = Path(__file__).resolve().parent.parent / "app"

FRAMEWORKS = (
    "fastapi",
    "sqlalchemy",
    "starlette",
    "celery",
    "redis",
    "httpx",
    "faststream",
    "sqladmin",
    "pydantic_settings",
)

FORBIDDEN: dict[str, tuple[str, ...]] = {
    "domain": FRAMEWORKS
    + (
        "app.api",
        "app.application",
        "app.infrastructure",
        "app.models",
        "app.services",
        "wallet_sdk.db",
        "app.core",
        "app.schemas",
        "app.tasks",
        "app.admin",
        "app.messaging",
    ),
    "application": (
        "wallet_sdk.db",
        "fastapi",
        "starlette",
        "sqlalchemy",
        "sqladmin",
        "app.api",
        "app.admin",
    ),
    "infrastructure": ("fastapi", "starlette", "app.api", "app.admin"),
}


def _module_imports(path: Path) -> list[tuple[str, int]]:
    tree = ast.parse(path.read_text(), filename=str(path))
    found: list[tuple[str, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend((alias.name, node.lineno) for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                found.append((node.module, node.lineno))
    return found


def _layer_files(layer: str) -> list[Path]:
    package = APP_ROOT / layer
    if not package.exists():
        return []
    return sorted(package.rglob("*.py"))


def _violations(layer: str, forbidden: tuple[str, ...]) -> list[str]:
    out: list[str] = []
    for path in _layer_files(layer):
        for name, lineno in _module_imports(path):
            root = name.split(".")[0]
            hit = next(
                (
                    f
                    for f in forbidden
                    if name == f or name.startswith(f + ".") or root == f
                ),
                None,
            )
            if hit:
                rel = path.relative_to(APP_ROOT.parent)
                out.append(f"{rel}:{lineno} imports '{name}' (forbidden: {hit})")
    return out


@pytest.mark.parametrize("layer", sorted(FORBIDDEN))
def test_layer_only_depends_inward(layer: str) -> None:
    violations = _violations(layer, FORBIDDEN[layer])
    assert not violations, "\n".join(
        [f"app/{layer} broke the dependency rule:", *violations]
    )


def test_domain_is_importable_without_a_database() -> None:
    domain = APP_ROOT / "domain"
    if not domain.exists():
        pytest.skip("domain package not created yet")

    import importlib

    for path in sorted(domain.rglob("*.py")):
        if path.name == "__init__.py":
            module = ".".join(path.relative_to(APP_ROOT.parent).parts[:-1])
        else:
            module = ".".join(path.relative_to(APP_ROOT.parent).with_suffix("").parts)
        importlib.import_module(module)
