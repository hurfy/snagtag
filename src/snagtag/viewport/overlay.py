"""Snags drawn over the viewport while it looks from their viewpoint: strokes and a label with the title."""

from typing import Any, ClassVar

import blf
import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector

from ..core import Snag
from ..storage import SnagStore
from .painter import StrokePainter
from .palette import StatusPalette
from .placement import SnagPlacement
from .reader import ViewpointReader


class SnagOverlay:
	"""Shows each snag in the viewport whose view matches the snag's viewpoint."""

	_LABEL_SIZE = 14
	_LABEL_GAP = 8
	_handlers: ClassVar[list[Any]] = []

	@classmethod
	def register(cls) -> None:
		"""Add the draw handlers to every 3D viewport."""

		overlay = cls()
		space: Any = bpy.types.SpaceView3D
		cls._handlers = [
			space.draw_handler_add(overlay.draw_strokes, (), "WINDOW", "POST_VIEW"),
			space.draw_handler_add(overlay.draw_labels, (), "WINDOW", "POST_PIXEL"),
		]

	@classmethod
	def unregister(cls) -> None:
		"""Remove the draw handlers."""

		space: Any = bpy.types.SpaceView3D

		for handler in cls._handlers:
			space.draw_handler_remove(handler, "WINDOW")

		cls._handlers = []

	def draw_strokes(self) -> None:
		"""Draw the strokes of the matching snags; called by the viewport after the scene."""

		region = bpy.context.region

		if region is None:
			return

		painter = StrokePainter()

		for snag in self._matching():
			painter.paint(
				SnagPlacement(snag).strokes(), StatusPalette.colour(snag.status), (region.width, region.height)
			)

	def draw_labels(self) -> None:
		"""Write the name and title of the matching snags beside their drawing."""

		region = bpy.context.region
		view = bpy.context.region_data

		if region is None or view is None:
			return

		preferences = bpy.context.preferences
		scale = preferences.system.ui_scale if preferences else 1.0
		font = 0
		blf.size(font, self._LABEL_SIZE * scale)
		blf.enable(font, blf.SHADOW)
		blf.shadow(font, 3, 0.0, 0.0, 0.0, 0.8)

		for snag in self._matching():
			corner = self._corner(snag, region, view)

			if corner is not None:
				blf.color(font, *StatusPalette.colour(snag.status))
				blf.position(font, corner.x + self._LABEL_GAP, corner.y + self._LABEL_GAP, 0)
				blf.draw(font, f"{snag.name} {snag.title}".rstrip())

		blf.disable(font, blf.SHADOW)

	@staticmethod
	def _corner(snag: Snag, region: bpy.types.Region, view: bpy.types.RegionView3D) -> Vector | None:
		points = [point for line, _ in SnagPlacement(snag).strokes() for point in line]
		pixels = [location_3d_to_region_2d(region, view, point) for point in points]
		seen = [pixel for pixel in pixels if pixel is not None]

		if not seen:
			return None

		return Vector((max(pixel.x for pixel in seen), max(pixel.y for pixel in seen)))

	@staticmethod
	def _matching() -> list[Snag]:
		space = bpy.context.space_data
		region = bpy.context.region
		view_layer = bpy.context.view_layer
		scene = bpy.context.scene

		if not isinstance(space, bpy.types.SpaceView3D) or region is None or view_layer is None or scene is None:
			return []

		viewpoint = ViewpointReader(space, region).read(view_layer)
		return [snag for snag in SnagStore().snags(scene) if snag.viewpoint and snag.viewpoint.matches(viewpoint)]
