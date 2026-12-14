"""D2 export and a small Pillow-based PNG graph renderer."""

from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from src.graph import Graph, walk_levels


BACKGROUND = (250, 252, 255)
EDGE_COLOR = (100, 116, 139)
NODE_FILL = (225, 239, 255)
NODE_BORDER = (37, 99, 235)
TEXT_COLOR = (15, 23, 42)
PADDING = 48
COLUMN_GAP = 260
ROW_GAP = 116
BOX_HEIGHT = 52
BOX_PADDING = 18
MIN_BOX_WIDTH = 112
MIN_CANVAS_WIDTH = 640
MIN_CANVAS_HEIGHT = 320
ARROW_SIZE = 16
FORWARD_DIRECTION = 1
BACKWARD_DIRECTION = -1


def to_d2(graph: Graph, root: str) -> str:
    """Create a deterministic D2 text diagram for a dependency graph."""
    names = sorted(graph)
    identifiers = {name: f"node_{index}" for index, name in enumerate(names)}
    lines = ["direction: right", "", "# Package nodes"]
    for name in names:
        label = f"{name} (root)" if name == root else name
        lines.append(f"{identifiers[name]}: {json.dumps(label)}")
    lines.extend(["", "# Dependency edges"])
    for package in names:
        for dependency in sorted(graph[package]):
            lines.append(
                f"{identifiers[package]} -> {identifiers[dependency]}"
            )
    return "\n".join(lines) + "\n"


def _positions(
    graph: Graph,
    root: str,
) -> tuple[dict[str, tuple[int, int]], int, int]:
    """Lay nodes out in columns by dependency depth."""
    levels = walk_levels(graph, root)
    columns: dict[int, list[str]] = defaultdict(list)
    for package, level in levels.items():
        columns[level].append(package)
    for packages in columns.values():
        packages.sort()
    max_nodes = max((len(nodes) for nodes in columns.values()), default=1)
    max_level = max(levels.values(), default=0)
    width = max(MIN_CANVAS_WIDTH, PADDING * 2 + max_level * COLUMN_GAP)
    height = max(MIN_CANVAS_HEIGHT, PADDING * 2 + max_nodes * ROW_GAP)
    positions: dict[str, tuple[int, int]] = {}
    for level, packages in columns.items():
        column_height = len(packages) * ROW_GAP
        top = (height - column_height) // 2 + ROW_GAP // 2
        for index, package in enumerate(packages):
            x_position = PADDING + level * COLUMN_GAP
            y_position = top + index * ROW_GAP
            positions[package] = (x_position, y_position)
    return positions, width, height


def _box_width(
    draw: ImageDraw.ImageDraw,
    font: ImageFont.ImageFont,
    label: str,
) -> int:
    """Measure a node label and include horizontal padding."""
    bounds = draw.textbbox((0, 0), label, font=font)
    return max(MIN_BOX_WIDTH, bounds[2] - bounds[0] + BOX_PADDING * 2)


def _draw_arrow(
    draw: ImageDraw.ImageDraw,
    start: tuple[int, int],
    end: tuple[int, int],
) -> None:
    """Draw a line and triangular arrow head between two graph nodes."""
    draw.line((start, end), fill=EDGE_COLOR, width=3)
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    left = (
        end[0] - ARROW_SIZE * math.cos(angle - math.pi / 6),
        end[1] - ARROW_SIZE * math.sin(angle - math.pi / 6),
    )
    right = (
        end[0] - ARROW_SIZE * math.cos(angle + math.pi / 6),
        end[1] - ARROW_SIZE * math.sin(angle + math.pi / 6),
    )
    draw.polygon([end, left, right], fill=EDGE_COLOR)


def _edge_points(
    source: str,
    target: str,
    positions: dict[str, tuple[int, int]],
    widths: dict[str, int],
) -> tuple[tuple[int, int], tuple[int, int]]:
    """Return points at the edges of two labelled node boxes."""
    source_x, source_y = positions[source]
    target_x, target_y = positions[target]
    source_center_x = source_x + widths[source] // 2
    target_center_x = target_x + widths[target] // 2
    if source_center_x == target_center_x:
        direction = (
            FORWARD_DIRECTION
            if target_y > source_y
            else BACKWARD_DIRECTION
        )
        start = (source_center_x, source_y + direction * BOX_HEIGHT // 2)
        target_edge = target_y - direction * BOX_HEIGHT // 2
        end = (target_center_x, target_edge - direction * ARROW_SIZE)
        return start, end
    direction = (
        FORWARD_DIRECTION
        if target_center_x > source_center_x
        else BACKWARD_DIRECTION
    )
    forward = direction == FORWARD_DIRECTION
    source_edge = source_x + widths[source] if forward else source_x
    target_edge = target_x if forward else target_x + widths[target]
    start = (source_edge, source_y)
    end = (target_edge - direction * ARROW_SIZE, target_y)
    return start, end


def save_graph_png(graph: Graph, root: str, path: Path) -> None:
    """Save the graph as D2 source and a labelled PNG image."""
    positions, width, height = _positions(graph, root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.with_suffix(".d2").write_text(to_d2(graph, root), encoding="utf-8")
    image = Image.new("RGB", (width, height), BACKGROUND)
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()
    widths = {name: _box_width(draw, font, name) for name in positions}
    for package, (x, y) in positions.items():
        box = (
            x,
            y - BOX_HEIGHT // 2,
            x + widths[package],
            y + BOX_HEIGHT // 2,
        )
        draw.rounded_rectangle(
            box, radius=12, fill=NODE_FILL, outline=NODE_BORDER, width=2
        )
        bounds = draw.textbbox((0, 0), package, font=font)
        text_y = y - (bounds[3] - bounds[1]) // 2
        draw.text(
            (x + BOX_PADDING, text_y), package, fill=TEXT_COLOR, font=font
        )
    for package, dependencies in graph.items():
        for dependency in dependencies:
            if dependency not in positions:
                continue
            start, end = _edge_points(
                package, dependency, positions, widths
            )
            _draw_arrow(draw, start, end)
    image.save(path, format="PNG")
