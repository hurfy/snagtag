"""Delete a snag from the sidebar, Scene Properties or the row context menu."""

from typing import Any

import bpy
from bpy.props import IntProperty

from ..result import Result
from ..storage import SnagStore
from .rows import SnagFilter


class SNAGTAG_OT_delete(bpy.types.Operator):
	"""Delete the snag with its drawing and thread"""

	bl_idname = "snagtag.delete"
	bl_label = "Delete Snag"
	bl_options = {"INTERNAL", "UNDO"}  # noqa: RUF012 - fake-bpy-module declares it on instances

	# The panel's list, as Blender names the row under the mouse
	LIST_ROW = "snagtag_panel.active_index"

	snag: IntProperty(  # type: ignore[valid-type]
		name="Snag",
		description="The snag to delete; 0 for the chosen one, under the mouse in the list",
		options={"HIDDEN", "SKIP_SAVE"},
	)

	def invoke(self, context: bpy.types.Context, event: bpy.types.Event) -> Result:
		if not self.snag:
			self.snag = self.chosen(context)

		# The Delete key over anything but the list belongs to Blender
		if not self.snag:
			return {"PASS_THROUGH"}

		# No question first: Ctrl+Z brings the snag back
		return self.execute(context)

	def execute(self, context: bpy.types.Context) -> Result:
		SnagStore().delete(self.snag)

		# fake-bpy-module 5.1 does not know the add-on's scene properties
		scene: Any = context.scene
		panel = scene.snagtag_panel
		panel.select_visible(scene.snagtag.snags)
		return {"FINISHED"}

	@classmethod
	def chosen(cls, context: bpy.types.Context) -> int:
		"""The number of the snag chosen in the list while the mouse is over the list, else 0."""

		# fake-bpy-module 5.1 knows neither the hovered property nor the add-on's scene properties
		hovered: Any = getattr(context, "property", None)
		scene: Any = context.scene

		if scene is None or not hovered or hovered[0] != scene or hovered[1] != cls.LIST_ROW:
			return 0

		snags = scene.snagtag.snags
		panel = scene.snagtag_panel

		if not 0 <= panel.active_index < len(snags):
			return 0

		item = snags[panel.active_index]
		number: int = item.number
		return number if SnagFilter(panel.filter, panel.query).shows(item) else 0


CLASSES = (SNAGTAG_OT_delete,)
