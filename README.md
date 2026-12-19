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

Circle a misplaced hinge, a missing handle or a texture seam right in the 3D View.
Snagtag saves your strokes, viewpoints and conversation together in the `.blend` file.
Your agent can inspect the same detail from every angle you marked.

![A reviewer circles a radio knob in Blender. The agent turns it orange and replies in the same thread.](docs/snagtag.gif)

## Install

Download `snagtag.zip` from [Releases](https://github.com/hurfy/snagtag/releases) or
[build it from source](docs/development.md#build-the-extension). In Blender, open
**Preferences → Get Extensions → ▾ → Install from Disk** and select the ZIP.

## Review a scene

1. **Draw.** Press <kbd>N</kbd> in the 3D View and choose **Snagtag → Draw**. Orbit and draw again to add another view.
2. **Describe the fix.** Press <kbd>Enter</kbd> to open the chat. Type your message and press <kbd>Enter</kbd> to send.
3. **Ask your agent** to check Snagtag through [Blender Lab MCP](docs/development.md#agent-access).

Click a badge to return to the saved view. Right-click it to reply. Once the agent closes a snag,
a new message in **Archive** reopens it.

## References

[Development](docs/development.md) · [Specification](docs/spec.md) · [Glossary](GLOSSARY.md) · [Design decisions](docs/adr/)
