# Live canvas notes

## Default stance

Generate an importable `.excalidraw` file first.
Only attempt live-canvas editing when the host environment already exposes an Excalidraw MCP server or equivalent automation surface.

## Reference implementation

`yctimlin/mcp_excalidraw` is a useful reference implementation:

- it runs a canvas server separately from the MCP server
- it supports scene/resource access and element-level operations
- it exposes tools for create, update, delete, query, grouping, alignment, and batch creation

Repository:

- [https://github.com/yctimlin/mcp_excalidraw](https://github.com/yctimlin/mcp_excalidraw)

## Practical policy

If Excalidraw MCP is available:

1. generate the scene file locally
2. derive the file cards and arrows from that scene
3. send elements in batches when possible
4. keep the file on disk as the canonical artifact

If Excalidraw MCP is not available:

- stop at the `.excalidraw` file
- do not promise direct canvas mutation

## What to verify before using live canvas

- a running Excalidraw canvas endpoint exists
- the MCP server is configured against that canvas
- the environment exposes the relevant MCP tools to the current agent

If any of these are unknown, fall back to file generation.
