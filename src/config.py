"""YAML configuration loading and validation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml


CONFIG_KEYS = (
    "package",
    "repository",
    "test_mode",
    "version",
    "image_file",
    "max_depth",
    "exclude_substring",
)
MIN_DEPTH = 0
MAX_DEPTH = 500
PNG_SUFFIX = ".png"
TEXT_FIELDS = {
    "package": "package must be a non-empty string",
    "repository": "repository must be a non-empty string",
    "version": "version must be a non-empty string",
    "exclude_substring": "exclude_substring must be a string",
}


class ConfigurationError(ValueError):
    """An invalid or incomplete YAML configuration."""


@dataclass(frozen=True)
class Settings:
    """Validated parameters used by the visualizer."""

    package: str
    repository: str
    test_mode: bool
    version: str
    image_file: Path
    max_depth: int
    exclude_substring: str


def read_yaml(path: Path) -> dict[str, Any]:
    """Read a YAML mapping and report file or syntax errors."""
    try:
        value = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise ConfigurationError(str(error)) from error
    except yaml.YAMLError as error:
        raise ConfigurationError(f"invalid YAML: {error}") from error
    if not isinstance(value, dict):
        raise ConfigurationError("configuration must be a YAML mapping")
    return value


def show_parameters(raw: dict[str, Any]) -> None:
    """Print every user-configurable value before validation."""
    print("Configuration:")
    for key in CONFIG_KEYS:
        print(f"  {key}: {raw.get(key, '<missing>')}")


def _validate_repository(
    repository: object,
    test_mode: object,
    base_dir: Path,
    errors: list[str],
) -> None:
    """Validate the repository field for the selected source mode."""
    if not isinstance(repository, str) or not isinstance(test_mode, bool):
        return
    if test_mode and repository.strip():
        data_path = Path(repository)
        if not data_path.is_absolute():
            data_path = base_dir / data_path
        if not data_path.is_file():
            errors.append("repository test file does not exist")
    if not test_mode:
        parsed = urlsplit(repository)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            errors.append("repository must be an HTTP or HTTPS registry URL")


def _validate_text_fields(raw: dict[str, Any], errors: list[str]) -> None:
    """Check required text fields and the optional filter substring."""
    for key, message in TEXT_FIELDS.items():
        value = raw.get(key)
        required = key != "exclude_substring"
        if not isinstance(value, str) or (required and not value.strip()):
            errors.append(message)


def _validate_mode(raw: dict[str, Any], errors: list[str]) -> None:
    """Ensure the test-mode setting is a YAML boolean."""
    if not isinstance(raw.get("test_mode"), bool):
        errors.append("test_mode must be true or false")


def _validate_image_file(raw: dict[str, Any], errors: list[str]) -> None:
    """Check the configured output path and PNG suffix."""
    image_file = raw.get("image_file")
    if not isinstance(image_file, str) or not image_file.strip():
        errors.append("image_file must be a non-empty path")
    elif Path(image_file).suffix.lower() != PNG_SUFFIX:
        errors.append("image_file must end with .png")


def _validate_depth(raw: dict[str, Any], errors: list[str]) -> None:
    """Check the DFS depth is an integer within the supported range."""
    max_depth = raw.get("max_depth")
    if isinstance(max_depth, bool) or not isinstance(max_depth, int):
        errors.append("max_depth must be an integer")
    elif max_depth < MIN_DEPTH:
        errors.append("max_depth must be non-negative")
    elif max_depth > MAX_DEPTH:
        errors.append(f"max_depth must not exceed {MAX_DEPTH}")


def _validate_fields(raw: dict[str, Any], base_dir: Path) -> list[str]:
    """Collect validation errors for all user-configurable fields."""
    errors: list[str] = []
    _validate_text_fields(raw, errors)
    _validate_mode(raw, errors)
    _validate_image_file(raw, errors)
    _validate_depth(raw, errors)
    _validate_repository(
        raw.get("repository"), raw.get("test_mode"), base_dir, errors
    )
    return errors


def validate(raw: dict[str, Any], base_dir: Path) -> Settings:
    """Validate settings and resolve output and test-data paths."""
    errors = _validate_fields(raw, base_dir)
    if errors:
        raise ConfigurationError("; ".join(errors))

    package = raw["package"]
    repository = raw["repository"]
    test_mode = raw["test_mode"]
    version = raw["version"]
    image_file = raw["image_file"]
    max_depth = raw["max_depth"]
    exclude = raw["exclude_substring"]
    output_path = Path(image_file)
    if not output_path.is_absolute():
        output_path = base_dir / output_path
    return Settings(
        package=package.strip(),
        repository=repository.rstrip("/"),
        test_mode=test_mode,
        version=version.strip(),
        image_file=output_path,
        max_depth=max_depth,
        exclude_substring=exclude,
    )
