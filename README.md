# Snagtag

A Blender extension for reviewing a scene with an agent: draw snags right in the 3D viewport, the agent reads them
through the official Blender MCP server, fixes the scene and answers in each snag's thread.

- [Specification](docs/spec.md)
- [Glossary](GLOSSARY.md)
- [Decisions](docs/adr/)

## Review a scene

1. In the 3D View, press **N** and open **Snagtag**. Choose **Draw** in Object or Mesh Edit mode.
2. Draw on the scene. Orbit to add another view, Ctrl-drag to erase, or press Ctrl+Z to undo a stroke.
3. Press **Enter** or choose **Finish** to open the chat. Escape discards an unfinished drawing.
4. Type a message and click **Send** or press **Enter**. **Shift+Enter** adds a line. Click in the field or use
   the arrow keys to edit. Escape closes the chat and keeps the draft.

Search by number or message in the sidebar or under **Scene Properties → Snagtag**. Click a row to jump to
the snag. Use **Open Chat** or right-click its badge to reply. The agent closes a snag when the work is done.
To reopen one, choose **Archive** and send a message. The same snag returns to **Active** with its thread intact.
The trash button deletes the selected snag. Press Ctrl+Z to undo.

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
