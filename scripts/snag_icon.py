"""Writes the Snag tool icon: a speech bubble with an exclamation mark, in the colours of Blender's toolbar icons.

Run ``py -3 scripts/snag_icon.py``; it rewrites ``src/snagtag/drawing/icons/snag.dat``. The file is Blender's
triangle icon format: ``VCO`` and a zero byte, width and height 255, an offset of 0, 0, then the corners of every
triangle as x, y bytes from the bottom left and one RGBA colour for each corner.
"""

import math
import struct
from pathlib import Path

type Point = tuple[float, float]
type Colour = tuple[int, int, int, int]

GREY: Colour = (229, 229, 229, 255)
ACCENT: Colour = (117, 255, 175, 255)
TARGET = Path(__file__).parent.parent / "src" / "snagtag" / "drawing" / "icons" / "snag.dat"


class TriangleIcon:
	"""Collects coloured triangles and writes them as a Blender toolbar icon."""

	def __init__(self) -> None:
		self._triangles: list[tuple[Point, Point, Point, Colour]] = []

	def band(self, inner: list[Point], outer: list[Point], colour: Colour) -> None:
		"""Fill the strip between two matching point rows."""

		for index in range(len(inner) - 1):
			a, b, c, d = inner[index], outer[index], outer[index + 1], inner[index + 1]
			self._triangles += [(a, b, c, colour), (a, c, d, colour)]

	def fan(self, centre: Point, rim: list[Point], colour: Colour) -> None:
		"""Fill a convex shape from ``centre`` to each pair of neighbouring rim points."""

		for index in range(len(rim) - 1):
			self._triangles.append((centre, rim[index], rim[index + 1], colour))

	def write(self, path: Path) -> None:
		"""Write the icon file."""

		corners = bytearray()
		colours = bytearray()

		for first, second, third, colour in self._triangles:
			for x, y in (first, second, third):
				corners += bytes((self._byte(x), self._byte(y)))
				colours += bytes(colour)

		path.parent.mkdir(parents=True, exist_ok=True)
		path.write_bytes(b"VCO\x00" + struct.pack("<4B", 255, 255, 0, 0) + bytes(corners) + bytes(colours))

	@staticmethod
	def _byte(value: float) -> int:
		return max(0, min(255, round(value)))


class SnagIcon:
	"""A speech bubble with an exclamation mark: a remark about something wrong."""

	LEFT, RIGHT, BOTTOM, TOP = 24.0, 232.0, 68.0, 234.0
	CORNER = 46.0
	WIDTH = 20.0
	TAIL: tuple[Point, Point, Point] = ((62.0, 80.0), (112.0, 80.0), (40.0, 20.0))
	CORNER_STEPS = 12

	def draw(self, icon: TriangleIcon) -> None:
		"""Add the bubble, its tail and the mark."""

		outer = self._rounded(self.CORNER, 0.0)
		inner = self._rounded(self.CORNER - self.WIDTH, self.WIDTH)
		icon.band(inner, outer, GREY)

		first, second, tip = self.TAIL
		icon.fan(tip, [first, second], GREY)

		self._mark(icon)

	def _rounded(self, radius: float, inset: float) -> list[Point]:
		"""The outline of the bubble, ``inset`` inwards, as a closed row of points."""

		left, right = self.LEFT + inset, self.RIGHT - inset
		bottom, top = self.BOTTOM + inset, self.TOP - inset
		corners = [
			((right - radius, top - radius), 0.0),
			((left + radius, top - radius), 90.0),
			((left + radius, bottom + radius), 180.0),
			((right - radius, bottom + radius), 270.0),
		]
		points = [
			self._around(centre, radius, start + 90.0 * step / self.CORNER_STEPS)
			for centre, start in corners
			for step in range(self.CORNER_STEPS + 1)
		]
		return [*points, points[0]]

	def _mark(self, icon: TriangleIcon) -> None:
		# A bar narrowing downwards and a round dot under it
		middle = (self.LEFT + self.RIGHT) / 2
		top, bottom = 202.0, 128.0
		bar = [(middle - 17.0, top), (middle - 11.0, bottom), (middle + 11.0, bottom), (middle + 17.0, top)]
		icon.fan((middle, (top + bottom) / 2), [*bar, bar[0]], ACCENT)

		dot = (middle, 103.0)
		icon.fan(dot, [self._around(dot, 14.0, 360.0 * step / 32) for step in range(33)], ACCENT)

	@staticmethod
	def _around(centre: Point, radius: float, degrees: float) -> Point:
		angle = math.radians(degrees)
		return (centre[0] + radius * math.cos(angle), centre[1] + radius * math.sin(angle))


if __name__ == "__main__":
	icon = TriangleIcon()
	SnagIcon().draw(icon)
	icon.write(TARGET)
	print(f"wrote {TARGET}")
