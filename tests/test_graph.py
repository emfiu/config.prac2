"""Tests for DFS traversal, cycles, filtering, and graph output."""

import unittest
from pathlib import Path

from src.graph import build_graph
from src.source import TestGraphSource


DATA_FILE = Path(__file__).parents[1] / "testdata" / "dependencies.txt"


class GraphTests(unittest.TestCase):
    def setUp(self) -> None:
        self.source = TestGraphSource(DATA_FILE)

    def test_direct_dependencies_only(self) -> None:
        self.assertEqual(
            self.source.direct_dependencies("A", "1.0.0"),
            {"B": "1.0.0", "C": "1.0.0"},
        )

    def test_depth_limit(self) -> None:
        graph = build_graph(self.source, "A", "1.0.0", 1, "")
        self.assertEqual(graph, {"A": ["B", "C"], "B": [], "C": []})

    def test_diamond_graph_is_not_duplicated(self) -> None:
        graph = build_graph(self.source, "A", "1.0.0", 4, "")
        self.assertEqual(graph["A"], ["B", "C"])
        self.assertEqual(graph["B"], ["D"])
        self.assertEqual(graph["C"], ["D"])

    def test_filter_excludes_matching_nodes(self) -> None:
        graph = build_graph(self.source, "A", "1.0.0", 4, "C")
        self.assertNotIn("C", graph)
        self.assertEqual(graph["A"], ["B"])

if __name__ == "__main__":
    unittest.main()
