"""The snag being drawn: its strokes wait here, shown in every viewport, until the view moves, Enter or Escape."""

from typing import Any, ClassVar

import bpy
from bpy.app.handlers import persistent

from ..core import Snag, Status, Viewpoint
from ..core.view import Vector2
from ..viewport import SnagOverlay, ViewpointReader
from ..viewport.painter import StrokePainter
from ..viewport.palette import StatusPalette
from .session import SnagDrawing


class PendingSnag:
	"""The one snag being drawn; strokes from one view go into it between the tool's clicks.

	The snag is kept, untitled, with the view of its first stroke, as soon as that view moves away or a stroke comes
	from another view; Enter keeps it at once and asks its title, Escape drops it.
	"""

	HINT = (
		"Snag: drag to draw, a click makes a dot · Shift drag: steady line · Ctrl drag: erase · Ctrl+Z: undo a stroke"
		" · Enter: keep and name it · Esc: drop · Moving the view keeps it untitled"
	)

	_drawing: ClassVar[SnagDrawing | None] = None
	_viewpoint: ClassVar[Viewpoint | None] = None
	_region: ClassVar[int] = 0
	_handler: ClassVar[Any] = None

	@classmethod
	def add_stroke(
		cls,
		scene: bpy.types.Scene,
		region: int,
		viewpoint: Viewpoint,
		pixels: list[Vector2],
		thickness: float,
	) -> None:
		"""Add a stroke drawn in the viewport ``region``, a region pointer, from ``viewpoint``.

		A snag drawn from another view or in another scene is kept first, and the stroke starts a new one.
		"""

		first = cls._viewpoint

		if cls._drawing is not None and (cls._drawing.scene != scene or first is None or not viewpoint.matches(first)):
			cls.keep()

		if cls._drawing is None:
			cls._drawing = SnagDrawing(scene)
			cls._viewpoint = viewpoint
			cls._region = region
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
		"""Store the snag being drawn, untitled, with the view of its first stroke, as one undo step."""

		drawing, viewpoint = cls._drawing, cls._viewpoint
		cls.drop()

		if drawing is None or viewpoint is None or not drawing.strokes:
			return None

		snag = drawing.finish(viewpoint, "")
		bpy.ops.ed.undo_push(message="Keep Snag")
		return snag

	@classmethod
	def active(cls) -> bool:
		"""Whether a snag is being drawn."""

		return cls._drawing is not None

	@classmethod
	def undo_stroke(cls) -> None:
		"""Take back the last stroke; a snag left without strokes is dropped."""

		if cls._drawing is not None and cls._drawing.strokes:
			cls._drawing.strokes.pop()

		if cls._drawing is not None and not cls._drawing.strokes:
			cls.drop()

	@classmethod
	def drop(cls) -> None:
		"""Forget the snag being drawn."""

		if cls._handler is not None:
			space: Any = bpy.types.SpaceView3D
			space.draw_handler_remove(cls._handler, "WINDOW")

		cls._drawing = None
		cls._viewpoint = None
		cls._region = 0
		cls._handler = None

	@classmethod
	def moved(cls, region: int, viewpoint: Viewpoint) -> bool:
		"""Tell whether the viewport the snag is drawn in, ``region``, now shows ``viewpoint`` instead of its view."""

		return cls._viewpoint is not None and region == cls._region and not viewpoint.matches(cls._viewpoint)

	@classmethod
	def _draw(cls) -> None:
		context = bpy.context
		region = context.region

		if cls._drawing is None or region is None or context.view_layer is None:
			return

		space: Any = context.space_data
		view = ViewpointReader(space, region).read(context.view_layer)

		# A draw handler may not change the file: the timer keeps the snag right after this redraw
		if cls.moved(region.as_pointer(), view):
			if not bpy.app.timers.is_registered(_keep_moved):
				bpy.app.timers.register(_keep_moved)

			return

		strokes = [(stroke.points, stroke.thickness) for stroke in cls._drawing.strokes]
		StrokePainter().paint(strokes, StatusPalette.colour(Status.OPEN), (region.width, region.height))


def _keep_moved() -> None:
	"""Keep the snag whose view moved away and clear the tool's hint in every window."""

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
