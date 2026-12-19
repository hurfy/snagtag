"""The unfinished snag shows its strokes in their original views until Enter, Escape or another tool."""

from typing import Any, ClassVar

import bpy
from bpy.app.handlers import persistent

from ..core import Snag, Status, Viewpoint
from ..core.view import Vector2
from ..viewport import SnagOverlay, ViewportSnags
from ..viewport.painter import StrokePainter
from ..viewport.palette import StatusPalette
from .session import SnagDrawing


class PendingSnag:
	"""The one snag being drawn; strokes go into it between the tool's clicks, from as many views as the user turns to.

	Enter keeps it and opens its chat, Escape drops it; picking another tool keeps it as it is. A stroke in another
	scene keeps it first and starts a new one.
	"""

	TOOL = "snagtag.snag"
	HINT = (
		"Enter  Save & chat     Esc  Discard     Ctrl-drag  Erase     Ctrl+Z  Undo stroke     "
		"Shift-drag  Steady line     Orbit to add another view"
	)

	_drawing: ClassVar[SnagDrawing | None] = None
	_handler: ClassVar[Any] = None
	_painter: ClassVar[StrokePainter | None] = None

	@classmethod
	def add_stroke(cls, scene: bpy.types.Scene, viewpoint: Viewpoint, pixels: list[Vector2], thickness: float) -> None:
		"""Add a stroke drawn from ``viewpoint``; a snag drawn in another scene is kept first."""

		if cls._drawing is not None and cls._drawing.scene != scene:
			cls.keep()

		if cls._drawing is None:
			cls._drawing = SnagDrawing(scene)
			space: Any = bpy.types.SpaceView3D
			cls._handler = space.draw_handler_add(cls._draw, (), "WINDOW", "POST_VIEW")

		cls._drawing.add_stroke(viewpoint, pixels, thickness)

		if not cls._drawing.strokes:
			cls.drop()

	@classmethod
	def erase(cls, viewpoint: Viewpoint, pixel: Vector2, radius: float) -> None:
		"""Erase the strokes within ``radius`` pixels of ``pixel``; a snag left without strokes is dropped."""

		if cls._drawing is not None:
			cls._drawing.erase(viewpoint, pixel, radius)

		if cls._drawing is not None and not cls._drawing.strokes:
			cls.drop()

	@classmethod
	def keep(cls) -> Snag | None:
		"""Store the snag being drawn with all its views, as one undo step."""

		drawing = cls._drawing
		cls.drop()

		if drawing is None or not drawing.strokes:
			return None

		snag = drawing.finish()
		bpy.ops.ed.undo_push(message="Keep Snag")
		return snag

	@classmethod
	def active(cls) -> bool:
		"""Whether a snag is being drawn."""

		return cls._drawing is not None

	@classmethod
	def undo_stroke(cls) -> None:
		"""Take back the last stroke; a snag left without strokes is dropped."""

		if cls._drawing is not None:
			cls._drawing.undo_stroke()

		if cls._drawing is not None and not cls._drawing.strokes:
			cls.drop()

	@classmethod
	def drop(cls) -> None:
		"""Forget the snag being drawn."""

		if cls._handler is not None:
			space: Any = bpy.types.SpaceView3D
			space.draw_handler_remove(cls._handler, "WINDOW")

		cls._drawing = None
		cls._handler = None
		cls._painter = None

	@classmethod
	def _draw(cls) -> None:
		context = bpy.context
		region = context.region

		if cls._drawing is None or region is None or context.scene != cls._drawing.scene:
			return

		# A draw handler may not change the file: the timer keeps the snag right after this redraw
		if cls._left_tool(context):
			if not bpy.app.timers.is_registered(_keep_left):
				bpy.app.timers.register(_keep_left)

			return

		strokes = cls._drawing.visible(ViewportSnags(context).viewpoint())

		if not strokes:
			return

		if cls._painter is None:
			cls._painter = StrokePainter()

		cls._painter.paint(strokes, StatusPalette.colour(Status.OPEN), (region.width, region.height))

	@classmethod
	def _left_tool(cls, context: bpy.types.Context) -> bool:
		"""Tell whether the viewport drawn now has another tool than Snag picked."""

		workspace = context.workspace

		if workspace is None or context.area is None or context.area.type != "VIEW_3D":
			return False

		# fake-bpy-module 5.1 does not type the workspace tools
		tools: Any = workspace.tools
		tool = tools.from_space_view3d_mode(context.mode, create=False)
		return tool is None or tool.idname != cls.TOOL


def _keep_left() -> None:
	"""Keep the snag whose tool was left and clear the tool's hint in every window."""

	manager = bpy.context.window_manager
	# fake-bpy-module 5.1 does not type Windows as a collection
	windows: Any = manager.windows if manager else []

	if not windows:
		PendingSnag.drop()
		return

	for number, window in enumerate(windows):
		with bpy.context.temp_override(window=window):
			if number == 0:
				PendingSnag.keep()

			workspace = bpy.context.workspace

			if workspace is not None:
				workspace.status_text_set(None)

	SnagOverlay.redraw()


@persistent
def drop_on_load(*_args: object) -> None:
	"""Drop the snag being drawn when another file opens: its objects are gone."""

	PendingSnag.drop()
