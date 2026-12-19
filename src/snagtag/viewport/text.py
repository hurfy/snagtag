"""Pixel measurements shared by the chat, badge previews, labels and Properties editor."""

import re
from functools import lru_cache

import blf

type Line = tuple[int, str]


class TextWrap:
	"""Wrap at a word boundary when possible, keeping each line's character offset for the caret."""

	_WORDS = re.compile(r"\s+|\S+\s*")

	@classmethod
	def clear(cls) -> None:
		"""Release measured messages and drafts when closing a file."""

		cls._lines.cache_clear()
		cls.width.cache_clear()

	@classmethod
	def lines(cls, text: str, size: float, room: float) -> list[Line]:
		"""Return a copy so callers can edit their own lines."""

		return list(cls._lines(text, round(size, 2), max(1.0, round(room, 1))))

	@staticmethod
	@lru_cache(maxsize=2048)
	def width(text: str, size: float) -> float:
		"""Measure a string in pixels without relying on the font state left by a draw handler."""

		blf.size(0, size)
		return float(blf.dimensions(0, text)[0])

	@classmethod
	def fit(cls, text: str, size: float, room: float) -> str:
		"""Shorten a single line to fit, reserving room for an ellipsis."""

		if cls.width(text, size) <= room:
			return text

		room -= cls.width("…", size)
		return text[: cls.prefix(text, size, room)].rstrip() + "…" if room >= 0 else ""

	@classmethod
	def prefix(cls, text: str, size: float, room: float, start: int = 0) -> int:
		"""Count fitting characters. Probe short prefixes first, even for a very long pasted URL."""

		low, high = 0, 1

		while start + high <= len(text) and cls.width(text[start : start + high], size) <= room:
			low, high = high, high * 2

		high = min(high, len(text) - start + 1)

		while high - low > 1:
			middle = (low + high) // 2

			if cls.width(text[start : start + middle], size) <= room:
				low = middle
			else:
				high = middle

		return low

	@classmethod
	@lru_cache(maxsize=512)
	def _lines(cls, text: str, size: float, room: float) -> tuple[Line, ...]:
		lines: list[Line] = []
		start = 0

		for paragraph in text.split("\n"):
			first = 0

			for match in cls._WORDS.finditer(paragraph):
				end = match.end()

				# Keep the space between words on the preceding line, without charging it to the next word.
				if cls.width(paragraph[first:end].rstrip(), size) <= room:
					continue

				if first < match.start():
					lines.append((start + first, paragraph[first : match.start()]))
					first = match.start()

					if cls.width(paragraph[first:end].rstrip(), size) <= room:
						continue

				stop = first + len(paragraph[first:end].rstrip())

				while first < stop:
					cut = max(1, cls.prefix(paragraph, size, room, first))

					if first + cut >= stop:
						break

					lines.append((start + first, paragraph[first : first + cut]))
					first += cut

			lines.append((start + first, paragraph[first:]))
			start += len(paragraph) + 1

		return tuple(lines)
