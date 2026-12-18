"""The card beside a badge while the pointer rests on it: the snag's thread, to read."""

from dataclasses import dataclass

import blf
import gpu
from mathutils import Vector

from ..core import Snag
from .painter import SmoothPen
from .palette import Colour, StatusPalette


@dataclass(frozen=True)
class CardLine:
	"""One line of a card.

	Attributes
	----------
	text : str
		What the line says.
	size : int
		Font size at the interface scale 1.
	colour : tuple of float
		RGBA.
	gap : float
		Space above the line in pixels at the interface scale 1, apart from the line's own height.
	"""

	text: str
	size: int
	colour: Colour
	gap: float = 0.0


class BadgeCard:
	"""The thread of a snag on a dark card beside its badge, in pixel coordinates.

	Parameters
	----------
	snag : Snag
		The snag the card tells about.
	scale : float
		Interface scale: the card and its text grow with it.
	"""

	WIDTH = 280.0
	_FONT = 0
	_PADDING = 8.0
	_GAP = 6.0
	_MARGIN = 4.0
	_ROUND = 5.0
	_LEADING = 1.4
	_MOST_LINES = 16
	_TITLE_SIZE = 12
	_TEXT_SIZE = 11
	_FILL: Colour = (0.1, 0.1, 0.1, 1.0)
	_BORDER: Colour = (0.28, 0.28, 0.28, 1.0)
	_TEXT: Colour = (0.92, 0.92, 0.92, 1.0)
	_DIM: Colour = (0.62, 0.62, 0.62, 1.0)
	_LEFT_OUT = "…"

	def __init__(self, snag: Snag, scale: float) -> None:
		self._snag = snag
		self._scale = scale

	def lines(self) -> list[CardLine]:
		"""Return what the card says: the number and status in the status colour, then each entry's byline and message.

		Lines are broken to fit the card. A thread too long for the card keeps its latest lines after a line that
		says the earlier ones are left out.
		"""

		colour = StatusPalette.colour(self._snag.status)
		headline = [
			CardLine(text, self._TITLE_SIZE, colour)
			for text in self._wrap(f"{self._snag.number} {self._snag.status}", self._TITLE_SIZE)
		]
		thread: list[CardLine] = []

		for entry in self._snag.thread:
			thread.append(CardLine(entry.byline, self._TEXT_SIZE, self._DIM, self._GAP))
			thread += [CardLine(text, self._TEXT_SIZE, self._TEXT) for text in self._wrap(entry.text, self._TEXT_SIZE)]

		if not thread:
			thread = [CardLine("No messages yet", self._TEXT_SIZE, self._DIM, self._GAP)]

		room = max(2, self._MOST_LINES - len(headline))

		if len(thread) > room:
			thread = [CardLine(self._LEFT_OUT, self._TEXT_SIZE, self._DIM, self._GAP), *thread[1 - room :]]

		return headline + thread

	def paint(self, badge: Vector, radius: float, size: tuple[int, int]) -> None:
		"""Draw the card beside the badge with its middle at the pixel ``badge``, ``radius`` pixels wide.

		The card goes right of the badge, or left of it when the viewport has no room on the right, and stays inside
		the viewport of ``size`` pixels.
		"""

		lines = self.lines()
		scale = self._scale
		padding, gap, margin = self._PADDING * scale, self._GAP * scale, self._MARGIN * scale
		heights = [(line.size * self._LEADING + line.gap) * scale for line in lines]
		width = min(self.WIDTH * scale, max(self._width(line) for line in lines) + 2.0 * padding)
		height = sum(heights) + 2.0 * padding
		region_width, region_height = size

		x = badge.x + radius + gap

		if x + width > region_width - margin:
			x = badge.x - radius - gap - width

		x = max(margin, min(x, region_width - margin - width))
		y = max(margin, min(badge.y - height / 2.0, region_height - margin - height))
		low, high = Vector((x, y)), Vector((x + width, y + height))
		edge = Vector((scale, scale))

		pen = SmoothPen(size)
		gpu.state.blend_set("ALPHA")
		pen.box(low, high, self._ROUND * scale, self._BORDER)
		pen.box(low + edge, high - edge, (self._ROUND - 1.0) * scale, self._FILL)
		gpu.state.blend_set("NONE")

		blf.disable(self._FONT, blf.SHADOW)
		top = high.y - padding

		for line, line_height in zip(lines, heights, strict=True):
			top -= line_height
			text_size = line.size * scale
			# The letters sit in the middle of the line's height, their tails below the baseline
			baseline = top + (line.size * self._LEADING * scale - text_size) / 2.0 + 0.25 * text_size
			blf.size(self._FONT, text_size)
			blf.color(self._FONT, *line.colour)
			blf.position(self._FONT, round(x + padding), round(baseline), 0)
			blf.draw(self._FONT, line.text)

	def _width(self, line: CardLine) -> float:
		blf.size(self._FONT, line.size * self._scale)
		return float(blf.dimensions(self._FONT, line.text)[0])

	def _wrap(self, text: str, size: int) -> list[str]:
		"""Break ``text`` into lines that fit the card, between words where it can; blank lines go."""

		blf.size(self._FONT, size * self._scale)
		room = (self.WIDTH - 2.0 * self._PADDING) * self._scale
		lines: list[str] = []

		for paragraph in text.splitlines():
			line = ""

			for word in paragraph.split():
				longer = f"{line} {word}" if line else word

				if self._fits(longer, room):
					line = longer
					continue

				if line:
					lines.append(line)

				line = word

				# A word wider than the card breaks where it reaches the edge
				while not self._fits(line, room) and len(line) > 1:
					cut = len(line) - 1

					while cut > 1 and not self._fits(line[:cut], room):
						cut -= 1

					lines.append(line[:cut])
					line = line[cut:]

			if line:
				lines.append(line)

		return lines

	def _fits(self, text: str, room: float) -> bool:
		return bool(blf.dimensions(self._FONT, text)[0] <= room)
