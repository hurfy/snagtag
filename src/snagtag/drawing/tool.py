"""The Snag tool of the 3D viewport toolbar, right above Annotate."""

from pathlib import Path
from typing import ClassVar

import bpy


class SnagTool(bpy.types.WorkSpaceTool):
	"""Draw a snag over the surfaces; moving the view keeps it, Enter names it, Escape drops it."""

	bl_space_type = "VIEW_3D"
	bl_context_mode = "OBJECT"
	bl_idname = "snagtag.snag"
	bl_label = "Snag"
	bl_description = (
		"Draw a snag on the surfaces for the agent: the strokes from one view make one snag, kept when the view"
		" moves. Enter names it, Ctrl erases, Esc drops it"
	)
	bl_icon = str(Path(__file__).parent / "icons" / "snag")
	bl_cursor = "PAINT_BRUSH"
	bl_keymap: ClassVar[tuple] = (
		("snagtag.draw", {"type": "LEFTMOUSE", "value": "PRESS", "shift": -1}, None),
		("snagtag.erase", {"type": "LEFTMOUSE", "value": "PRESS", "ctrl": True}, None),
		("snagtag.undo_stroke", {"type": "Z", "value": "PRESS", "ctrl": True}, None),
		("snagtag.finish", {"type": "RET", "value": "PRESS"}, None),
		("snagtag.finish", {"type": "NUMPAD_ENTER", "value": "PRESS"}, None),
		("snagtag.drop", {"type": "ESC", "value": "PRESS"}, None),
	)

	@staticmethod
	def draw_settings(context: bpy.types.Context, layout: bpy.types.UILayout, tool: bpy.types.WorkSpaceTool) -> None:
		props = tool.operator_properties("snagtag.draw")
		layout.prop(props, "thickness")
		layout.prop(props, "smoothing", slider=True)


class SnagEditMeshTool(SnagTool):
	"""The Snag tool in mesh Edit Mode."""

	bl_context_mode = "EDIT_MESH"


TOOLS = (SnagTool, SnagEditMeshTool)
