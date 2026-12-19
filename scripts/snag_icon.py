"""Build the monochrome location marker used by the Snag tool.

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
	"""An outlined location marker with a solid centre, sized for Blender's tool column."""

	CENTRE = (128.0, 149.0)

	def draw(self, icon: TriangleIcon) -> None:
		outer = self._outline(78, 45, 11)
		inner = self._outline(60, 59, 2)
		icon.band(inner, outer, GREY)
		dot = [self._around(self.CENTRE, 25, 360 * step / 32) for step in range(33)]
		icon.fan(self.CENTRE, dot, GREY)

	def _outline(self, radius: float, base: float, tip: float) -> list[Point]:
		crown = [self._around(self.CENTRE, radius, -40 + 260 * i / 48) for i in range(49)]
		end = [self._around((128, base), tip, 220 + 100 * i / 8) for i in range(9)]
		return [*crown, *end, crown[0]]

	@staticmethod
	def _around(centre: Point, radius: float, degrees: float) -> Point:
		angle = math.radians(degrees)
		return (centre[0] + radius * math.cos(angle), centre[1] + radius * math.sin(angle))


if __name__ == "__main__":
	icon = TriangleIcon()
	SnagIcon().draw(icon)
	icon.write(TARGET)
	print(f"wrote {TARGET}")
