"""Lines drawn on the screen put onto the scene surfaces under them."""

from collections.abc import Sequence

import bpy
from mathutils import Vector

from ..core import Viewpoint
from ..core.view import Vector2
from ..viewport.geometry import ViewGeometry
from ..viewport.surfaces import Hit, SeenSurfaces


class SurfaceProjector:
	"""Puts a line of a viewpoint onto the surfaces under it, the way Annotate places its strokes on a surface.

	Points over a surface lie on it. Points off every surface take the depth of their neighbours on one: blended
	between two of them, kept from the nearest at the ends. A line off every surface lies at the depth of the 3D
	cursor. Rays pass through the objects the user does not see as surfaces, as ``SeenSurfaces`` tells.

	Parameters
	----------
	scene : bpy.types.Scene
		The scene drawn in; its 3D cursor gives the depth of strokes in the air.
	viewpoint : Viewpoint
		The view the pixels belong to.
	"""

	def __init__(self, scene: bpy.types.Scene, viewpoint: Viewpoint) -> None:
		self._surfaces = SeenSurfaces(scene, bpy.context.evaluated_depsgraph_get(), viewpoint.local_view)
		self._geometry = ViewGeometry(viewpoint)
		self._forward = self._geometry.forward
		self._cursor = scene.cursor.location.copy()

	def project_line(self, pixels: Sequence[Vector2]) -> list[tuple[Vector, bpy.types.Object | None]]:
		"""Return the scene point of each pixel and the object it lies on, None off every surface."""

		rays = [self._geometry.ray(pixel) for pixel in pixels]
		hits: list[Hit | None] = [self._surfaces.hit(origin, direction) for origin, direction in rays]
		depths = self._blended([None if hit is None else hit[0].dot(self._forward) for hit in hits])

		return [
			hit if hit is not None else (self._at_depth(origin, direction, depth), None)
			for hit, (origin, direction), depth in zip(hits, rays, depths, strict=True)
		]

	def _blended(self, depths: list[float | None]) -> list[float]:
		"""Fill the missing depths: linearly between known ones, from the nearest at the ends, the cursor's if none."""

		known = [(index, depth) for index, depth in enumerate(depths) if depth is not None]

		if not known:
			return [self._cursor.dot(self._forward)] * len(depths)

		filled = [known[0][1]] * known[0][0]

		for (start, low), (end, high) in zip(known, known[1:], strict=False):
			filled += [low + (high - low) * (index - start) / (end - start) for index in range(start, end)]

		return filled + [known[-1][1]] * (len(depths) - known[-1][0])

	def _at_depth(self, origin: Vector, direction: Vector, depth: float) -> Vector:
		"""The point of the ray as far along the view as ``depth``."""

		return origin + direction * ((depth - origin.dot(self._forward)) / direction.dot(self._forward))
