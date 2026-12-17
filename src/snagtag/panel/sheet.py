"""One snag laid out to read and answer: under the list in the panel, or beside its badge in the viewport."""

import textwrap
from typing import Any

import bpy
from bpy.props import IntProperty
from mathutils import Vector

from ..core import Author, Snag
from ..result import Result
from ..storage import SnagStore
from ..viewport import SNAGTAG_GGT_badges, ViewportSnags
from .operators import SNAGTAG_OT_set_status
from .rows import SnagRow


class SnagSheet:
	"""The title, thread, answer field and buttons of one snag.

	Parameters
	----------
	width : float
		Room for the sheet in pixels at the interface scale 1: the lines of the thread break to fit it.
	"""

	_CHARACTER = 7.0

	def __init__(self, width: float) -> None:
		self._characters = max(20, int(width / self._CHARACTER) - 4)

	def draw(self, layout: bpy.types.UILayout, panel: Any, item: Any, *, confirm: bool) -> None:
		"""Draw the snag of the list item ``item``, with the answer being written in the panel state ``panel``.

		``confirm`` asks before the snag is deleted.
		"""

		snag = SnagStore().load(item.number)
		row = SnagRow(snag)
		layout.prop(item, "title", text="", icon=row.icon)

		if snag.orphan:
			layout.label(text=f"{snag.anchor} is gone: the snag stays at its last place", icon=row.orphan_icon)

		self._thread(layout.box(), snag)
		message = layout.row(align=True)
		message.prop(panel, "draft", text="", placeholder="Answer")
		message.operator("snagtag.reply", text="", icon="FORWARD").snag = snag.number

		buttons = layout.row(align=True)

		for status in row.choices:
			label, _, icon = SNAGTAG_OT_set_status.BUTTONS[status]
			button = buttons.operator("snagtag.set_status", text=label, icon=icon)
			button.snag, button.status = snag.number, status.value

		button = buttons.operator("snagtag.delete", text="", icon="TRASH")
		button.snag, button.confirm = snag.number, confirm

	def _thread(self, box: bpy.types.UILayout, snag: Snag) -> None:
		if not snag.thread:
			box.label(text="No messages yet")
			return

		column = box.column(align=True)

		for entry in snag.thread:
			column.label(text=entry.byline, icon="USER" if entry.author is Author.USER else "TOOL_SETTINGS")

			for line in textwrap.wrap(entry.text, self._characters):
				column.label(text=f"    {line}")


class SNAGTAG_OT_card(bpy.types.Operator):
	"""Open the snag beside its badge: read its thread, answer it, close it"""

	bl_idname = "snagtag.card"
	bl_label = "Snag"
	bl_options = {"INTERNAL"}  # noqa: RUF012 - fake-bpy-module declares it on instances

	_WIDTH = 320

	snag: IntProperty(  # type: ignore[valid-type]
		name="Snag",
		description="The snag to open; 0 for the one whose badge is under the mouse",
		options={"HIDDEN", "SKIP_SAVE"},
	)

	def invoke(self, context: bpy.types.Context, event: bpy.types.Event) -> Result:
		viewport = ViewportSnags(context)

		if not self.snag and viewport.ready:
			pointed = viewport.badge_at(Vector((event.mouse_region_x, event.mouse_region_y)))
			self.snag = pointed.number if pointed else 0

		# A right click off the badges belongs to the active tool
		if not self.snag:
			return {"CANCELLED", "PASS_THROUGH"}

		if context.region is not None:
			SNAGTAG_GGT_badges.hush(context.region, self.snag)

		# fake-bpy-module 5.1 types the window manager as optional
		manager: Any = context.window_manager
		result: Result = manager.invoke_popup(self, width=self._WIDTH)
		return result

	def draw(self, context: bpy.types.Context) -> None:
		layout = self.layout
		# fake-bpy-module 5.1 does not know the add-on's scene properties
		scene: Any = context.scene

		if layout is None or scene is None:
			return

		item = next((item for item in scene.snagtag.snags if item.number == self.snag), None)

		if item is None:
			layout.label(text="The snag is gone")
			return

		# The list's choice stays: choosing the snag there would turn the view to it
		SnagSheet(self._WIDTH).draw(layout, scene.snagtag_panel, item, confirm=False)

	def execute(self, context: bpy.types.Context) -> Result:
		return {"FINISHED"}


CLASSES = (SNAGTAG_OT_card,)
