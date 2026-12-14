"""Command-line entry point for the npm dependency visualizer."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src.config import (
    ConfigurationError,
    read_yaml,
    show_parameters,
    validate,
)
from src.graph import build_graph
from src.order import install_order
from src.render import save_graph_png
from src.source import DataSourceError, NpmRegistrySource, TestGraphSource


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="Build a dependency graph from npm package metadata."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config.yaml"),
        help="YAML configuration file (default: config.yaml)",
    )
    parser.add_argument(
        "--show-install-order",
        action="store_true",
        help="print a dependency-first installation order",
    )
    return parser


def make_source(test_mode: bool, repository: str, base_dir: Path):
    """Select the local graph or npm registry data source."""
    if not test_mode:
        return NpmRegistrySource(repository)
    graph_path = Path(repository)
    if not graph_path.is_absolute():
        graph_path = base_dir / graph_path
    return TestGraphSource(graph_path)


def show_direct_dependencies(package: str, version: str,
                             dependencies: dict[str, str]) -> None:
    """Display direct dependencies without listing transitive packages."""
    print(f"Direct dependencies for {package}@{version}:")
    if not dependencies:
        print("  (none)")
        return
    for name, requirement in sorted(dependencies.items()):
        print(f"  {name} ({requirement})")


def show_install_order(graph: dict[str, list[str]], root: str) -> None:
    """Print install order and identify cycles that affect the ordering."""
    ordered, cycles = install_order(graph, root)
    print("Install order (dependencies first):")
    for package in ordered:
        print(f"  {package}")
    if cycles:
        print("Cycle detected; this order is only a traversal order: "
              + ", ".join(cycles))


def run(config_path: Path, show_order: bool) -> None:
    """Load settings, fetch dependencies, and write graph artifacts."""
    absolute_config = config_path.resolve()
    raw = read_yaml(absolute_config)
    show_parameters(raw)
    settings = validate(raw, absolute_config.parent)
    source = make_source(
        settings.test_mode, settings.repository, absolute_config.parent
    )
    direct = source.direct_dependencies(settings.package, settings.version)
    show_direct_dependencies(settings.package, settings.version, direct)
    graph = build_graph(
        source,
        settings.package,
        settings.version,
        settings.max_depth,
        settings.exclude_substring,
    )
    if show_order:
        show_install_order(graph, settings.package)
    save_graph_png(graph, settings.package, settings.image_file)
    print(f"D2 diagram saved to {settings.image_file.with_suffix('.d2')}")
    print(f"PNG image saved to {settings.image_file}")


def main(argv: list[str] | None = None) -> int:
    """Run the visualizer and convert expected errors into CLI messages."""
    args = build_parser().parse_args(argv)
    try:
        run(args.config, args.show_install_order)
    except (ConfigurationError, DataSourceError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
