"""One snag being drawn: its strokes until it is kept as a snag."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

import bpy
from mathutils import Vector

from ..core import Snag, Stroke, Viewpoint
from ..core.view import Vector2
from ..storage import SnagStore
from ..viewport.geometry import ViewGeometry
from .projection import SurfaceProjector


@dataclass(frozen=True)
class ProjectedStroke:
	"""A stroke put into the scene: world points, the object under each, the width and the view it was drawn from."""

	points: list[Vector]
	objects: list[bpy.types.Object | None]
	thickness: float
	view: int = 0


class SnagDrawing:
	"""Collects the strokes of one snag, from one view or several, and makes the snag from them.

	Parameters
	----------
	scene : bpy.types.Scene
		The scene drawn in; the snag belongs to it.
	"""

	def __init__(self, scene: bpy.types.Scene) -> None:
		self.scene = scene
		self.strokes: list[ProjectedStroke] = []
		self.views: list[Viewpoint] = []
		self._lines: dict[int, list[tuple[list[Vector], float]]] = {}

	def _view_index(self, viewpoint: Viewpoint) -> int | None:
		return next((i for i, own in enumerate(self.views) if own.matches(viewpoint)), None)

	def visible(self, viewpoint: Viewpoint) -> list[tuple[list[Vector], float]]:
		"""Keep the unfinished line batches separate by view, just like stored drawings."""

		view = self._view_index(viewpoint)

		if view is None:
			return []

		if view not in self._lines:
			self._lines[view] = [(stroke.points, stroke.thickness) for stroke in self.strokes if stroke.view == view]

		return self._lines[view]

	def undo_stroke(self) -> None:
		if self.strokes:
			stroke = self.strokes.pop()
			self._lines.pop(stroke.view, None)

	def add_stroke(self, viewpoint: Viewpoint, pixels: Sequence[Vector2], thickness: float = 3.0) -> None:
		"""Put a line drawn on the screen onto the scene as seen from ``viewpoint``; a new view joins the snag's views.

		Parameters
		----------
		viewpoint : Viewpoint
			The view the line was drawn in.
		pixels : sequence of tuple of float
			The line in viewport pixels, from the bottom left corner.
		thickness : float, optional
			Line width in pixels.
		"""

		hits = SurfaceProjector(self.scene, viewpoint).project_line(pixels)

		if not hits:
			return

		view = self._view_index(viewpoint)

		if view is None:
			view = len(self.views)
			self.views.append(viewpoint)

		points, objects = [point for point, _ in hits], [obj for _, obj in hits]
		self.strokes.append(ProjectedStroke(points, objects, thickness, view))
		self._lines.pop(view, None)

	def erase(self, viewpoint: Viewpoint, pixel: Vector2, radius: float) -> None:
		"""Erase the stroke points drawn within ``radius`` pixels of ``pixel``, splitting strokes where they break.

		Only the strokes drawn from ``viewpoint`` are erased: the others are not on the screen. A stroke left with one
		point is dropped with it; a dot drawn as one point stays unless it is erased.
		"""

		geometry = ViewGeometry(viewpoint)
		centre = Vector(pixel)
		view = self._view_index(viewpoint)
		strokes: list[ProjectedStroke] = []

		for stroke in self.strokes:
			if stroke.view != view:
				strokes.append(stroke)
				continue

			kept = [self._out_of_reach(geometry, point, centre, radius) for point in stroke.points]
			strokes += self._pieces(stroke, kept)

		self.strokes = strokes

		if view is not None:
			self._lines.pop(view, None)

	def finish(self) -> Snag:
		"""Make the snag: the objects under the strokes, most covered first, and the first of them as the anchor.

		Views left without strokes by erasing or undo are dropped.
		"""

		covered = Counter(obj for stroke in self.strokes for obj in stroke.objects if obj is not None)
		objects = [obj for obj, _ in covered.most_common()]
		anchor = objects[0] if objects else None
		to_anchor = anchor.matrix_world.inverted() if anchor else None

		used = sorted({stroke.view for stroke in self.strokes})
		renumbered = {view: number for number, view in enumerate(used)}

		strokes = [
			Stroke(
				tuple(self._vector3(to_anchor @ point if to_anchor else point) for point in stroke.points),
				stroke.thickness,
				renumbered[stroke.view],
			)
			for stroke in self.strokes
		]

		views = [self.views[view] for view in used]
		return SnagStore().add(self.scene, objects, views, strokes, anchor)

	@staticmethod
	def _out_of_reach(geometry: ViewGeometry, point: Vector, centre: Vector, radius: float) -> bool:
		drawn = geometry.pixel(point)
		return drawn is None or (Vector(drawn) - centre).length > radius

	@staticmethod
	def _pieces(stroke: ProjectedStroke, kept: list[bool]) -> list[ProjectedStroke]:
		if all(kept):
			return [stroke]

		pieces: list[ProjectedStroke] = []
		start: int | None = None

		for index, keep in enumerate([*kept, False]):
			if keep and start is None:
				start = index

			elif not keep and start is not None:
				if index - start > 1:
					points = stroke.points[start:index]
					pieces.append(ProjectedStroke(points, stroke.objects[start:index], stroke.thickness, stroke.view))

				start = None

		return pieces

	@staticmethod
	def _vector3(point: Vector) -> tuple[float, float, float]:
		return (point.x, point.y, point.z)
