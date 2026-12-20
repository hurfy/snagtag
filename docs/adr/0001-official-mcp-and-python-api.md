# The agent uses Snagtag's Python API through Blender MCP

The agent uses the same MCP connection for snags and scene edits. Both Blender Lab MCP and MCP for Blender
run Python inside Blender through `execute_blender_code` and return printed output. The agent imports
`snagtag` in that session and calls `find`, `get`, `show`, `update` and `help`.

## Considered options

- A dedicated MCP server could expose narrow tools like `list_snags` and `get_snag` without running arbitrary Python.
  Users would have to configure another server alongside their Blender connection.

## Consequences

- The user can connect either server or both. The agent chooses a connection before Snagtag runs.
  Both connections to the same Blender session share the same threads. Sending a reply through both posts it twice.
- The API is the contract: its names, defaults and error texts are written for an agent reading them cold.
- Everything the agent may do with snags goes through the API; the status rules are enforced there, not trusted to the
  agent's code.
