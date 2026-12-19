"""Responsive chat geometry, text layout and hit testing, independent of GPU state."""

from bisect import bisect_right
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from typing import ClassVar

from mathutils import Vector

from ..core import Author, ChatDraft, Entry, Snag
from ..viewport.palette import StatusPalette
from ..viewport.text import TextWrap


@dataclass(frozen=True)
class ChatButton:
	"""A button of the chat: its painted bounds are also its clickable area.

	Attributes
	----------
	name : str
		What it does: ``dismiss``, ``previous``, ``next`` or ``send``.
	centre : Vector
		Its middle in region pixels.
	half : Vector
		Half its width and half its height in pixels.
	tip : str
		What it does, shown while the pointer rests on it.
	"""

	name: str
	centre: Vector
	half: Vector
	tip: str

	@property
	def low(self) -> Vector:
		"""Its lower left corner in region pixels."""

		return self.centre - self.half

	@property
	def high(self) -> Vector:
		"""Its upper right corner in region pixels."""

		return self.centre + self.half

	def holds(self, pixel: Vector) -> bool:
		"""Tell whether the region pixel ``pixel`` is on the button."""

		return abs(pixel.x - self.centre.x) <= self.half.x and abs(pixel.y - self.centre.y) <= self.half.y


@dataclass(frozen=True)
class Message:
	"""One bubble and its caption. Offsets run down from the start of the thread."""

	lines: tuple[str, ...]
	caption: str
	mine: bool
	width: float
	height: float


@dataclass(frozen=True)
class Thread:
	"""Measured once per thread and width, shared across scrolling, typing and pointer motion."""

	messages: tuple[Message, ...]
	bottoms: tuple[float, ...]
	height: float

	@staticmethod
	@lru_cache(maxsize=16)
	def layout(entries: tuple[Entry, ...], inner: float, scale: float, today: str) -> "Thread":
		messages = tuple(Thread._measure(entry, inner, scale, today) for entry in entries)
		height = 0.0
		bottoms: list[float] = []

		for message in messages:
			height += message.height + (10 * scale if bottoms else 0)
			bottoms.append(height)

		return Thread(messages, tuple(bottoms), height)

	@staticmethod
	@lru_cache(maxsize=512)
	def _measure(entry: Entry, inner: float, scale: float, today: str) -> Message:
		size = 13.5 * scale
		room = inner * 0.83 - 24 * scale
		text = entry.text.strip()
		lines = tuple(line.rstrip() for _, line in TextWrap.lines(text, size, room)) if text else ()
		width = max((TextWrap.width(line, size) for line in lines), default=0) + 24 * scale
		height = (len(lines) * 19 + 18 if lines else 15) * scale
		caption = ""

		if not lines and entry.status:
			when = entry.caption(today).rpartition(" · ")[2]
			caption = TextWrap.fit(f"{StatusPalette.label(entry.status)}  ·  {when}", 11 * scale, inner)

		return Message(lines, caption, entry.author is Author.USER, width, height)


class ChatLayout:
	"""One region's chat. Every size in the public interface is in region pixels."""

	WIDTH = 360.0
	_SIZE = 13.5
	_LINE = 19.0
	_SIDE = 16.0
	_TIPS: ClassVar[dict[str, str]] = {
		"dismiss": "Close the chat (Esc)",
		"previous": "Previous view",
		"next": "Next view",
	}

	def __init__(
		self,
		snag: Snag,
		draft: ChatDraft,
		scale: float,
		size: tuple[int, int],
		right: float = 0.0,
		view: int | None = None,
		scroll: float = 0.0,
		pointed: Vector | None = None,
		notice: str = "",
		max_height: float | None = None,
	) -> None:
		available = max(1.0, size[0] - right)
		# Keep the requested type size until even the compact header cannot fit.
		self._multi = len(snag.views) > 1
		minimum = 306 if self._multi else 246
		s = self.scale = min(scale, available / minimum, max(1, size[1]) / 240)
		margin = 16 * s
		width = min(self.WIDTH * s, available - 2 * margin)
		self._size, self._snag, self._draft = size, snag, draft
		self.pointed = pointed
		self.left, self.right = available - margin - width + self._SIDE * s, available - margin - self._SIDE * s
		self.inner = self.right - self.left
		self._title = f"#{snag.number}"
		self._status = StatusPalette.label(snag.status)
		self._views = f"{view + 1 if view is not None else '–'} / {len(snag.views)}"
		self._header_layout()

		self._send_width = 79 * s
		self._field_room = self.inner - self._send_width - 24 * s
		self._field_lines = TextWrap.lines(draft.text, self._SIZE * s, self._field_room)
		self._notice = TextWrap.fit(notice, 11.5 * s, self.inner)
		self._history = Thread.layout(tuple(snag.thread), self.inner, s, date.today().isoformat())
		self.content = self._history.height

		# Leave room for a readable slice of the thread even with a long multiline draft.
		fixed = self._header + (13 + (43 if self.content else 0) + (22 if self._notice else 0)) * s
		budget = min(size[1] - 2 * margin, max(size[1] * 0.6, fixed + 104 * s))

		if max_height is not None:
			budget = min(budget, max_height)

		reserve = 48 if self.content else 0
		self._shown = max(1, min(6, len(self._field_lines), int(((budget - fixed) / s - 18 - reserve) / self._LINE)))
		field_height = max(46, self._shown * self._LINE + 18) * s
		room = budget - fixed - field_height
		self.thread = min(self.content, max(1, room))
		self.scroll = max(0.0, min(scroll, self.content - self.thread))

		self.low = Vector((available - margin - width, margin))
		self.high = Vector((available - margin, margin + fixed + field_height + self.thread))
		self._bar_low = self.high.y - self._header
		self._field_low = Vector((self.left - 2 * s, margin + 13 * s))
		self._field_high = Vector((self.right + 2 * s, self._field_low.y + field_height))
		self._thread_low = self._bar_low - 15 * s - self.thread
		self._body_low = self._thread_low - 15 * s
		self._clip_low = self._body_low + s
		self._clip_high = self._bar_low - s
		self.buttons = self._buttons()
		self._first = max(0, self._caret_line() - self._shown + 1)

	def _header_layout(self) -> None:
		s = self.scale
		self._header = (55 if self._snag.thread else 50) * s
		# Keep the number and status. Drop the counter before truncating a ticket number.
		width = self.inner - 30 * s - (58 * s if self._multi else 0)
		badge = TextWrap.width(self._status, 11.5 * s) + 38 * s
		counter = TextWrap.width(self._views, 11.5 * s) + 4 * s

		if not self._multi or TextWrap.width(self._title, 16 * s) + badge + counter > width:
			self._views = ""

		self._view_width = counter if self._views else 3 * s if self._multi else 0
		self._title = TextWrap.fit(self._title, 16 * s, width - badge - self._view_width)
		self._status_x = self.left + TextWrap.width(self._title, 16 * s) + 10 * s

	def _buttons(self) -> list[ChatButton]:
		s = self.scale
		y = self.high.y - self._header / 2

		def button(name: str, x: float) -> ChatButton:
			return ChatButton(name, Vector((x, y)), Vector((12 * s, 13 * s)), self._TIPS[name])

		send = Vector((self._field_high.x - 6 * s - self._send_width / 2, self._field_low.y + 23 * s))
		buttons = [
			button("dismiss", self.right - 8 * s),
			ChatButton("send", send, Vector((self._send_width / 2, 16 * s)), ""),
		]

		if self._multi:
			x = self.right - 43 * s
			buttons.extend([button("previous", x - 24 * s - self._view_width), button("next", x)])

		return buttons

	def holds(self, pixel: Vector) -> bool:
		return self.low.x <= pixel.x <= self.high.x and self.low.y <= pixel.y <= self.high.y

	def button_at(self, pixel: Vector | None) -> ChatButton | None:
		if pixel is None:
			return None

		return next((button for button in self.buttons if button.holds(pixel)), None)

	def _caret_line(self) -> int:
		return bisect_right(self._field_lines, self._draft.caret, key=lambda line: line[0]) - 1

	def _field_y(self, row: int) -> float:
		middle = (self._field_low.y + self._field_high.y) / 2
		return middle + ((self._shown - 1) / 2 - row + self._first) * self._LINE * self.scale

	def _offset(self, row: int, x: float) -> int:
		start, line = self._field_lines[row]
		size = self._SIZE * self.scale
		count = TextWrap.prefix(line, size, x)

		if count < len(line) and x * 2 > TextWrap.width(line[:count], size) + TextWrap.width(line[: count + 1], size):
			count += 1

		# A soft wrap shares its last offset with the next line.
		if row + 1 < len(self._field_lines) and start + count == self._field_lines[row + 1][0]:
			count -= 1

		return start + count

	def caret_at(self, pixel: Vector) -> int | None:
		"""Character offset nearest a click inside the field, excluding the Send button."""

		if (
			not self._field_low.x <= pixel.x <= self._field_high.x
			or not self._field_low.y <= pixel.y <= self._field_high.y
			or self.button_at(pixel)
		):
			return None

		row = round((self._field_y(0) - pixel.y) / (self._LINE * self.scale))
		row = min(self._first + self._shown - 1, max(self._first, row))
		return self._offset(row, pixel.x - self._field_low.x - 12 * self.scale)

	def vertical(self, step: int) -> int:
		"""Preserve the caret's pixel column when moving up or down a wrapped line."""

		row = self._caret_line()

		if not 0 <= row + step < len(self._field_lines):
			return self._draft.caret

		start, line = self._field_lines[row]
		width = TextWrap.width(line[: self._draft.caret - start], self._SIZE * self.scale)
		return self._offset(row + step, width)
