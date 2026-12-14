"""Data sources for local test graphs and the npm registry."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


TIMEOUT_SECONDS = 20
USER_AGENT = "prac2-variant7-dependency-visualizer/1.0"
NAME_PATTERN = re.compile(r"^[A-Z][A-Z0-9_-]*$")
MIN_SEMVER_COMPONENTS = 1
SEMVER_COMPONENT_COUNT = 3
ZERO_VERSION = 0
ONE_COMPONENT = 1


class DataSourceError(RuntimeError):
    """A registry or test-data error."""


class DependencySource(Protocol):
    """Interface used by the recursive graph builder."""

    def direct_dependencies(
        self, package: str, version: str
    ) -> dict[str, str]: ...


class TestGraphSource:
    """Read package edges from a local uppercase-name graph file."""

    def __init__(self, path: Path) -> None:
        self.graph = self._read_graph(path)

    @staticmethod
    def _read_graph(path: Path) -> dict[str, list[str]]:
        graph: dict[str, list[str]] = {}
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError as error:
            raise DataSourceError(str(error)) from error
        for line_number, raw_line in enumerate(lines, start=1):
            line = raw_line.partition("#")[0].strip()
            if not line:
                continue
            if "->" not in line:
                package = line
                dependency = None
            else:
                package, dependency = (
                    part.strip() for part in line.split("->", 1)
                )
            names = [package]
            if dependency is not None:
                names.extend(part.strip() for part in dependency.split(","))
            if any(not NAME_PATTERN.fullmatch(name) for name in names):
                raise DataSourceError(
                    f"invalid uppercase package name on line {line_number}"
                )
            graph.setdefault(package, [])
            if dependency is not None:
                graph[package].extend(names[1:])
                for child in names[1:]:
                    graph.setdefault(child, [])
        return graph

    def direct_dependencies(self, package: str, version: str) -> dict[str, str]:
        """Return local neighbours; versions are irrelevant in test mode."""
        if not NAME_PATTERN.fullmatch(package):
            raise DataSourceError(
                "test-mode package names must use uppercase Latin letters"
            )
        return {name: "1.0.0" for name in self.graph.get(package, [])}


class NpmRegistrySource:
    """Fetch package manifests directly from an npm-compatible registry."""

    def __init__(self, registry_url: str) -> None:
        self.registry_url = registry_url.rstrip("/")
        self._cache: dict[str, dict[str, object]] = {}

    def _packument(self, package: str) -> dict[str, object]:
        if package in self._cache:
            return self._cache[package]
        encoded = quote(package, safe="@")
        request = Request(
            f"{self.registry_url}/{encoded}",
            headers={
                "Accept": "application/vnd.npm.install-v1+json",
                "User-Agent": USER_AGENT,
            },
        )
        try:
            with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                value = json.loads(response.read().decode("utf-8"))
        except (HTTPError, URLError, TimeoutError, OSError) as error:
            raise DataSourceError(
                f"could not fetch npm metadata for {package}: {error}"
            ) from error
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise DataSourceError(
                f"invalid npm metadata for {package}: {error}"
            ) from error
        if not isinstance(value, dict):
            raise DataSourceError(f"invalid package metadata for {package}")
        self._cache[package] = value
        return value

    def direct_dependencies(self, package: str, version: str) -> dict[str, str]:
        """Select a version and return its declared runtime dependencies."""
        packument = self._packument(package)
        manifest = select_manifest(packument, version, package)
        dependencies: dict[str, str] = {}
        for field in ("dependencies", "optionalDependencies"):
            values = manifest.get(field, {})
            if isinstance(values, dict):
                dependencies.update(
                    {
                        str(name): str(requirement)
                        for name, requirement in values.items()
                    }
                )
        return dependencies


def parse_version(value: str) -> tuple[int, int, int] | None:
    """Read the numeric core of a semantic version."""
    core = re.split(r"[-+]", value, maxsplit=1)[0].split(".")
    component_count = len(core)
    valid_count = (
        MIN_SEMVER_COMPONENTS
        <= component_count
        <= SEMVER_COMPONENT_COUNT
    )
    if not valid_count or any(not part.isdigit() for part in core):
        return None
    parts = [int(part) for part in core]
    parts.extend([ZERO_VERSION] * (SEMVER_COMPONENT_COUNT - len(parts)))
    return parts[0], parts[1], parts[2]


def upper_bound(
    version: tuple[int, int, int],
    operator: str,
    component_count: int,
) -> tuple[int, int, int]:
    """Calculate an exclusive upper bound for caret or tilde ranges."""
    major, minor, patch = version
    if operator == "~":
        if component_count == ONE_COMPONENT:
            return major + 1, 0, 0
        return major, minor + 1, 0
    if major > ZERO_VERSION:
        return major + 1, 0, 0
    if minor > ZERO_VERSION:
        return 0, minor + 1, 0
    return 0, 0, patch + 1


def match_term(candidate: tuple[int, int, int], term: str) -> bool:
    """Check one comparator or partial-version term."""
    operators = (">=", "<=", ">", "<", "=", "^", "~")
    operator = next(
        (item for item in operators if term.startswith(item)), ""
    )
    raw_version = term[len(operator):] if operator else term
    parsed = parse_version(raw_version)
    if parsed is None:
        return _matches_partial(candidate, raw_version)
    if operator in {"^", "~"}:
        component_count = len(raw_version.split("."))
        upper = upper_bound(parsed, operator, component_count)
        return candidate >= parsed and candidate < upper
    if operator == ">=":
        return candidate >= parsed
    if operator == "<=":
        return candidate <= parsed
    if operator == ">":
        return candidate > parsed
    if operator == "<":
        return candidate < parsed
    if operator == "=":
        return candidate == parsed
    return _matches_partial(candidate, raw_version)


def _matches_partial(candidate: tuple[int, int, int], value: str) -> bool:
    """Match exact, partial, or wildcard numeric version components."""
    prefix: list[int] = []
    for component in value.split("."):
        if component in {"*", "x", "X"}:
            return candidate[:len(prefix)] == tuple(prefix)
        if not component.isdigit():
            return False
        prefix.append(int(component))
    return candidate[:len(prefix)] == tuple(prefix)


def version_satisfies(version: str, requirement: str) -> bool:
    """Handle common npm tags, exact versions and comparator ranges."""
    if requirement in {"", "*", "latest"}:
        return True
    candidate = parse_version(version)
    if candidate is None:
        return version == requirement
    for alternative in requirement.split("||"):
        terms = alternative.strip().replace(",", " ").split()
        if " - " in alternative:
            low, high = alternative.split(" - ", 1)
            low_version = parse_version(low.strip())
            high_version = parse_version(high.strip())
            if (
                low_version
                and high_version
                and low_version <= candidate <= high_version
            ):
                return True
        if terms and all(match_term(candidate, term) for term in terms):
            return True
    return False


def select_manifest(
    packument: dict[str, object], requested: str, package: str
) -> dict[str, object]:
    """Resolve a tag or semver range to a manifest."""
    versions = packument.get("versions", {})
    tags = packument.get("dist-tags", {})
    if not isinstance(versions, dict):
        raise DataSourceError(f"missing version list for {package}")
    if isinstance(tags, dict) and requested in tags:
        requested = str(tags[requested])
    if requested in versions and isinstance(versions[requested], dict):
        return versions[requested]
    candidates = sorted(
        (
            name
            for name in versions
            if parse_version(str(name)) is not None
            and "-" not in str(name)
        ),
        key=lambda name: parse_version(str(name)) or (0, 0, 0),
        reverse=True,
    )
    for name in candidates:
        if version_satisfies(str(name), requested):
            manifest = versions[name]
            if isinstance(manifest, dict):
                return manifest
    raise DataSourceError(
        f"no version of {package} matches {requested}"
    )
