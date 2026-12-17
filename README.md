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
blender --background --factory-startup --python tests/blender/run.py
```

`uv run pytest` checks the logic without Blender; the second line runs `tests/blender` inside Blender 5.1 or newer
with pytest from `.venv` (pass pytest arguments after `--`).

During development link `src/snagtag` into Blender's `user_default` extensions repository and enable Snagtag in
Preferences > Add-ons:

```
New-Item -ItemType Junction -Path "$env:APPDATA/Blender Foundation/Blender/5.3/extensions/user_default/snagtag" -Target (Resolve-Path src/snagtag)
```

## Agent access

The agent reaches Blender through the official Blender Lab MCP server and calls the API from
`execute_blender_code`:

```python
import snagtag

snagtag.help()
print(snagtag.find())
```
