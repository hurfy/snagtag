"""The snag being drawn: its strokes wait here, shown in every viewport, until Enter keeps it or Escape drops it."""

from typing import Any, ClassVar

import bpy
from bpy.app.handlers import persistent

from ..core import Status
from ..viewport.painter import StrokePainter
from ..viewport.palette import StatusPalette
from .session import SnagDrawing


class PendingSnag:
	"""The one snag being drawn; strokes go into it between the tool's clicks, outside any modal operator."""

	HINT = (
		"Snag: drag to draw, a click makes a dot · Shift drag: steady line · Ctrl drag: erase · Ctrl+Z: undo a stroke"
		" · Enter: finish and name it · Esc: drop"
	)

	_drawing: ClassVar[SnagDrawing | None] = None
	_handler: ClassVar[Any] = None

	@classmethod
	def drawing(cls, scene: bpy.types.Scene) -> SnagDrawing:
		"""Return the snag being drawn in ``scene``, starting one if there is none or it is in another scene."""

		if cls._drawing is None or cls._drawing.scene != scene:
			cls.drop()
			cls._drawing = SnagDrawing(scene)
			space: Any = bpy.types.SpaceView3D
			cls._handler = space.draw_handler_add(cls._draw, (), "WINDOW", "POST_VIEW")

		return cls._drawing

	@classmethod
	def take(cls) -> SnagDrawing | None:
		"""Hand over the snag being drawn, if it has strokes, and stop drawing it."""

		drawing = cls._drawing
		cls.drop()
		return drawing if drawing is not None and drawing.strokes else None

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
		cls._handler = None

	@classmethod
	def _draw(cls) -> None:
		region = bpy.context.region

		if cls._drawing is None or region is None:
			return

		strokes = [(stroke.points, stroke.thickness) for stroke in cls._drawing.strokes]
		StrokePainter().paint(strokes, StatusPalette.colour(Status.OPEN), (region.width, region.height))


@persistent
def drop_on_load(*_args: object) -> None:
	"""Drop the snag being drawn when another file opens: its objects are gone."""

	PendingSnag.drop()
