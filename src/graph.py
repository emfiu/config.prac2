"""Recursive dependency traversal and graph representations."""

from __future__ import annotations

from src.source import DependencySource


Graph = dict[str, list[str]]


def build_graph(
    source: DependencySource,
    root: str,
    version: str,
    max_depth: int,
    exclude_substring: str,
) -> Graph:
    """Build a depth-limited graph using recursive depth-first traversal."""
    graph: Graph = {}
    best_depth: dict[str, int] = {}
    active: set[str] = set()

    def visit(package: str, requirement: str, depth: int) -> None:
        if depth > max_depth:
            return
        previous_depth = best_depth.get(package)
        if previous_depth is not None and depth >= previous_depth:
            return
        best_depth[package] = depth
        graph.setdefault(package, [])
        if depth == max_depth:
            return
        dependencies = source.direct_dependencies(package, requirement)
        for dependency, dependency_version in dependencies.items():
            if exclude_substring and exclude_substring in dependency:
                continue
            children = graph.setdefault(package, [])
            if dependency not in children:
                children.append(dependency)
            graph.setdefault(dependency, [])
            if dependency in active:
                continue
            active.add(dependency)
            visit(dependency, dependency_version, depth + 1)
            active.remove(dependency)

    active.add(root)
    visit(root, version, 0)
    return graph


def walk_levels(graph: Graph, root: str) -> dict[str, int]:
    """Assign each reachable node its shortest distance from the root."""
    levels = {root: 0}
    pending = [root]
    cursor = 0
    while cursor < len(pending):
        package = pending[cursor]
        cursor += 1
        for dependency in graph.get(package, []):
            next_level = levels[package] + 1
            if dependency in levels and levels[dependency] <= next_level:
                continue
            levels[dependency] = next_level
            pending.append(dependency)
    return levels
