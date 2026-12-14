"""Dependency-first ordering for acyclic and cyclic graphs."""

from __future__ import annotations

from src.graph import Graph


def install_order(graph: Graph, root: str) -> tuple[list[str], list[str]]:
    """Return dependency-first order and nodes involved in cycles."""
    visited: set[str] = set()
    active: set[str] = set()
    ordered: list[str] = []
    cycle_nodes: set[str] = set()

    def visit(package: str) -> None:
        if package in active:
            cycle_nodes.add(package)
            return
        if package in visited:
            return
        active.add(package)
        for dependency in graph.get(package, []):
            visit(dependency)
        active.remove(package)
        visited.add(package)
        ordered.append(package)

    visit(root)
    return ordered, sorted(cycle_nodes)
