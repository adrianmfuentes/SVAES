"""Grafo de imports internos de un árbol de código, obtenido por análisis estático (AST)."""
import ast
from pathlib import Path


def _module_name(path: Path, root: Path) -> str:
    parts = path.relative_to(root).with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def _longest_known(name: str, modules: dict[str, Path]) -> str | None:
    while name and name not in modules:
        name = name.rpartition(".")[0]
    return name or None


def _imported(node: ast.AST, module: str, is_package: bool, modules: dict[str, Path]):
    if isinstance(node, ast.Import):
        for alias in node.names:
            yield _longest_known(alias.name, modules)
    elif isinstance(node, ast.ImportFrom):
        base = node.module or ""
        if node.level:
            package = module.split(".") if is_package else module.split(".")[:-1]
            package = package[: len(package) - node.level + 1]
            base = ".".join([*package, base] if base else package)
        for alias in node.names:
            submodule = f"{base}.{alias.name}"
            yield submodule if submodule in modules else _longest_known(base, modules)


def build_graph(root: Path) -> dict[str, set[str]]:
    """Módulo -> módulos internos que importa (absolutos y relativos, también dentro de funciones)."""
    modules: dict[str, Path | None] = {_module_name(path, root): path for path in root.rglob("*.py")}
    # Los paquetes sin `__init__.py` también se pueden importar: son nodos sin imports propios.
    for path in [path for path in modules.values() if path]:
        for parent in path.relative_to(root).parents[:-1]:
            modules.setdefault(".".join(parent.parts), None)
    graph: dict[str, set[str]] = {}
    for module, path in modules.items():
        if path is None:
            graph[module] = set()
            continue
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        graph[module] = {
            target
            for node in ast.walk(tree)
            for target in _imported(node, module, path.name == "__init__.py", modules)
            if target and target != module
        }
    return graph


def find_cycle(graph: dict[str, set[str]]) -> list[str] | None:
    """Primer ciclo encontrado como camino cerrado `a -> b -> a`, o None."""
    done: set[str] = set()
    path: list[str] = []

    def visit(node: str) -> list[str] | None:
        if node in path:
            return [*path[path.index(node):], node]
        if node in done:
            return None
        path.append(node)
        for target in sorted(graph.get(node, ())):
            cycle = visit(target)
            if cycle:
                return cycle
        path.pop()
        done.add(node)
        return None

    for node in sorted(graph):
        cycle = visit(node)
        if cycle:
            return cycle
    return None


def collapse(graph: dict[str, set[str]], depth: int) -> dict[str, set[str]]:
    """Grafo de paquetes: cada módulo se reduce a sus primeros `depth` nombres."""
    def package(module: str) -> str:
        return ".".join(module.split(".")[:depth])

    packages: dict[str, set[str]] = {}
    for module, targets in graph.items():
        source = package(module)
        packages.setdefault(source, set()).update(
            package(target) for target in targets if package(target) != source
        )
    return packages


def cross_feature_imports(graph: dict[str, set[str]]) -> list[str]:
    """Importaciones `features.X -> features.Y`, con el módulo que las introduce."""
    def feature(module: str) -> str | None:
        parts = module.split(".")
        return parts[1] if parts[0] == "features" and len(parts) > 1 else None

    return sorted(
        f"{module} -> {target}"
        for module, targets in graph.items()
        for target in targets
        if feature(module) and feature(target) and feature(module) != feature(target)
    )
