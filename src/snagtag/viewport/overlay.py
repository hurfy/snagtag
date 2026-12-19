"""Snags drawn over the viewport: strokes and a label at their viewpoint, a badge from anywhere else."""

import time
from collections.abc import Callable
from typing import Any, ClassVar

import bpy
import gpu
from mathutils import Vector

from ..core import Fade, Snag
from .badge import BadgePainter
from .palette import StatusPalette
from .placement import SnagPlacement
from .snags import ViewportSnags
from .ui import Canvas, Theme


class SnagOverlay:
	"""Shows each snag in every 3D viewport and fades it between its strokes and its badge."""

	_FADE_SECONDS = 0.25
	_FRAME = 1.0 / 60.0
	_handlers: ClassVar[list[Any]] = []

	def __init__(self) -> None:
		self._fade = Fade(self._FADE_SECONDS)
		self._views: dict[int, int] = {}
		self._fading = False

	@classmethod
	def register(cls) -> None:
		"""Add the draw handlers to every 3D viewport."""

		overlay = cls()
		# fake-bpy-module 5.1 does not declare the draw handler methods of the space classes
		space: Any = bpy.types.SpaceView3D
		cls._handlers = [
			space.draw_handler_add(overlay.draw_strokes, (), "WINDOW", "POST_VIEW"),
			space.draw_handler_add(overlay.draw_labels_and_badges, (), "WINDOW", "POST_PIXEL"),
		]

	@classmethod
	def unregister(cls) -> None:
		"""Remove the draw handlers."""

		# fake-bpy-module 5.1 does not declare the draw handler methods of the space classes
		space: Any = bpy.types.SpaceView3D

		for handler in cls._handlers:
			space.draw_handler_remove(handler, "WINDOW")

		cls._handlers = []

	def draw_strokes(self) -> None:
		"""Draw the strokes of the snags at their viewpoint; called by the viewport after the scene."""

		viewport = ViewportSnags(bpy.context)

		if not viewport.ready or not viewport.snags():
			return

		region = viewport.region
		sight = viewport.sight()

		for snag, opacity in self._opacities(viewport, sight.drawing):
			colour = StatusPalette.faded(StatusPalette.colour(snag.status), opacity)
			placement = SnagPlacement(snag)
			strokes = placement.strokes(self._view(snag, sight.view(snag)))
			placement.painter.paint(strokes, colour, (region.width, region.height))

	def draw_labels_and_badges(self) -> None:
		"""Write the labels of the snags at their viewpoint and draw the badges of the other snags."""

		viewport = ViewportSnags(bpy.context)

		if not viewport.ready or not viewport.snags():
			return

		self._fading = False
		sight = viewport.sight()

		drawings = self._opacities(viewport, sight.drawing)
		visible = self._opacities(viewport, viewport.badge)

		if drawings or visible:
			s = viewport.scale
			before: Any = gpu.state.blend_get()

			try:
				if drawings:
					ui = Canvas(s)

					for snag, opacity in drawings:
						box = viewport.label(snag, self._view(snag, sight.view(snag)))

						if box is None:
							continue

						low = Vector((box.x, box.y))
						high = low + Vector((box.width, box.height))
						ui.box(low, high, 7 * s, StatusPalette.faded(Theme.INPUT, opacity * 0.94))
						ink = StatusPalette.faded(StatusPalette.colour(snag.status), opacity)
						y = box.y + box.height / 2
						ui.box(Vector((box.x + 8 * s, y - 3.5 * s)), Vector((box.x + 15 * s, y + 3.5 * s)), 4 * s, ink)
						ui.text(
							box.text, viewport.LABEL_SIZE, StatusPalette.faded(Theme.TEXT, opacity), box.x + 21 * s, y
						)

				if visible:
					badges = BadgePainter(ViewportSnags.BADGE_RADIUS, s)

					for snag, opacity in visible:
						centre = viewport.centre(snag)

						if centre is not None:
							badges.paint(centre, snag, opacity)
			finally:
				gpu.state.blend_set(before)

		if self._fading and not bpy.app.timers.is_registered(self.redraw):
			bpy.app.timers.register(self.redraw, first_interval=self._FRAME)

	def _view(self, snag: Snag, view: int | None) -> int:
		"""The snag's view whose strokes show: the one the viewport is at, or while it fades out, the last one."""

		if view is not None:
			self._views[snag.number] = view

		return self._views.get(snag.number, 0)

	def _opacities(self, viewport: ViewportSnags, shows: Callable[[Snag], bool]) -> list[tuple[Snag, float]]:
		"""Fade each snag toward what ``shows`` tells; return the visible ones with their opacity.

		Each way of showing a snag, ``SnagSight.drawing`` or ``ViewportSnags.badge``, fades on its own.
		"""

		now = time.monotonic()
		region = viewport.region.as_pointer()
		visible: list[tuple[Snag, float]] = []

		for snag in viewport.snags():
			shown = shows(snag)
			opacity = self._fade.level((region, shows.__name__, snag.number), shown, now)
			self._fading = self._fading or opacity != (1.0 if shown else 0.0)

			if opacity > 0.0:
				visible.append((snag, opacity))

		return visible

	@staticmethod
	def redraw() -> None:
		"""Draw every 3D viewport again while a snag fades."""

		# fake-bpy-module 5.1 types the window manager as optional
		manager: Any = bpy.context.window_manager

		for window in manager.windows if manager else ():
			for area in window.screen.areas:
				if area.type == "VIEW_3D":
					area.tag_redraw()
