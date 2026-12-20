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

## Publish a release

Set the version in `src/snagtag/blender_manifest.toml`, `pyproject.toml` and the README badge.
Commit the changes and tag that commit with the same version prefixed by `v`.

```sh
git tag v0.1.0
git push origin v0.1.0
```

The [release workflow](../.github/workflows/release.yml) checks the tag against the Blender manifest
and publishes `snagtag.zip` with generated release notes. The archive contains only tracked files
from `src/snagtag`.

## Agent access

[Blender Lab MCP](https://www.blender.org/lab/mcp-server/) and
[MCP for Blender](https://github.com/ahujasid/mcp-for-blender) both provide `execute_blender_code`.
Run this read-only check through either server. Both return printed output.

```python
import bpy
import snagtag

print(bpy.data.filepath, bpy.context.scene.name)
snagtag.help()
print(snagtag.find())
```

If both servers are connected, check the file and scene before editing. Pick one connection for the review.
After a timeout, read the thread with `print(snagtag.get(1))` using the actual snag number before retrying a reply.
MCP for Blender’s optional [Safe Mode](https://github.com/ahujasid/mcp-for-blender/blob/main/src/blender_mcp/safe_mode.py)
does not allow importing Snagtag.

Save the file before calling `print(snagtag.show(1))`. The agent needs access to the returned PNG path
on the Blender machine to inspect the marked view.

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
