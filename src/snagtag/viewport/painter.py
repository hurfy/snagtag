"""Strokes drawn with the GPU into whatever is bound: the viewport or a shot's off-screen buffer."""

import math
from itertools import pairwise
from typing import Any

import gpu
from gpu_extras.batch import batch_for_shader
from mathutils import Matrix, Vector

from .palette import Colour


class StrokeOutline:
	"""The shape of a stroke on screen as triangles: a band along every segment and a disc on every joint and end.

	All of it is filled with one opaque colour, so the overlaps of bands and discs never show:
	the stroke keeps one width however densely the hand put its points.

	Parameters
	----------
	radius : float
		Half the width of the stroke in pixels.
	"""

	_PIXELS_PER_SIDE = 2.0
	_FEWEST_SIDES = 12

	def __init__(self, radius: float) -> None:
		self._radius = radius
		sides = max(self._FEWEST_SIDES, math.ceil(math.tau * radius / self._PIXELS_PER_SIDE))
		self._rim = [
			Vector((math.cos(math.tau * side / sides), math.sin(math.tau * side / sides))) * radius
			for side in range(sides)
		]

	def triangles(self, pixels: list[Vector]) -> list[Vector]:
		"""Return the corners of the triangles that cover a stroke through ``pixels``, three by three."""

		corners: list[Vector] = []

		for centre in pixels:
			for first, second in pairwise([*self._rim, self._rim[0]]):
				corners += [centre, centre + first, centre + second]

		for start, end in pairwise(pixels):
			corners += self._band(start, end)

		return corners

	def _band(self, start: Vector, end: Vector) -> list[Vector]:
		along = end - start

		if along.length == 0.0:
			return []

		across = Vector((-along.y, along.x)).normalized() * self._radius
		return [start + across, end + across, end - across, start + across, end - across, start - across]


class StrokePainter:
	"""Draws strokes on top of the scene, never hidden by it, as tape stuck over the view."""

	# Points the hand put closer than this to the last one add nothing but triangles
	_SAME_PIXEL = 0.25

	def __init__(self) -> None:
		self._shader = gpu.shader.from_builtin("UNIFORM_COLOR")

	def paint(self, strokes: list[tuple[list[Vector], float]], colour: Colour, size: tuple[int, int]) -> None:
		"""Draw ``strokes``, world points with widths in pixels, with the current view and projection matrices.

		Parameters
		----------
		strokes : list of tuple
			Each stroke's world points and width in pixels;
			a single point is drawn as a dot, the joints and ends of a line are round.
		colour : tuple of float
			RGBA.
		size : tuple of int
			Width and height of the target in pixels.
		"""

		to_clip = gpu.matrix.get_projection_matrix() @ gpu.matrix.get_model_view_matrix()
		corners: list[Vector] = []

		for points, thickness in strokes:
			pixels = self._on_screen(points, to_clip, size)

			if len(pixels) == 1:
				corners += StrokeOutline((thickness + 2.0) / 2.0).triangles(pixels)
			elif pixels:
				corners += StrokeOutline(thickness / 2.0).triangles(pixels)

		if not corners:
			return

		width, height = size
		to_pixels = Matrix(((2.0 / width, 0, 0, -1.0), (0, 2.0 / height, 0, -1.0), (0, 0, 1.0, 0), (0, 0, 0, 1.0)))
		batch = batch_for_shader(self._shader, "TRIS", {"pos": [(corner.x, corner.y, 0.0) for corner in corners]})

		gpu.state.blend_set("ALPHA")
		gpu.state.depth_test_set("NONE")

		# The stubs miss the context manager of the matrix stacks
		matrices: Any = gpu.matrix

		with matrices.push_pop(), matrices.push_pop_projection():
			gpu.matrix.load_matrix(Matrix.Identity(4))
			gpu.matrix.load_projection_matrix(to_pixels)
			self._shader.uniform_float("color", colour)
			batch.draw(self._shader)

		gpu.state.blend_set("NONE")

	@classmethod
	def _on_screen(cls, points: list[Vector], to_clip: Matrix, size: tuple[int, int]) -> list[Vector]:
		"""Return the pixels of the ``points`` in front of the eye, without the ones repeating the last pixel."""

		width, height = size
		pixels: list[Vector] = []

		for point in points:
			clip = to_clip @ Vector((point.x, point.y, point.z, 1.0))

			if clip.w <= 0.0:
				continue

			pixel = Vector(((clip.x / clip.w + 1.0) * width / 2.0, (clip.y / clip.w + 1.0) * height / 2.0))

			if not pixels or (pixel - pixels[-1]).length >= cls._SAME_PIXEL:
				pixels.append(pixel)

		return pixels
