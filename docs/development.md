# Developing Snagtag

## Build the extension

Run these commands from the repository root with Blender 5.1 or later on your PATH.

```sh
blender --background --factory-startup --command extension build --source-dir src/snagtag --output-filepath snagtag.zip
blender --background --factory-startup --command extension validate snagtag.zip
```

For local development on Windows you can link the source directory into Blender's extension repository.
Set the version to match your installation, then enable Snagtag in **Preferences → Add-ons**.

```powershell
$version = "5.3"
$repo = "$env:APPDATA/Blender Foundation/Blender/$version/extensions/user_default"
New-Item -ItemType Junction -Path "$repo/snagtag" -Target (Resolve-Path src/snagtag)
```

## Agent access

Connect the agent to Blender Lab MCP. Ask it to run the following Python in the open file through
`execute_blender_code` when you have snags ready for review.

```python
import snagtag

snagtag.help()
print(snagtag.find())
```

Sending a message updates the thread in the scene. The agent reads it on request.
See the [specification](spec.md) for status changes, saved views and the Python API.

## Run the checks

Use Python 3.13 or later and `uv`. The core tests run in Python. The Blender suite uses pytest from the
project's Windows virtual environment. Pass individual test names or filters after `--`.

```sh
uv sync
uv run ruff check
uv run ruff format --check
uv run mypy src
uv run pytest
blender --background --factory-startup --python-exit-code 1 --python tests/blender/run.py
```
