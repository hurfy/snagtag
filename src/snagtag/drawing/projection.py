"""Lines drawn on the screen put onto the scene surfaces under them."""

from collections.abc import Sequence

import bpy
from mathutils import Vector

from ..core import Viewpoint
from ..core.view import Vector2
from ..viewport.geometry import ViewGeometry

type Hit = tuple[Vector, bpy.types.Object]


class SurfaceProjector:
	"""Puts a line of a viewpoint onto the surfaces under it, the way Annotate places its strokes on a surface.

	Points over a surface lie on it. Points off every surface take the depth of their neighbours on one: blended
	between two of them, kept from the nearest at the ends. A line off every surface lies at the depth of the 3D
	cursor. In Local View the ray passes through the objects that are not isolated, as the user does not see them.

	Parameters
	----------
	scene : bpy.types.Scene
		The scene drawn in; its 3D cursor gives the depth of strokes in the air.
	viewpoint : Viewpoint
		The view the pixels belong to.
	"""

	_STEP = 1e-4
	_MOST_HITS = 64

	def __init__(self, scene: bpy.types.Scene, viewpoint: Viewpoint) -> None:
		self._scene = scene
		self._depsgraph = bpy.context.evaluated_depsgraph_get()
		self._geometry = ViewGeometry(viewpoint)
		self._forward = self._geometry.forward
		self._isolated = set(viewpoint.local_view)
		self._cursor = scene.cursor.location.copy()

	def project_line(self, pixels: Sequence[Vector2]) -> list[tuple[Vector, bpy.types.Object | None]]:
		"""Return the scene point of each pixel and the object it lies on, None off every surface."""

		rays = [self._geometry.ray(pixel) for pixel in pixels]
		hits = [self._hit(origin, direction) for origin, direction in rays]
		depths = self._blended([None if hit is None else hit[0].dot(self._forward) for hit in hits])

		return [
			hit if hit is not None else (self._at_depth(origin, direction, depth), None)
			for hit, (origin, direction), depth in zip(hits, rays, depths, strict=True)
		]

	def _hit(self, origin: Vector, direction: Vector) -> Hit | None:
		start = origin

		for _ in range(self._MOST_HITS):
			hit, location, _normal, _index, obj, _matrix = self._scene.ray_cast(self._depsgraph, start, direction)

			if not hit or obj is None:
				return None

			found = obj.original or obj

			if self._seen(found):
				return location, found

			start = location + direction * self._STEP

		return None

	def _seen(self, obj: bpy.types.Object) -> bool:
		return obj.visible_get() and (not self._isolated or obj.name in self._isolated)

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
