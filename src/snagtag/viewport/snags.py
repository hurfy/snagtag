"""What a viewport shows of the snags now: their strokes at the viewpoint, badges elsewhere, and where on screen."""

from dataclasses import dataclass
from typing import Any

import blf
import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Vector

from ..core import Snag, SnagSight, Viewpoint
from ..storage import SnagStore
from .cover import CoverMemory
from .placement import SnagPlacement
from .reader import ViewpointReader


@dataclass(frozen=True)
class LabelBox:
	"""Where the label of a snag is written: its lower left corner and size in pixels."""

	x: float
	y: float
	width: float
	height: float

	def holds(self, pixel: Vector) -> bool:
		"""Tell whether ``pixel`` falls on the label."""

		return self.x <= pixel.x <= self.x + self.width and self.y <= pixel.y <= self.y + self.height


class ViewportSnags:
	"""The snags of one viewport and how it shows each of them.

	Parameters
	----------
	context : bpy.types.Context
		A context in a 3D viewport's main region.
	"""

	BADGE_RADIUS = 13.0
	LABEL_SIZE = 14
	_LABEL_GAP = 8.0
	_FONT = 0

	def __init__(self, context: bpy.types.Context) -> None:
		self._region = context.region
		# fake-bpy-module 5.1 types the region data and space as their base classes
		self._view: Any = context.region_data
		self._space: Any = context.space_data
		self._screen = context.screen
		self._scene = context.scene
		self._view_layer = context.view_layer

		preferences = context.preferences
		self.scale = preferences.system.ui_scale if preferences else 1.0
		self._viewpoint: Viewpoint | None = None

	@property
	def ready(self) -> bool:
		"""Tell whether the context is a 3D viewport whose snags are shown: the Snags overlay is on."""

		if not isinstance(self._space, bpy.types.SpaceView3D) or self._region is None or self._view is None:
			return False

		if self._scene is None or self._view_layer is None or not self._space.overlay.show_overlays:
			return False

		return bool(getattr(self._screen, "snagtag_show", True))

	@property
	def region(self) -> bpy.types.Region:
		"""The viewport region."""

		assert self._region is not None
		return self._region

	def viewpoint(self) -> Viewpoint:
		"""Return where the viewport looks from now."""

		if self._viewpoint is None:
			assert self._region is not None and self._view_layer is not None
			self._viewpoint = ViewpointReader(self._space, self._region).read(self._view_layer)

		return self._viewpoint

	def sight(self) -> SnagSight:
		"""Return how this viewport shows a snag now."""

		return SnagSight(self.viewpoint())

	def badge(self, snag: Snag) -> bool:
		"""Tell whether the snag shows as a badge: the sight says so and the scene does not hide its drawing.

		With X-ray every badge shows, as every surface lets the sight through.
		"""

		return self.sight().badge(snag) and not self._covered(snag)

	def badges(self) -> list[tuple[Snag, Vector]]:
		"""Return the snags shown as badges, each with the pixel at the middle of its badge."""

		centres = [(snag, self.centre(snag)) for snag in self.snags() if self.badge(snag)]
		return [(snag, centre) for snag, centre in centres if centre is not None]

	def badge_at(self, pixel: Vector) -> Snag | None:
		"""Return the snag whose badge is under ``pixel``: the nearest one where badges overlap, None off them."""

		radius = self.BADGE_RADIUS * self.scale
		near = [((centre - pixel).length, snag) for snag, centre in self.badges() if (centre - pixel).length < radius]
		return min(near, key=lambda pair: pair[0])[1] if near else None

	def snags(self) -> list[Snag]:
		"""Return the snags of the viewport's scene."""

		assert self._scene is not None
		return SnagStore().shown(self._scene)

	def centre(self, snag: Snag) -> Vector | None:
		"""Return the pixel at the middle of the snag's strokes, None when it is behind the eye."""

		centre = SnagPlacement(snag).centre()
		return None if centre is None else location_3d_to_region_2d(self.region, self._view, centre)

	def label(self, snag: Snag, view: int = 0) -> LabelBox | None:
		"""Return where the label of the snag goes: beside the upper right corner of the strokes of its ``view``."""

		points = [point for line, _ in SnagPlacement(snag).strokes(view) for point in line]
		pixels = [location_3d_to_region_2d(self.region, self._view, point) for point in points]
		seen = [pixel for pixel in pixels if pixel is not None]

		if not seen:
			return None

		self.font()
		width, height = blf.dimensions(self._FONT, snag.headline)
		gap = self._LABEL_GAP * self.scale
		x = max(pixel.x for pixel in seen) + gap
		y = max(pixel.y for pixel in seen) + gap
		return LabelBox(x, y, width, height)

	def _covered(self, snag: Snag) -> bool:
		depsgraph = self._view_layer.depsgraph if self._view_layer else None

		if depsgraph is None or self._scene is None or self._xray:
			return False

		return CoverMemory.covered(self.region, self.viewpoint(), self._scene, depsgraph, snag)

	@property
	def _xray(self) -> bool:
		shading = self._space.shading

		if shading.type == "WIREFRAME":
			return bool(shading.show_xray_wireframe)

		return shading.type == "SOLID" and bool(shading.show_xray)

	def font(self) -> int:
		"""Set the label font size at the interface scale and return the font id."""

		blf.size(self._FONT, self.LABEL_SIZE * self.scale)
		return self._FONT
