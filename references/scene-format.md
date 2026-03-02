# Scene generation notes

## Output contract

`scripts/code_to_excalidraw.py` writes a JSON file with:

- `type: "excalidraw"`
- `version: 2`
- `source: "https://excalidraw.com"`
- `elements`: rectangles, text, arrows
- `appState`
- `files`

Use `.excalidraw` as the preferred extension. `.json` also works if the user wants a generic JSON artifact.

## Layout strategy

The script uses a deterministic column layout by directory:

- one directory column per group
- file cards stacked vertically
- arrows drawn after node placement

This is intentionally simple. Stable output matters more than perfectly optimal routing.

## Symbol policy

When `--include-symbols` is enabled:

- keep only top-level declarations
- cap visible symbols with `--symbol-limit`
- prefer readable labels over completeness

Do not try to dump full classes or method inventories into the card body.

## When the result is too dense

Reduce complexity in this order:

1. narrow `--input`
2. lower `--max-files`
3. disable `--include-symbols`
4. expand `--exclude`

## Good user prompts

- "Analyze `src/payments` and generate an Excalidraw architecture diagram."
- "Create a file dependency map for this Go service and save it as `.excalidraw`."
- "Diagram the API and service layers only, not the tests or vendor code."
