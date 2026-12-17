# The agent uses the official Blender MCP and Snagtag's Python API

The agent reaches snags through the official Blender Lab MCP server: it runs Python with `execute_blender_code` and
calls Snagtag's API (`find`, `get`, `show`, `update`, `help`). Snagtag has no MCP server of its own. The user already
runs the official server for all scene work, a second server just for snags felt odd, and Anthropic's guidance on
code execution with MCP favours code APIs that the agent discovers on demand and whose results it filters in code.

## Considered options

- An own MCP server with narrow tools (`list_snags`, `get_snag`, ...): clearer tool names, no arbitrary Python, but a
  second server to run and configure next to the official one.

## Consequences

- The API is the contract: its names, defaults and error texts are written for an agent reading them cold.
- Everything the agent may do with snags goes through the API; the status rules are enforced there, not trusted to the
  agent's code.
