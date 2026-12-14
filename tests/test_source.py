"""Tests for npm version-range selection and test graph parsing."""

import unittest

from src.source import (
    match_term,
    parse_version,
    select_manifest,
    version_satisfies,
)


class RegistryHelperTests(unittest.TestCase):
    def test_parse_version(self) -> None:
        self.assertEqual(parse_version("1.2.3"), (1, 2, 3))
        self.assertIsNone(parse_version("latest"))

    def test_common_npm_ranges(self) -> None:
        self.assertTrue(version_satisfies("2.5.0", "^2.1.0"))
        self.assertFalse(version_satisfies("3.0.0", "^2.1.0"))
        self.assertTrue(version_satisfies("1.4.3", "~1.4"))
        self.assertTrue(version_satisfies("1.9.0", "~1"))
        self.assertTrue(version_satisfies("1.9.0", "1.x"))
        self.assertTrue(version_satisfies("1.2.5", ">=1.2.0 <2.0.0"))

    def test_comparator_terms(self) -> None:
        candidate = parse_version("1.5.0")
        assert candidate is not None
        self.assertTrue(match_term(candidate, ">=1.4.0"))
        self.assertFalse(match_term(candidate, "<1.4.0"))

    def test_selects_tag_and_highest_matching_version(self) -> None:
        packument = {
            "dist-tags": {"latest": "2.0.0"},
            "versions": {
                "1.5.0": {"dependencies": {"left-pad": "^1.0.0"}},
                "2.0.0": {"dependencies": {"right-pad": "^2.0.0"}},
            },
        }
        tagged = select_manifest(packument, "latest", "sample")
        compatible = select_manifest(packument, "^1.0.0", "sample")
        self.assertIn("right-pad", tagged["dependencies"])
        self.assertIn("left-pad", compatible["dependencies"])


if __name__ == "__main__":
    unittest.main()
