"""The compact, read-only thread shown while hovering a badge."""

from dataclasses import dataclass
from typing import Any

import gpu
from mathutils import Vector

from ..core import Entry, Snag
from .palette import Colour, StatusPalette
from .text import TextWrap
from .ui import Canvas, Theme


@dataclass(frozen=True)
class CardLine:
	"""Text in the preview. Keep the full byline available even when painting a compact caption."""

	text: str
	size: int
	colour: Colour
	gap: float = 0.0
	entry: Entry | None = None

	@property
	def height(self) -> float:
		return self.size * 1.4 + self.gap


class BadgeCard:
	"""A short preview of the latest messages beside a badge."""

	WIDTH = 304.0
	_PADDING = 14.0
	_MOST_LINES = 16

	def __init__(self, snag: Snag, scale: float) -> None:
		self._snag = snag
		self._scale = scale

	def lines(self, width: float = WIDTH) -> list[CardLine]:
		"""Return the heading and newest lines. Stop reading as soon as the preview is full."""

		snag = self._snag
		heading = CardLine(f"{snag.number} {snag.status}", 14, StatusPalette.colour(snag.status))

		if not snag.thread:
			return [heading, CardLine("No messages yet", 12, Theme.MUTED, 8)]

		room = (width - 2 * self._PADDING) * self._scale
		lines: list[CardLine] = []

		for entry in reversed(snag.thread):
			if entry.text.strip():
				wrapped = TextWrap.lines(entry.text.strip(), 12 * self._scale, room)
				lines.extend(
					CardLine(text.strip(), 12, Theme.TEXT)
					for _, text in reversed(wrapped[-self._MOST_LINES :])
					if text.strip()
				)

			ink = Theme.ink(entry.status) if entry.status else Theme.MUTED
			lines.append(CardLine(entry.byline, 11, ink, 9, entry))

			if len(lines) >= self._MOST_LINES:
				return [heading, CardLine("…", 11, Theme.MUTED, 5), *reversed(lines[: self._MOST_LINES - 2])]

		return [heading, *reversed(lines)]

	def paint(self, badge: Vector, radius: float, size: tuple[int, int]) -> None:
		"""Place the preview next to its badge, fitting both dimensions of small regions."""

		s = self._scale
		margin = 8 * s
		width = min(self.WIDTH * s, size[0] - 2 * margin)
		limit = size[1] - 2 * margin

		if width < 180 * s or limit < 80 * s:
			return

		lines = [line for line in self.lines(width / s)[1:] if line.entry is None][-5:]
		height = (50 + sum(line.height for line in lines)) * s

		while lines and height > limit:
			height -= lines.pop(0).height * s

		x = badge.x + radius + margin

		if x + width > size[0] - margin:
			x = max(margin, badge.x - radius - margin - width)

		y = max(margin, min(badge.y - height / 2, size[1] - height - margin))

		before: Any = gpu.state.blend_get()

		try:
			ui = Canvas(s)
			ui.surface(Vector((x, y)), Vector((x + width, y + height)), 11 * s)
			left, top = x + self._PADDING * s, y + height
			inner = width - 2 * self._PADDING * s
			status = self._snag.status
			word = StatusPalette.label(status)
			title = TextWrap.fit(f"#{self._snag.number}", 14 * s, inner - TextWrap.width(word, 11.5 * s) - 38 * s)
			ui.text(title, 14, Theme.TEXT, left, top - 21 * s)
			ui.status(status, word, left + TextWrap.width(title, 14 * s) + 10 * s, top - 21 * s)
			top -= 37 * s

			for line in lines:
				top -= line.height * s
				ui.text(line.text, line.size, line.colour, left, top + 0.7 * line.size * s)
		finally:
			gpu.state.blend_set(before)
