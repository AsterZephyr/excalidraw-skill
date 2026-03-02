---
name: excalidraw-skill
description: Generate Excalidraw architecture diagrams from source code and repository structure. Use when Codex needs to inspect a codebase, summarize modules/files/dependencies visually, create importable `.excalidraw` scenes, or prepare diagrams for Excalidraw and Excalidraw MCP/live canvas workflows.
---

# Excalidraw Code Diagram

Turn code into Excalidraw scenes that can be imported directly into Excalidraw, then refined manually or through an Excalidraw MCP server.
Default to generating a deterministic `.excalidraw` file first. Only switch to live-canvas editing when the environment already has Excalidraw MCP configured.

## Quick start

Set the skill path once:

```bash
export CODEX_HOME="${CODEX_HOME:-$HOME/.codex}"
export EXCALI_SKILL="$CODEX_HOME/skills/excalidraw-skill"
export EXCALI_CODE="$EXCALI_SKILL/scripts/code_to_excalidraw.py"
```

Generate a repo-level diagram:

```bash
python3 "$EXCALI_CODE" \
  --input /path/to/repo \
  --output /path/to/repo/output/architecture.excalidraw \
  --title "Repository Architecture"
```

Generate a focused diagram with symbols:

```bash
python3 "$EXCALI_CODE" \
  --input src/services src/api \
  --output output/services.excalidraw \
  --title "Services and API" \
  --include-symbols \
  --max-files 30
```

Then open [https://excalidraw.com](https://excalidraw.com) and import the generated file.

## Workflow

1. Choose the scope before drawing.
   Prefer a subdirectory or a bounded file set when the repo is large. Diagrams become unreadable faster than the code does.
2. Generate the scene file.
   Use `scripts/code_to_excalidraw.py` and keep the output under `output/` inside the current repo unless the user asks otherwise.
3. Inspect the graph before regenerating.
   If the diagram is dense, reduce scope, lower `--max-files`, or exclude generated/vendor folders.
4. Refine the scene.
   Import into Excalidraw for manual edits, or use an Excalidraw MCP server if the environment already exposes one.

## What the bundled script does

`scripts/code_to_excalidraw.py` scans common source file types:

- JavaScript / TypeScript: `.js`, `.jsx`, `.ts`, `.tsx`, `.mjs`, `.cjs`
- Python: `.py`
- Go: `.go`
- Java: `.java`
- Kotlin: `.kt`
- Rust: `.rs`

It extracts:

- file nodes
- relative import/dependency edges between scanned files
- optional top-level symbols such as classes, functions, interfaces, and types

It outputs a valid Excalidraw scene JSON with positioned rectangles, labels, and arrows.

## Recommended operating modes

### 1. Importable scene file

Use this by default. It is the most reliable path and does not depend on browser state or MCP availability.

Recommended command:

```bash
python3 "$EXCALI_CODE" \
  --input . \
  --output output/diagram.excalidraw \
  --title "Code Diagram"
```

### 2. Live Excalidraw canvas

Use this only when an Excalidraw MCP server is already configured and reachable.
Read `references/live-canvas.md` for the expected setup and tool shape, based on `yctimlin/mcp_excalidraw`.

When live canvas is available:

1. Generate the scene file first anyway.
2. Use the scene file as the source of truth.
3. Recreate or refine the scene on the canvas through MCP element tools.

Do not assume live canvas exists unless you can verify the MCP tool is present in the environment.

## Tuning rules

- Prefer file-level diagrams first. Add symbols only for smaller scopes.
- Treat third-party imports as noise unless the user explicitly wants dependency mapping.
- Exclude vendor/build folders aggressively: `node_modules`, `dist`, `build`, `target`, `vendor`, `.git`, `coverage`, `tmp`, `out`.
- If the repository is polyglot, diagram one subsystem at a time instead of forcing a single giant map.
- When the user asks for a sequence/flow diagram rather than a structure diagram, this skill is the wrong tool. Use Mermaid or FigJam tooling instead.

## Common commands

Restrict to one service:

```bash
python3 "$EXCALI_CODE" \
  --input services/billing \
  --output output/billing.excalidraw \
  --title "Billing Service"
```

Exclude generated folders:

```bash
python3 "$EXCALI_CODE" \
  --input . \
  --output output/backend.excalidraw \
  --exclude node_modules dist build vendor target .git \
  --max-files 40
```

Emit symbol-rich view:

```bash
python3 "$EXCALI_CODE" \
  --input src \
  --output output/src-symbols.excalidraw \
  --include-symbols \
  --symbol-limit 4 \
  --max-files 24
```

## References

- Scene generation details and flags: `references/scene-format.md`
- Live canvas / MCP notes: `references/live-canvas.md`
