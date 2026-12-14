"""Tests for YAML parameter parsing and validation."""

import tempfile
import unittest
from pathlib import Path

from src.config import ConfigurationError, read_yaml, validate


class ConfigTests(unittest.TestCase):
    def valid_config(self, repository: str) -> dict[str, object]:
        return {
            "package": "A",
            "repository": repository,
            "test_mode": True,
            "version": "1.0.0",
            "image_file": "graph.png",
            "max_depth": 3,
            "exclude_substring": "",
        }

    def test_reads_yaml_mapping(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "config.yaml"
            path.write_text("package: A\ntest_mode: true\n", encoding="utf-8")
            self.assertEqual(read_yaml(path)["package"], "A")

    def test_valid_config_resolves_output_path(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "graph.txt").write_text("A\n", encoding="utf-8")
            settings = validate(self.valid_config("graph.txt"), root)
            self.assertEqual(settings.image_file, root / "graph.png")

    def test_reports_invalid_parameters(self) -> None:
        values = self.valid_config("missing.txt")
        values["test_mode"] = "yes"
        values["max_depth"] = -1
        values["image_file"] = "graph.jpg"
        with self.assertRaisesRegex(ConfigurationError, "test_mode"):
            validate(values, Path.cwd())

    def test_rejects_non_mapping_yaml(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "config.yaml"
            path.write_text("- A\n- B\n", encoding="utf-8")
            with self.assertRaisesRegex(ConfigurationError, "mapping"):
                read_yaml(path)


if __name__ == "__main__":
    unittest.main()
