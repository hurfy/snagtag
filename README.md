<p align="center"><img src="https://github.com/user-attachments/assets/b514f4e8-2071-44f3-ab1f-b045e31e8456" alt="snagtag"></p>
<h1 align="center">Snagtag</h1>

<div align="center">
  <img src="https://img.shields.io/badge/Blender-5.1%2B-E87D0D?style=for-the-badge&logo=blender&logoColor=white" alt="Blender 5.1+" />
  <a href="src/snagtag/blender_manifest.toml"><img src="https://img.shields.io/badge/version-0.1.0-blue?style=for-the-badge" alt="Version 0.1.0" /></a>
  <a href="https://www.gnu.org/licenses/gpl-3.0.html"><img src="https://img.shields.io/badge/license-GPL--3.0--or--later-red?style=for-the-badge" alt="GPL-3.0-or-later" /></a>
</div>

<br />

<div align="center">
  📍 Review Blender scenes with your AI agent.
  <br />
  <sub>Built with care by <a href="https://github.com/hurfy">@hurfy</a> &bull; <a href="docs/snagtag.gif">Watch the demo</a></sub>
</div>

## Introduction

Circle a misplaced hinge or a texture seam in the 3D View. Snagtag saves your strokes,
viewpoints and conversation together in the `.blend` file.

> [!IMPORTANT]
> **Agent reviews require [Blender Lab MCP](https://www.blender.org/lab/mcp-server/).**
> You can draw and save snags locally. Your agent uses MCP to inspect your saved views and reply in Blender.

![A reviewer circles a radio knob in Blender. The agent turns it orange and replies in the same thread.](docs/snagtag.gif)

## Setup

1. **Snagtag** — Download `snagtag.zip` from [Releases](https://github.com/hurfy/snagtag/releases) or
   [build it from source](docs/development.md#build-the-extension). In Blender 5.1+, select the ZIP under
   **Preferences → Get Extensions → ▾ → Install from Disk**.
2. **Blender Lab MCP** — Follow the [official setup guide](https://www.blender.org/lab/mcp-server/) to enable
   the MCP add-on in Blender and connect your agent to the server.

## Review a scene

1. **Draw.** Press <kbd>N</kbd> in the 3D View and choose **Snagtag → Draw**. Orbit and draw again to add another view.
2. **Describe the fix.** Press <kbd>Enter</kbd> to open the chat. Type your message and press <kbd>Enter</kbd> to send.
3. **Ask your agent** in its own chat. Sending a message in Blender updates the thread without notifying the agent.

   > Use Blender MCP to check the open file. Import `snagtag`, read `snagtag.help()`, then review each open snag and reply in its thread.

Click a badge to return to the saved view. Right-click it to reply. Once the agent closes a snag,
a new message in **Archive** reopens it.

## References

[Agent access](docs/development.md#agent-access) · [Development](docs/development.md) · [Specification](docs/spec.md) · [Glossary](GLOSSARY.md) · [Design decisions](docs/adr/)
