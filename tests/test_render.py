"""Tests for the labelled PNG graph renderer."""

import tempfile
import unittest
from pathlib import Path

from src.render import save_graph_png, to_d2


class RenderTests(unittest.TestCase):
    def test_d2_contains_nodes_and_edges(self) -> None:
        diagram = to_d2({"A": ["B"], "B": []}, "A")
        self.assertIn('"A (root)"', diagram)
        self.assertIn("node_0 -> node_1", diagram)

    def test_writes_png_and_d2_source(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            png = Path(temporary) / "graph.png"
            save_graph_png({"A": ["B"], "B": []}, "A", png)
            self.assertTrue(png.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertTrue(png.with_suffix(".d2").is_file())


if __name__ == "__main__":
    unittest.main()
