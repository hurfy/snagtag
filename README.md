# Snagtag

Circle what needs fixing in Blender. Your agent can inspect the same view and reply beside the model.

![In Blender, a reviewer circles a radio knob and asks for orange. The agent changes the knob to match the tuning needle and replies in the same thread.](docs/snagtag.gif)

## Start a review

In **Blender 5.1+**, open **Preferences → Get Extensions → ▾ → Install from Disk** and select
`snagtag.zip`. [Build the ZIP from source](docs/development.md#build-the-extension).

1. Press **N** in the 3D View, open **Snagtag** and choose **Draw**.
2. Draw on the model. Orbit and draw again to add another angle to the same snag.
3. Press **Enter** to open the chat. Describe the fix and press **Enter** to send.

Tell your agent to check Snagtag through [Blender Lab MCP](docs/development.md#agent-access).
Click a badge to return to its viewpoint or right-click to reply. The agent closes the snag.
A reply in **Archive** reopens it.

[Development](docs/development.md) · [Specification](docs/spec.md) · [Glossary](GLOSSARY.md) · [Design decisions](docs/adr/)
