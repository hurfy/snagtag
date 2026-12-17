"""Strokes drawn with the GPU into whatever is bound: the viewport or a shot's off-screen buffer."""

import math
from itertools import pairwise
from typing import Any, ClassVar

import gpu
from gpu_extras.batch import batch_for_shader
from mathutils import Matrix, Vector

from .palette import Colour


class SmoothPen:
	"""Smooth lines and discs in pixel coordinates, drawn with Blender's own shaders.

	A line is Blender's polyline with smoothed edges. A disc or a ring is filled polygons inside smooth rims one
	pixel wide, so its edge fades over the same pixel as the edge of a line.

	Parameters
	----------
	size : tuple of int
		Width and height of the target in pixels.
	"""

	_EDGE = 1.0
	_PIXELS_PER_SIDE = 2.0
	_FEWEST_SIDES = 12
	_units: ClassVar[dict[int, list[Vector]]] = {}

	def __init__(self, size: tuple[int, int]) -> None:
		self._size = size
		self._fill = gpu.shader.from_builtin("UNIFORM_COLOR")
		self._line = gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")

	def lines(self, ends: list[Vector], width: float, colour: Colour) -> None:
		"""Draw a line ``width`` pixels wide between every two of ``ends``, flat at both ends."""

		if not ends:
			return

		batch = batch_for_shader(self._line, "LINES", {"pos": [(end.x, end.y, 0.0) for end in ends]})
		self._line.uniform_float("viewportSize", self._size)
		self._line.uniform_float("lineWidth", width)
		self._line.uniform_bool("lineSmooth", True)
		self._line.uniform_float("color", colour)
		batch.draw(self._line)

	def discs(self, discs: list[tuple[Vector, float]], colour: Colour) -> None:
		"""Draw ``discs``, each a centre and a radius in pixels; the edge of each fades across its radius."""

		corners: list[Vector] = []
		rims: list[Vector] = []

		for centre, radius in discs:
			inside = radius - self._EDGE / 2.0

			if inside <= 0.0:
				continue

			sides = max(self._FEWEST_SIDES, math.ceil(math.tau * inside / self._PIXELS_PER_SIDE))
			rim = [centre + unit * inside for unit in self.circle(sides)]

			for first, second in pairwise([*rim, rim[0]]):
				corners += [centre, first, second]
				rims += [first, second]

		self._triangles(corners, colour)
		self.lines(rims, self._EDGE, colour)

	def ring(self, centre: Vector, radii: tuple[float, float], sides: int, colour: Colour, dash: int = 0) -> None:
		"""Draw a ring around ``centre`` between the inner and outer ``radii``, a polygon of ``sides``.

		With ``dash``, the ring is dashes ``dash`` sides long with gaps as long between them.
		"""

		units = self.circle(sides)
		near, far = radii[0] + self._EDGE / 2.0, radii[1] - self._EDGE / 2.0
		corners: list[Vector] = []
		rims: list[Vector] = []

		for side in range(sides):
			if dash and (side // dash) % 2:
				continue

			first, second = units[side], units[(side + 1) % sides]
			inner, outer = (
				(centre + first * near, centre + second * near),
				(centre + first * far, centre + second * far),
			)
			corners += [inner[0], outer[0], outer[1], inner[0], outer[1], inner[1]]
			rims += [*inner, *outer]

			# The ends of a dash fade too
			if dash and side % dash == 0:
				rims += [inner[0], outer[0]]

			if dash and side % dash == dash - 1:
				rims += [inner[1], outer[1]]

		self._triangles(corners, colour)
		self.lines(rims, self._EDGE, colour)

	def box(self, low: Vector, high: Vector, radius: float, colour: Colour) -> None:
		"""Draw a box from its lower left corner ``low`` to its upper right ``high``, corners rounded by ``radius``."""

		bend = min(max(radius, self._EDGE), (high.x - low.x) / 2.0, (high.y - low.y) / 2.0)
		inside = bend - self._EDGE / 2.0

		if inside <= 0.0:
			return

		steps = max(2, math.ceil(math.tau / 4.0 * inside / self._PIXELS_PER_SIDE))
		bends = (
			Vector((high.x - bend, high.y - bend)),
			Vector((low.x + bend, high.y - bend)),
			Vector((low.x + bend, low.y + bend)),
			Vector((high.x - bend, low.y + bend)),
		)
		rim: list[Vector] = []

		# A quarter turn around each corner's middle, counter-clockwise from the upper right corner
		for quarter, middle in enumerate(bends):
			for step in range(steps + 1):
				turn = math.tau / 4.0 * (quarter + step / steps)
				rim.append(middle + Vector((math.cos(turn), math.sin(turn))) * inside)

		middle = (low + high) / 2.0
		corners: list[Vector] = []
		rims: list[Vector] = []

		for first, second in pairwise([*rim, rim[0]]):
			corners += [middle, first, second]
			rims += [first, second]

		self._triangles(corners, colour)
		self.lines(rims, self._EDGE, colour)

	@classmethod
	def circle(cls, sides: int) -> list[Vector]:
		"""Return the corners of a polygon of ``sides`` around the origin, a unit away from it."""

		if sides not in cls._units:
			turns = [math.tau * side / sides for side in range(sides)]
			cls._units[sides] = [Vector((math.cos(turn), math.sin(turn))) for turn in turns]

		return cls._units[sides]

	def _triangles(self, corners: list[Vector], colour: Colour) -> None:
		if corners:
			batch = batch_for_shader(self._fill, "TRIS", {"pos": [(corner.x, corner.y, 0.0) for corner in corners]})
			self._fill.uniform_float("color", colour)
			batch.draw(self._fill)


class StrokePainter:
	"""Draws strokes on top of the scene, never hidden by it, as tape stuck over the view.

	A line is smooth, with round ends; a single point is a dot a little wider than a line.
	"""

	# Points the hand put closer than this to the last one add nothing a pixel shows
	_SAME_PIXEL = 0.25
	# Nor do points this close to the line through the points kept around them
	_STRAIGHT = 0.3
	# A turn that opens a gap this wide at the outer edge of a joint gets a disc to fill it
	_GAP = 0.2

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
		lines: dict[float, list[Vector]] = {}
		discs: list[tuple[Vector, float]] = []

		for points, thickness in strokes:
			pixels = self._simplified(self._on_screen(points, to_clip, size))

			if len(pixels) == 1:
				discs.append((pixels[0], (thickness + 2.0) / 2.0))
			elif pixels:
				lines.setdefault(thickness, []).extend(end for segment in pairwise(pixels) for end in segment)
				discs += [(pixel, thickness / 2.0) for pixel in self._round(pixels, thickness / 2.0)]

		if not lines and not discs:
			return

		width, height = size
		to_pixels = Matrix(((2.0 / width, 0, 0, -1.0), (0, 2.0 / height, 0, -1.0), (0, 0, 1.0, 0), (0, 0, 0, 1.0)))
		pen = SmoothPen(size)

		gpu.state.blend_set("ALPHA")
		gpu.state.depth_test_set("NONE")

		# The stubs miss the context manager of the matrix stacks
		matrices: Any = gpu.matrix

		with matrices.push_pop(), matrices.push_pop_projection():
			gpu.matrix.load_matrix(Matrix.Identity(4))
			gpu.matrix.load_projection_matrix(to_pixels)

			for thickness, ends in lines.items():
				pen.lines(ends, thickness, colour)

			pen.discs(discs, colour)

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

	@classmethod
	def _simplified(cls, pixels: list[Vector]) -> list[Vector]:
		"""Return ``pixels`` without the points that lie on the line through the points kept around them."""

		if len(pixels) < 3:
			return pixels

		kept = {0, len(pixels) - 1}
		spans = [(0, len(pixels) - 1)]

		while spans:
			first, last = spans.pop()
			farthest, reach = 0, cls._STRAIGHT

			for index in range(first + 1, last):
				away = cls._off_segment(pixels[index], pixels[first], pixels[last])

				if away > reach:
					farthest, reach = index, away

			if farthest:
				kept.add(farthest)
				spans += [(first, farthest), (farthest, last)]

		return [pixels[index] for index in sorted(kept)]

	@staticmethod
	def _off_segment(point: Vector, start: Vector, end: Vector) -> float:
		"""Return how far ``point`` is from the segment between ``start`` and ``end``, in pixels."""

		along = end - start

		if along.length_squared == 0.0:
			return (point - start).length

		share = min(1.0, max(0.0, (point - start).dot(along) / along.length_squared))
		return (point - (start + along * share)).length

	@classmethod
	def _round(cls, pixels: list[Vector], radius: float) -> list[Vector]:
		"""Return the ends of a line through ``pixels`` and the turns that open a gap between its segments."""

		# Segments are drawn apart: a turn opens a wedge between them, half a pixel wider than the line for the fade
		turns = [
			at
			for before, at, after in zip(pixels, pixels[1:], pixels[2:], strict=False)
			if (radius + 0.5) * (at - before).angle(after - at, 0.0) > cls._GAP
		]
		return [pixels[0], *turns, pixels[-1]]
