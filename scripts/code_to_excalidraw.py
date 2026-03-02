#!/usr/bin/env python3
"""Generate an importable Excalidraw scene from source code."""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable


SUPPORTED_SUFFIXES = {
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".mjs",
    ".cjs",
    ".py",
    ".go",
    ".java",
    ".kt",
    ".rs",
}

DEFAULT_EXCLUDES = {
    ".git",
    "node_modules",
    "dist",
    "build",
    "target",
    "vendor",
    "coverage",
    ".next",
    ".turbo",
    "tmp",
    "out",
}


@dataclass
class Node:
    path: Path
    display_path: str
    directory_key: str
    imports: set[str] = field(default_factory=set)
    symbols: list[str] = field(default_factory=list)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate an Excalidraw scene from source files."
    )
    parser.add_argument(
        "--input",
        nargs="+",
        required=True,
        help="One or more files or directories to analyze.",
    )
    parser.add_argument(
        "--output",
        required=True,
        help="Output path for the .excalidraw scene.",
    )
    parser.add_argument(
        "--title",
        default="Code Diagram",
        help="Title text placed on the canvas.",
    )
    parser.add_argument(
        "--max-files",
        type=int,
        default=36,
        help="Maximum number of files to include after filtering.",
    )
    parser.add_argument(
        "--include-symbols",
        action="store_true",
        help="Include top-level symbols in file cards.",
    )
    parser.add_argument(
        "--symbol-limit",
        type=int,
        default=3,
        help="Maximum number of symbols shown per file card.",
    )
    parser.add_argument(
        "--exclude",
        nargs="*",
        default=[],
        help="Additional path segments to exclude.",
    )
    return parser.parse_args()


def gather_files(inputs: list[str], excludes: set[str]) -> list[Path]:
    files: list[Path] = []
    seen: set[Path] = set()
    for raw in inputs:
        path = Path(raw).expanduser().resolve()
        if not path.exists():
            continue
        if path.is_file():
            if path.suffix in SUPPORTED_SUFFIXES and not is_excluded(path, excludes):
                seen.add(path)
            continue
        for child in sorted(path.rglob("*")):
            if child.is_file() and child.suffix in SUPPORTED_SUFFIXES:
                if not is_excluded(child, excludes):
                    seen.add(child.resolve())
    files.extend(sorted(seen))
    return files


def is_excluded(path: Path, excludes: set[str]) -> bool:
    return any(part in excludes for part in path.parts)


def repo_root_for(paths: list[Path]) -> Path:
    if len(paths) == 1:
        return paths[0].parent if paths[0].is_file() else paths[0]
    common = Path(paths[0])
    for path in paths[1:]:
        common = Path(
            *common.parts[: len([a for a, b in zip(common.parts, path.parts) if a == b])]
        )
    return common if common.parts else Path("/")


def parse_file(path: Path, root: Path, include_symbols: bool, symbol_limit: int) -> Node:
    text = path.read_text(encoding="utf-8", errors="ignore")
    display = str(path.relative_to(root)) if is_relative_to(path, root) else str(path)
    directory = str(Path(display).parent)
    directory_key = "." if directory in ("", ".") else directory
    imports = extract_imports(text, path.suffix)
    symbols = extract_symbols(text, path.suffix)[:symbol_limit] if include_symbols else []
    return Node(
        path=path,
        display_path=display,
        directory_key=directory_key,
        imports=imports,
        symbols=symbols,
    )


def is_relative_to(path: Path, other: Path) -> bool:
    try:
        path.relative_to(other)
        return True
    except ValueError:
        return False


def extract_imports(text: str, suffix: str) -> set[str]:
    patterns: list[re.Pattern[str]] = []
    if suffix in {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"}:
        patterns = [
            re.compile(r"""import\s+.*?\s+from\s+['"]([^'"]+)['"]"""),
            re.compile(r"""import\s*\(\s*['"]([^'"]+)['"]\s*\)"""),
            re.compile(r"""require\(\s*['"]([^'"]+)['"]\s*\)"""),
            re.compile(r"""export\s+.*?\s+from\s+['"]([^'"]+)['"]"""),
        ]
    elif suffix == ".py":
        patterns = [
            re.compile(r"^\s*from\s+([A-Za-z0-9_\.]+)\s+import\s+", re.M),
            re.compile(r"^\s*import\s+([A-Za-z0-9_\. ,]+)", re.M),
        ]
    elif suffix in {".java", ".kt"}:
        patterns = [re.compile(r"^\s*import\s+([A-Za-z0-9_\.\*]+);?", re.M)]
    elif suffix == ".go":
        patterns = [re.compile(r'"([^"]+)"')]
    elif suffix == ".rs":
        patterns = [
            re.compile(r"^\s*use\s+([A-Za-z0-9_:]+)", re.M),
            re.compile(r"^\s*mod\s+([A-Za-z0-9_]+)", re.M),
        ]

    imports: set[str] = set()
    for pattern in patterns:
        for match in pattern.findall(text):
            if isinstance(match, tuple):
                parts = [part for part in match if part]
                imports.update(parts)
                continue
            if suffix == ".py" and "," in match and " " in match:
                imports.update(item.strip() for item in match.split(",") if item.strip())
            else:
                imports.add(match.strip())
    return {item for item in imports if item}


def extract_symbols(text: str, suffix: str) -> list[str]:
    patterns: list[re.Pattern[str]] = []
    if suffix in {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"}:
        patterns = [
            re.compile(r"^\s*export\s+class\s+([A-Za-z0-9_]+)", re.M),
            re.compile(r"^\s*class\s+([A-Za-z0-9_]+)", re.M),
            re.compile(r"^\s*export\s+function\s+([A-Za-z0-9_]+)", re.M),
            re.compile(r"^\s*function\s+([A-Za-z0-9_]+)", re.M),
            re.compile(r"^\s*export\s+(?:const|let|var)\s+([A-Za-z0-9_]+)\s*=", re.M),
            re.compile(r"^\s*(?:const|let|var)\s+([A-Za-z0-9_]+)\s*=\s*\(", re.M),
            re.compile(r"^\s*export\s+interface\s+([A-Za-z0-9_]+)", re.M),
            re.compile(r"^\s*interface\s+([A-Za-z0-9_]+)", re.M),
            re.compile(r"^\s*type\s+([A-Za-z0-9_]+)\s*=", re.M),
        ]
    elif suffix == ".py":
        patterns = [
            re.compile(r"^\s*class\s+([A-Za-z0-9_]+)", re.M),
            re.compile(r"^\s*def\s+([A-Za-z0-9_]+)", re.M),
        ]
    elif suffix == ".go":
        patterns = [
            re.compile(r"^\s*type\s+([A-Za-z0-9_]+)\s+", re.M),
            re.compile(r"^\s*func\s+(?:\([^)]+\)\s*)?([A-Za-z0-9_]+)\s*\(", re.M),
        ]
    elif suffix in {".java", ".kt"}:
        patterns = [
            re.compile(r"^\s*(?:public\s+)?(?:abstract\s+)?class\s+([A-Za-z0-9_]+)", re.M),
            re.compile(r"^\s*(?:public\s+)?interface\s+([A-Za-z0-9_]+)", re.M),
            re.compile(r"^\s*(?:public\s+)?enum\s+([A-Za-z0-9_]+)", re.M),
            re.compile(r"^\s*(?:public\s+)?record\s+([A-Za-z0-9_]+)", re.M),
        ]
    elif suffix == ".rs":
        patterns = [
            re.compile(r"^\s*struct\s+([A-Za-z0-9_]+)", re.M),
            re.compile(r"^\s*enum\s+([A-Za-z0-9_]+)", re.M),
            re.compile(r"^\s*trait\s+([A-Za-z0-9_]+)", re.M),
            re.compile(r"^\s*fn\s+([A-Za-z0-9_]+)", re.M),
        ]

    found: list[str] = []
    seen: set[str] = set()
    for pattern in patterns:
        for match in pattern.findall(text):
            if match not in seen:
                found.append(match)
                seen.add(match)
    return found


def resolve_internal_edges(nodes: list[Node], root: Path) -> list[tuple[str, str]]:
    path_map = {node.path: node for node in nodes}
    display_map = {node.display_path: node for node in nodes}
    edges: set[tuple[str, str]] = set()
    for node in nodes:
        for imp in node.imports:
            target = resolve_import(node.path, imp, path_map, display_map, root)
            if target and target.display_path != node.display_path:
                edges.add((node.display_path, target.display_path))
    return sorted(edges)


def resolve_import(
    source_path: Path,
    raw_import: str,
    path_map: dict[Path, Node],
    display_map: dict[str, Node],
    root: Path,
) -> Node | None:
    if raw_import.startswith("."):
        candidates = relative_candidates(source_path.parent, raw_import)
        for candidate in candidates:
            resolved = candidate.resolve()
            if resolved in path_map:
                return path_map[resolved]
        return None

    normalized = raw_import.replace(".", "/").replace("::", "/")
    possible_suffixes = list(SUPPORTED_SUFFIXES) + ["/__init__.py", "/index.ts", "/index.tsx", "/index.js"]
    for suffix in possible_suffixes:
        candidate = root / f"{normalized}{suffix}"
        candidate = candidate.resolve()
        if candidate in path_map:
            return path_map[candidate]

    for display, node in display_map.items():
        if display.endswith(f"{normalized}.py") or display.endswith(f"{normalized}.go"):
            return node
        stem = display.rsplit(".", 1)[0]
        if stem.endswith(normalized):
            return node
    return None


def relative_candidates(base: Path, raw_import: str) -> list[Path]:
    target = (base / raw_import).resolve()
    candidates = [target]
    candidates.extend(target.with_suffix(suffix) for suffix in SUPPORTED_SUFFIXES)
    candidates.extend(
        target / index_name
        for index_name in ("index.ts", "index.tsx", "index.js", "index.jsx", "__init__.py")
    )
    return candidates


def clamp_files(nodes: list[Node], max_files: int) -> list[Node]:
    prioritized = sorted(
        nodes,
        key=lambda node: (-len(node.imports), node.directory_key, node.display_path),
    )
    limited = prioritized[:max_files]
    return sorted(limited, key=lambda node: (node.directory_key, node.display_path))


def text_size(text: str, font_size: int = 20) -> tuple[int, int]:
    lines = text.splitlines() or [text]
    width = int(max(len(line) for line in lines) * font_size * 0.58) + 24
    height = int(len(lines) * font_size * 1.35) + 12
    return width, height


def make_base_element(kind: str, x: float, y: float, width: float, height: float) -> dict:
    now = int(time.time() * 1000)
    return {
        "id": uuid.uuid4().hex[:16],
        "type": kind,
        "x": x,
        "y": y,
        "width": width,
        "height": height,
        "angle": 0,
        "strokeColor": "#1f2937",
        "backgroundColor": "transparent",
        "fillStyle": "solid",
        "strokeWidth": 1,
        "strokeStyle": "solid",
        "roughness": 1,
        "opacity": 100,
        "groupIds": [],
        "frameId": None,
        "roundness": {"type": 3},
        "seed": random.randint(1, 2**31 - 1),
        "version": 1,
        "versionNonce": random.randint(1, 2**31 - 1),
        "isDeleted": False,
        "boundElements": [],
        "updated": now,
        "link": None,
        "locked": False,
    }


def rectangle(x: float, y: float, width: float, height: float, background: str) -> dict:
    element = make_base_element("rectangle", x, y, width, height)
    element["backgroundColor"] = background
    return element


def text_element(x: float, y: float, text: str, font_size: int = 20, color: str = "#111827") -> dict:
    width, height = text_size(text, font_size=font_size)
    element = make_base_element("text", x, y, width, height)
    element.update(
        {
            "strokeColor": color,
            "backgroundColor": "transparent",
            "text": text,
            "fontSize": font_size,
            "fontFamily": 3,
            "textAlign": "left",
            "verticalAlign": "top",
            "baseline": int(height - font_size * 0.2),
            "containerId": None,
            "originalText": text,
            "lineHeight": 1.25,
        }
    )
    return element


def arrow(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    start_binding: dict | None,
    end_binding: dict | None,
) -> dict:
    x = x1
    y = y1
    element = make_base_element("arrow", x, y, abs(x2 - x1), abs(y2 - y1))
    element.update(
        {
            "points": [[0, 0], [x2 - x1, y2 - y1]],
            "lastCommittedPoint": None,
            "startBinding": start_binding,
            "endBinding": end_binding,
            "startArrowhead": None,
            "endArrowhead": "arrow",
            "elbowed": False,
        }
    )
    return element


def build_scene(nodes: list[Node], edges: list[tuple[str, str]], title: str) -> dict:
    directories: dict[str, list[Node]] = defaultdict(list)
    for node in nodes:
        directories[node.directory_key].append(node)

    elements: list[dict] = []
    positions: dict[str, dict] = {}

    title_el = text_element(80, 40, title, font_size=28, color="#0f172a")
    subtitle_el = text_element(
        80,
        82,
        f"{len(nodes)} files, {len(edges)} internal dependencies",
        font_size=16,
        color="#475569",
    )
    elements.extend([title_el, subtitle_el])

    left_margin = 80
    top_margin = 150
    column_width = 360
    card_width = 280
    card_gap = 26
    row_gap = 22

    for column_index, directory in enumerate(sorted(directories)):
        x = left_margin + column_index * column_width
        y = top_margin
        header = text_element(x, y, directory, font_size=18, color="#334155")
        elements.append(header)
        y += 40

        for node in directories[directory]:
            body_lines = [Path(node.display_path).name]
            if node.symbols:
                body_lines.append("")
                body_lines.extend(f"• {symbol}" for symbol in node.symbols)
            text = "\n".join(body_lines)
            _, text_height = text_size(text, font_size=16)
            card_height = max(84, text_height + 24)

            rect = rectangle(x, y, card_width, card_height, background="#f8fafc")
            label = text_element(x + 16, y + 14, text, font_size=16, color="#0f172a")
            elements.extend([rect, label])

            positions[node.display_path] = {
                "x": x,
                "y": y,
                "width": card_width,
                "height": card_height,
                "id": rect["id"],
            }
            y += card_height + row_gap

    for source, target in edges:
        start = positions.get(source)
        end = positions.get(target)
        if not start or not end:
            continue
        start_x = start["x"] + start["width"]
        start_y = start["y"] + start["height"] / 2
        end_x = end["x"]
        end_y = end["y"] + end["height"] / 2
        elements.append(
            arrow(
                start_x,
                start_y,
                end_x,
                end_y,
                {"elementId": start["id"], "focus": 0, "gap": 1},
                {"elementId": end["id"], "focus": 0, "gap": 1},
            )
        )

    max_x = max((el["x"] + el["width"] for el in elements if "width" in el), default=1200)
    max_y = max((el["y"] + el["height"] for el in elements if "height" in el), default=900)

    return {
        "type": "excalidraw",
        "version": 2,
        "source": "https://excalidraw.com",
        "elements": elements,
        "appState": {
            "gridSize": None,
            "viewBackgroundColor": "#ffffff",
            "currentItemStrokeColor": "#1f2937",
            "currentItemBackgroundColor": "transparent",
            "currentItemFillStyle": "solid",
            "currentItemStrokeWidth": 1,
            "currentItemStrokeStyle": "solid",
            "currentItemRoughness": 1,
            "currentItemOpacity": 100,
            "scrollX": 0,
            "scrollY": 0,
            "zoom": {"value": min(1, 1400 / max(max_x, max_y, 1400))},
        },
        "files": {},
    }


def main() -> int:
    args = parse_args()
    excludes = DEFAULT_EXCLUDES | set(args.exclude)
    input_paths = [Path(item).expanduser().resolve() for item in args.input]
    files = gather_files(args.input, excludes)
    if not files:
        raise SystemExit("No supported source files found.")

    root = repo_root_for(input_paths)
    nodes = [
        parse_file(path, root, args.include_symbols, args.symbol_limit)
        for path in files
    ]
    nodes = clamp_files(nodes, args.max_files)
    kept_paths = {node.path for node in nodes}
    nodes = [node for node in nodes if node.path in kept_paths]
    edges = resolve_internal_edges(nodes, root)
    scene = build_scene(nodes, edges, args.title)

    output_path = Path(args.output).expanduser().resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(scene, ensure_ascii=False, indent=2), encoding="utf-8")

    summary = {
        "output": str(output_path),
        "files": len(nodes),
        "edges": len(edges),
        "title": args.title,
    }
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
