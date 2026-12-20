<p align="center"><img src="https://github.com/user-attachments/assets/b514f4e8-2071-44f3-ab1f-b045e31e8456" alt="snagtag"></p>

<div align="center">
  <img src="https://img.shields.io/badge/Blender-5.1%2B-E87D0D?style=for-the-badge&logo=blender&logoColor=white" alt="Blender 5.1+" />
  <a href="src/snagtag/blender_manifest.toml"><img src="https://img.shields.io/badge/version-0.1.0-blue?style=for-the-badge" alt="Version 0.1.0" /></a>
  <a href="https://www.gnu.org/licenses/gpl-3.0.html"><img src="https://img.shields.io/badge/license-GPL--3.0--or--later-red?style=for-the-badge" alt="GPL-3.0-or-later" /></a>
</div>

<br />

<div align="center">
  📍 Draw directly in Blender to show your AI agent what to fix.
  <br />
  <sub>Built with care by <a href="https://github.com/hurfy">@hurfy</a> &bull; <a href="docs/snagtag.gif">Watch the demo</a></sub>
</div>

## Introduction

Circle a knob in the 3D Viewport and write “Make it orange.” You can mark the same detail from several angles.
Snagtag saves those views, drawings and comments together as a **snag** in your `.blend` file.

Your agent can inspect each marked view, edit the scene and reply in Blender through
[Blender Lab MCP](https://www.blender.org/lab/mcp-server/) or [MCP for Blender](https://github.com/ahujasid/mcp-for-blender).

> [!IMPORTANT]
> **Send** saves your message in Blender. To start a review, ask your agent in its own chat to check and fix your snags.

![A reviewer holds Ctrl and drags to erase a circle, marks the right knob from two angles, then presses Enter to open the chat. The agent turns the knob orange.](docs/snagtag.gif)

## Setup

1. **Snagtag** — Download `snagtag.zip` from [Releases](https://github.com/hurfy/snagtag/releases) or
   [build it from source](docs/development.md#build-the-extension). In Blender 5.1+, select the ZIP under
   **Preferences → Get Extensions → ▾ → Install from Disk**.
2. **Connect your agent** — Set up [Blender Lab MCP](https://www.blender.org/lab/mcp-server/),
   [MCP for Blender](https://github.com/ahujasid/mcp-for-blender#readme) or both. Give each server a distinct
   name in your MCP client if you use both. Snagtag needs no extra setup.
   MCP for Blender’s optional Safe Mode blocks `import snagtag`.

## Review a scene

1. **Draw.** Select **Snag** in the toolbar or **Snagtag → Draw** in the sidebar (<kbd>N</kbd>).
   Circle a detail. Hold <kbd>Ctrl</kbd> and drag to erase. Orbit and draw again to add another view.
2. **Describe the fix.** Press <kbd>Enter</kbd> to open the chat. Type your message and click **Send** or press <kbd>Enter</kbd> again.
3. **Ask your agent to fix the snags.** Paste this prompt into your agent’s chat.

   > Choose a Blender MCP connection to the current scene. Import `snagtag` and run `snagtag.help()`.
   > Check each open snag’s saved views and messages, fix the issue in Blender, then reply in the thread and close the snag.

Click a badge to return to the saved view. Right-click it to reply. Once the agent closes a snag,
a new message in **Archive** reopens it.

## References

[Agent access](docs/development.md#agent-access) · [Development](docs/development.md) · [Specification](docs/spec.md) · [Glossary](GLOSSARY.md) · [Design decisions](docs/adr/)
