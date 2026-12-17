# Snagtag

A Blender extension for reviewing a scene with an agent: draw snags right in the 3D viewport, the agent reads them
through the official Blender MCP server, fixes the scene and answers in each snag's thread.

- [Specification](docs/spec.md)
- [Glossary](GLOSSARY.md)
- [Decisions](docs/adr/)

## Development

```
uv sync
uv run ruff check
uv run ruff format --check
uv run mypy src
uv run pytest
```
