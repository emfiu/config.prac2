"""Tests for dependency-first installation order."""

import unittest
from pathlib import Path

from src.graph import build_graph
from src.order import install_order
from src.source import TestGraphSource


DATA_FILE = Path(__file__).parents[1] / "testdata" / "dependencies.txt"


class OrderTests(unittest.TestCase):
    def test_dependencies_come_before_root(self) -> None:
        source = TestGraphSource(DATA_FILE)
        graph = build_graph(source, "A", "1.0.0", 4, "")
        ordered, cycles = install_order(graph, "A")
        self.assertEqual(ordered[-1], "A")
        self.assertEqual(cycles, [])

    def test_cycle_is_reported(self) -> None:
        source = TestGraphSource(DATA_FILE)
        graph = build_graph(source, "E", "1.0.0", 4, "")
        ordered, cycles = install_order(graph, "E")
        self.assertEqual(ordered, ["F", "E"])
        self.assertEqual(cycles, ["E"])


if __name__ == "__main__":
    unittest.main()
