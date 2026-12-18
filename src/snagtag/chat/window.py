"""The chat of a snag drawn over the viewport: its thread as message bubbles above a field to write in."""

import re
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from typing import ClassVar

import blf
import gpu
from mathutils import Vector

from ..core import Author, ChatDraft, Entry, Snag, Status
from ..panel.rows import SnagRow
from ..viewport.painter import SmoothPen
from ..viewport.palette import Colour, StatusPalette

type Line = tuple[int, str]


@dataclass(frozen=True)
class ChatButton:
	"""A button of the chat: an icon in the top bar or the send button beside the field.

	Attributes
	----------
	name : str
		What it does: ``close``, ``reopen``, ``delete``, ``dismiss``, ``previous``, ``next`` or ``send``.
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
class _Message:
	"""One thread entry laid out: the bubble's lines and the line of a status change under it."""

	lines: tuple[str, ...]
	mine: bool
	note: str
	width: float
	height: float


class TextWrap:
	"""Breaks text into lines that fit a width at a font size, between words where it can.

	Each line keeps the place of its first letter in the text, so the caret of a draft finds its line.
	"""

	_FONT = 0
	_WORDS = re.compile(r"\s*\S+\s*|\s+")

	@classmethod
	def lines(cls, text: str, size: float, room: float) -> list[Line]:
		"""Return the lines of ``text`` with the place of each line's first letter; an empty text is one line."""

		return list(cls._lines(text, round(size, 2), round(room, 1)))

	@classmethod
	def width(cls, text: str, size: float) -> float:
		"""Return the width of ``text`` in pixels at font size ``size``."""

		blf.size(cls._FONT, size)
		return float(blf.dimensions(cls._FONT, text)[0])

	@classmethod
	@lru_cache(maxsize=512)
	def _lines(cls, text: str, size: float, room: float) -> tuple[Line, ...]:
		lines: list[Line] = []
		start = 0

		for paragraph in text.split("\n"):
			lines += cls._paragraph(paragraph, start, size, room)
			start += len(paragraph) + 1

		return tuple(lines)

	@classmethod
	def _paragraph(cls, paragraph: str, start: int, size: float, room: float) -> list[Line]:
		lines: list[Line] = []
		line, line_start = "", start

		for match in cls._WORDS.finditer(paragraph):
			word, place = match.group(), start + match.start()

			if cls.width(line + word.rstrip(), size) <= room:
				line += word
				continue

			if line:
				lines.append((line_start, line))

			line, line_start = word, place

			# A word wider than the room breaks where it reaches the edge
			while cls.width(line.rstrip(), size) > room and len(line) > 1:
				cut = len(line) - 1

				while cut > 1 and cls.width(line[:cut], size) > room:
					cut -= 1

				lines.append((line_start, line[:cut]))
				line, line_start = line[cut:], line_start + cut

		lines.append((line_start, line))
		return lines


class ChatWindow:
	"""The chat of one snag in a viewport region, in region pixels: laid out on creation, then painted.

	A dark rounded window in the lower right corner, in three parts: a top bar with the snag's number, a pill with its
	status, its views and its buttons; the thread as bubbles (the user's on the right, the agent's on the left); and
	a bottom bar with the field the draft is typed in and the button that sends it.

	Parameters
	----------
	snag : Snag
		The snag the chat is about.
	draft : ChatDraft
		The message being written.
	scale : float
		Interface scale: the window and its text grow with it.
	size : tuple of int
		Width and height of the region.
	right : float
		Pixels on the right of the region that the sidebar covers.
	view : int or None
		The snag's view the viewport shows now, from 0; None when it shows none of them.
	scroll : float
		How far the thread is scrolled back from its newest message, in pixels.
	pointed : Vector or None
		The pointer in region pixels; the button under it lights up and shows its tip.
	notice : str
		A word to the user above the field, such as what a button needs first.
	"""

	WIDTH = 360.0
	_MARGIN = 16.0
	_ROUND = 14.0
	_SIDE = 16.0
	_BAR = 52.0
	_BUTTON = 12.0
	_BUTTON_GAP = 4.0
	_ICON = 8.0
	_TITLE_SIZE = 15.0
	_PILL_SIZE = 11.0
	_PILL_HEIGHT = 20.0
	_PILL_SIDE = 8.0
	_DOT = 3.0
	_THREAD_PAD = 14.0
	_GAP = 10.0
	_BUBBLE_X = 12.0
	_BUBBLE_Y = 9.0
	_BUBBLE_ROUND = 10.0
	_BUBBLE_SHARE = 0.8
	_TEXT_SIZE = 13.0
	_NOTE_SIZE = 10.5
	_LEADING = 1.45
	_FOOT_PAD = 12.0
	_FIELD_X = 12.0
	_FIELD_ROUND = 10.0
	_FIELD_LINES = 6
	_SEND_HEIGHT = 30.0
	_SEND_SIDE = 12.0
	_SEND_INSET = 6.0
	_SEND_ICON = 6.0
	_EMPTY_THREAD = 48.0
	_THREAD_SHARE = 0.6
	_FONT = 0
	# Blender's dark theme: the grey of its headers and fields, its selection blue
	_BAR_FILL: Colour = (0.16, 0.16, 0.16, 0.98)
	_BODY_FILL: Colour = (0.12, 0.12, 0.12, 0.98)
	_EDGE: Colour = (0.26, 0.26, 0.26, 1.0)
	_RULE: Colour = (0.22, 0.22, 0.22, 1.0)
	_FIELD: Colour = (0.09, 0.09, 0.09, 1.0)
	_FIELD_EDGE: Colour = (0.3, 0.3, 0.3, 1.0)
	_MINE: Colour = (0.28, 0.45, 0.7, 1.0)
	_THEIRS: Colour = (0.22, 0.22, 0.22, 1.0)
	_SEND: Colour = (0.28, 0.45, 0.7, 1.0)
	_SEND_LIT: Colour = (0.36, 0.54, 0.8, 1.0)
	_TEXT: Colour = (0.9, 0.9, 0.9, 1.0)
	_WHITE: Colour = (1.0, 1.0, 1.0, 1.0)
	_DIM: Colour = (0.6, 0.6, 0.6, 1.0)
	_LIT: Colour = (0.25, 0.25, 0.25, 1.0)
	_CARET: Colour = (0.45, 0.65, 1.0, 1.0)
	_TIP_FILL: Colour = (0.08, 0.08, 0.08, 0.95)
	_NOTICE: Colour = (1.0, 0.62, 0.25, 1.0)
	_PLACEHOLDER = "Write a reply…"
	_SEND_WORD = "Send"
	_EMPTY = "Say what is wrong: the first message is what the snag is about"
	_STATUS_WORDS: ClassVar[dict[Status, str]] = {
		Status.OPEN: "Open",
		Status.WIP: "In work",
		Status.QUESTION: "Question",
		Status.WAITING: "Waiting",
		Status.CLOSED: "Closed",
	}
	_TIPS: ClassVar[dict[str, str]] = {
		"close": "Close the snag",
		"reopen": "Return to open",
		"delete": "Delete the snag",
		"dismiss": "Close the chat (Esc)",
		"previous": "Previous view",
		"next": "Next view",
		"send": "Send (Enter)",
	}
	# Icons as line ends in a square from -1 to 1
	_ICONS: ClassVar[dict[str, tuple[tuple[float, float], ...]]] = {
		"close": ((-0.42, 0.02), (-0.1, -0.32), (-0.1, -0.32), (0.45, 0.3)),
		"delete": (
			(-0.85, 0.6),
			(0.85, 0.6),
			(-0.3, 0.6),
			(-0.3, 0.9),
			(-0.3, 0.9),
			(0.3, 0.9),
			(0.3, 0.9),
			(0.3, 0.6),
			(-0.6, 0.6),
			(-0.5, -0.9),
			(-0.5, -0.9),
			(0.5, -0.9),
			(0.5, -0.9),
			(0.6, 0.6),
		),
		"dismiss": ((-0.7, -0.7), (0.7, 0.7), (-0.7, 0.7), (0.7, -0.7)),
		"previous": ((0.3, 0.75), (-0.35, 0.0), (-0.35, 0.0), (0.3, -0.75)),
		"next": ((-0.3, 0.75), (0.35, 0.0), (0.35, 0.0), (-0.3, -0.75)),
		"reopen": (
			(0.7, 0.35),
			(0.35, 0.75),
			(0.35, 0.75),
			(-0.2, 0.8),
			(-0.2, 0.8),
			(-0.7, 0.4),
			(-0.7, 0.4),
			(-0.8, -0.15),
			(-0.8, -0.15),
			(-0.5, -0.65),
			(-0.5, -0.65),
			(0.05, -0.85),
			(0.05, -0.85),
			(0.55, -0.6),
			(0.7, 0.35),
			(0.75, -0.15),
			(0.7, 0.35),
			(0.2, 0.25),
		),
		"send": (
			(-0.9, 0.85),
			(0.95, 0.0),
			(0.95, 0.0),
			(-0.9, -0.85),
			(-0.9, -0.85),
			(-0.5, 0.0),
			(-0.5, 0.0),
			(-0.9, 0.85),
			(-0.5, 0.0),
			(0.3, 0.0),
		),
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
	) -> None:
		self._snag, self._draft, self._scale, self._size = snag, draft, scale, size
		self._view, self._pointed, self._notice = view, pointed, notice

		margin, side = self._MARGIN * scale, self._SIDE * scale
		width = max(200.0 * scale, min(self.WIDTH * scale, size[0] - right - 2.0 * margin))
		self._inner = width - 2.0 * side

		self._messages = [self._message(entry) for entry in snag.thread]
		self._field_lines = TextWrap.lines(draft.text, self._TEXT_SIZE * scale, self._field_room)
		gaps = self._GAP * scale * max(0, len(self._messages) - 1)
		self.content = sum(message.height for message in self._messages) + gaps

		chrome = self._BAR * scale + self._footer + 2.0 * self._THREAD_PAD * scale
		most = max(self._EMPTY_THREAD * scale, size[1] * self._THREAD_SHARE - chrome)
		self.thread = min(most, max(self.content, self._EMPTY_THREAD * scale))
		self.scroll = max(0.0, min(scroll, self.content - self.thread))

		high_x = size[0] - right - margin
		self.low = Vector((high_x - width, margin))
		self.high = Vector((high_x, margin + chrome + self.thread))
		self.buttons = self._buttons()

	def holds(self, pixel: Vector) -> bool:
		"""Tell whether the region pixel ``pixel`` is inside the window."""

		return self.low.x <= pixel.x <= self.high.x and self.low.y <= pixel.y <= self.high.y

	def button_at(self, pixel: Vector) -> ChatButton | None:
		"""Return the button under the region pixel ``pixel``, if any."""

		return next((button for button in self.buttons if button.holds(pixel)), None)

	def paint(self) -> None:
		"""Draw the window into the bound region."""

		scale = self._scale
		pen = SmoothPen(self._size)
		edge = Vector((scale, scale))
		lit = self.button_at(self._pointed) if self._pointed is not None else None

		gpu.state.blend_set("ALPHA")
		blf.disable(self._FONT, blf.SHADOW)

		# The bars take the window's colour; the thread between them is a shade darker
		pen.box(self.low, self.high, self._ROUND * scale, self._EDGE)
		pen.box(self.low + edge, self.high - edge, (self._ROUND - 1.0) * scale, self._BAR_FILL)
		pen.box(
			Vector((self.low.x + scale, self._footer_top)),
			Vector((self.high.x - scale, self._bar_low)),
			0.0,
			self._BODY_FILL,
		)

		for y in (self._footer_top, self._bar_low):
			pen.lines([Vector((self.low.x + scale, y)), Vector((self.high.x - scale, y))], scale, self._RULE)

		self._paint_bar(pen, lit)
		self._paint_thread(pen)
		self._paint_field(pen, lit)

		if lit is not None:
			self._paint_tip(pen, lit)

		gpu.state.blend_set("NONE")

	@property
	def _send_width(self) -> float:
		scale = self._scale
		word = TextWrap.width(self._SEND_WORD, self._TEXT_SIZE * scale)
		return word + (2.0 * self._SEND_SIDE + 10.0 + 2.0 * self._SEND_ICON) * scale

	@property
	def _field_room(self) -> float:
		return self._inner - (2.0 * self._FIELD_X + self._SEND_INSET + 6.0) * self._scale - self._send_width

	@property
	def _field_height(self) -> float:
		scale = self._scale
		shown = min(self._FIELD_LINES, len(self._field_lines))
		text = shown * self._line(self._TEXT_SIZE) + 2.0 * self._BUBBLE_Y * scale
		return max(text, (self._SEND_HEIGHT + 2.0 * self._SEND_INSET) * scale)

	@property
	def _footer(self) -> float:
		"""Height of the bottom bar: the field with room around it, and the notice when there is one."""

		notice = self._line(self._NOTE_SIZE) if self._notice else 0.0
		return self._field_height + 2.0 * self._FOOT_PAD * self._scale + notice

	@property
	def _footer_top(self) -> float:
		return self.low.y + self._footer

	@property
	def _bar_low(self) -> float:
		return self.high.y - self._BAR * self._scale

	@property
	def _thread_low(self) -> float:
		return self._footer_top + self._THREAD_PAD * self._scale

	@property
	def _bar_middle(self) -> float:
		return self.high.y - self._BAR * self._scale / 2.0

	def _line(self, size: float) -> float:
		return size * self._LEADING * self._scale

	def _message(self, entry: Entry) -> _Message:
		scale = self._scale
		note = entry.caption(date.today().isoformat()) if entry.status else ""
		note_height = self._line(self._NOTE_SIZE) if note else 0.0

		if not entry.text.strip():
			return _Message((), False, note, 0.0, note_height)

		room = self._inner * self._BUBBLE_SHARE - 2.0 * self._BUBBLE_X * scale
		size = self._TEXT_SIZE * scale
		lines = tuple(text.rstrip() for _, text in TextWrap.lines(entry.text.strip(), size, room))
		width = max(TextWrap.width(text, size) for text in lines) + 2.0 * self._BUBBLE_X * scale
		height = len(lines) * self._line(self._TEXT_SIZE) + 2.0 * self._BUBBLE_Y * scale + note_height
		return _Message(lines, entry.author is Author.USER, note, width, height)

	def _buttons(self) -> list[ChatButton]:
		scale = self._scale
		half = Vector((self._BUTTON * scale, self._BUTTON * scale))
		middle = self._bar_middle
		buttons: list[ChatButton] = []
		x = self.high.x - self._SIDE * scale - half.x

		choices = SnagRow(self._snag).choices
		names = ["dismiss", "delete"]
		names += ["reopen"] if Status.OPEN in choices else []
		names += ["close"] if Status.CLOSED in choices else []

		for name in names:
			buttons.append(ChatButton(name, Vector((x, middle)), half, self._TIPS[name]))
			x -= 2.0 * half.x + self._BUTTON_GAP * scale

		send = Vector((self._send_width / 2.0, self._SEND_HEIGHT * scale / 2.0))
		field_low, field_high = self._field_corners()
		centre = Vector((
			field_high.x - self._SEND_INSET * scale - send.x,
			field_low.y + self._SEND_INSET * scale + send.y,
		))
		buttons.append(ChatButton("send", centre, send, self._TIPS["send"]))

		if len(self._snag.views) > 1:
			x = self._pill_high + self._GAP * scale + half.x
			buttons.append(ChatButton("previous", Vector((x, middle)), half, self._TIPS["previous"]))
			x += 2.0 * half.x + self._views_width
			buttons.append(ChatButton("next", Vector((x, middle)), half, self._TIPS["next"]))

		return buttons

	@property
	def _title(self) -> str:
		return f"Snag #{self._snag.number}"

	@property
	def _title_width(self) -> float:
		return TextWrap.width(self._title, self._TITLE_SIZE * self._scale) + self._scale

	@property
	def _pill_low(self) -> float:
		return self.low.x + self._SIDE * self._scale + self._title_width + self._GAP * self._scale

	@property
	def _pill_high(self) -> float:
		scale = self._scale
		word = TextWrap.width(self._STATUS_WORDS[self._snag.status], self._PILL_SIZE * scale)
		return self._pill_low + word + (2.0 * self._PILL_SIDE + 2.0 * self._DOT + 6.0) * scale

	@property
	def _views_text(self) -> str:
		shown = "–" if self._view is None else str(self._view + 1)
		return f"{shown}/{len(self._snag.views)}"

	@property
	def _views_width(self) -> float:
		return TextWrap.width(self._views_text, self._PILL_SIZE * self._scale) + 6.0 * self._scale

	def _field_corners(self) -> tuple[Vector, Vector]:
		scale = self._scale
		low = Vector((self.low.x + self._SIDE * scale, self.low.y + self._FOOT_PAD * scale))
		high = Vector((self.high.x - self._SIDE * scale, low.y + self._field_height))
		return low, high

	def _paint_bar(self, pen: SmoothPen, lit: ChatButton | None) -> None:
		scale = self._scale
		middle = self._bar_middle
		left = self.low.x + self._SIDE * scale

		self._text(self._title, self._TITLE_SIZE, self._WHITE, Vector((left, middle)), bold=True)

		# The status as a pill tinted with its colour
		colour = StatusPalette.colour(self._snag.status)
		half = self._PILL_HEIGHT * scale / 2.0
		low, high = Vector((self._pill_low, middle - half)), Vector((self._pill_high, middle + half))
		pen.box(low, high, half, StatusPalette.faded(colour, 0.22))
		dot = Vector((low.x + (self._PILL_SIDE + self._DOT) * scale, middle))
		pen.discs([(dot, self._DOT * scale)], colour)
		word = tuple(0.55 * part + 0.45 for part in colour[:3])
		self._text(
			self._STATUS_WORDS[self._snag.status],
			self._PILL_SIZE,
			(word[0], word[1], word[2], 1.0),
			Vector((dot.x + (self._DOT + 6.0) * scale, middle)),
		)

		if len(self._snag.views) > 1:
			first = next(button for button in self.buttons if button.name == "previous")
			views_x = first.high.x + 3.0 * scale
			self._text(self._views_text, self._PILL_SIZE, self._DIM, Vector((views_x, middle)))

		for button in self.buttons:
			if button.name == "send":
				continue

			if button is lit:
				pen.box(button.low, button.high, 6.0 * scale, self._LIT)

			colour = self._WHITE if button is lit else self._DIM
			self._paint_icon(pen, button, self._ICON * scale, colour)

			if button.name == "close":
				radius = self._ICON * scale
				pen.ring(button.centre, (radius - 1.6 * scale, radius), 32, colour)

	def _paint_icon(self, pen: SmoothPen, button: ChatButton, size: float, colour: Colour) -> None:
		ends = [button.centre + Vector(point) * size for point in self._ICONS[button.name]]
		pen.lines(ends, 1.6 * self._scale, colour)

	def _paint_thread(self, pen: SmoothPen) -> None:
		scale = self._scale
		low_y = self._thread_low

		if not self._messages:
			lines = TextWrap.lines(self._EMPTY, self._NOTE_SIZE * scale * 1.1, self._inner)
			line = self._line(self._NOTE_SIZE * 1.1)
			top = low_y + self.thread / 2.0 + len(lines) * line / 2.0

			for number, (_, text) in enumerate(lines):
				self._centred(text.strip(), self._NOTE_SIZE * 1.1, self._DIM, top - (number + 0.5) * line)

			return

		# The newest message sits on the bottom edge; scrolling brings the older ones down into sight. The bubbles
		# pass under the thread's padding up to the bars.
		top = low_y - self.scroll + self.content
		clip_low, clip_high = self._footer_top + scale, self._bar_low - scale
		scissor = gpu.state.scissor_get()
		gpu.state.scissor_test_set(True)
		gpu.state.scissor_set(
			scissor[0] + int(self.low.x),
			scissor[1] + int(clip_low),
			int(self.high.x - self.low.x),
			int(clip_high - clip_low),
		)

		for message in self._messages:
			if top - message.height < clip_high and top > clip_low:
				self._paint_message(pen, message, top)

			top -= message.height + self._GAP * scale

		gpu.state.scissor_set(*scissor)
		gpu.state.scissor_test_set(False)

	def _paint_message(self, pen: SmoothPen, message: _Message, top: float) -> None:
		scale = self._scale
		left, right = self.low.x + self._SIDE * scale, self.high.x - self._SIDE * scale
		note_line = self._line(self._NOTE_SIZE) if message.note else 0.0

		if message.note:
			self._centred(message.note, self._NOTE_SIZE, self._DIM, top - message.height + note_line / 2.0)

		if not message.lines:
			return

		x = right - message.width if message.mine else left
		bottom = top - message.height + note_line
		pen.box(
			Vector((x, bottom)),
			Vector((x + message.width, top)),
			self._BUBBLE_ROUND * scale,
			self._MINE if message.mine else self._THEIRS,
		)

		line_top = top - self._BUBBLE_Y * scale
		colour = self._WHITE if message.mine else self._TEXT

		for text in message.lines:
			line_top -= self._line(self._TEXT_SIZE)
			middle = line_top + self._line(self._TEXT_SIZE) / 2.0
			self._text(text, self._TEXT_SIZE, colour, Vector((x + self._BUBBLE_X * scale, middle)))

	def _paint_field(self, pen: SmoothPen, lit: ChatButton | None) -> None:
		scale = self._scale
		low, high = self._field_corners()
		pen.box(low, high, self._FIELD_ROUND * scale, self._FIELD_EDGE)
		pen.box(
			low + Vector((scale, scale)), high - Vector((scale, scale)), (self._FIELD_ROUND - 1.0) * scale, self._FIELD
		)

		if self._notice:
			self._text(
				self._notice, self._NOTE_SIZE, self._NOTICE, Vector((low.x, high.y + self._line(self._NOTE_SIZE) / 2.0))
			)

		self._paint_send(pen, lit)

		x = low.x + self._FIELD_X * scale
		line_height = self._line(self._TEXT_SIZE)
		lines, caret_line = self._field_lines, self._caret_line()
		shown = min(self._FIELD_LINES, len(lines))
		top = (low.y + high.y) / 2.0 + shown * line_height / 2.0

		if not self._draft.text:
			self._text(self._PLACEHOLDER, self._TEXT_SIZE, self._DIM, Vector((x, top - line_height / 2.0)))
			self._paint_caret(pen, Vector((x, top - line_height / 2.0)))
			return

		first = min(max(0, caret_line - self._FIELD_LINES + 1), max(0, len(lines) - self._FIELD_LINES))

		for number, (start, text) in enumerate(lines[first : first + self._FIELD_LINES], first):
			middle = top - (number - first + 0.5) * line_height
			self._text(text, self._TEXT_SIZE, self._TEXT, Vector((x, middle)))

			if number == caret_line:
				before = TextWrap.width(text[: self._draft.caret - start], self._TEXT_SIZE * scale)
				self._paint_caret(pen, Vector((x + before, middle)))

	def _paint_send(self, pen: SmoothPen, lit: ChatButton | None) -> None:
		scale = self._scale
		button = next(button for button in self.buttons if button.name == "send")
		ready = bool(self._draft.text.strip())
		fill = self._SEND_LIT if button is lit and ready else self._SEND
		pen.box(button.low, button.high, 6.0 * scale, fill if ready else StatusPalette.faded(fill, 0.45))

		colour = self._WHITE if ready else StatusPalette.faded(self._WHITE, 0.6)
		x = button.low.x + self._SEND_SIDE * scale
		self._text(self._SEND_WORD, self._TEXT_SIZE, colour, Vector((x, button.centre.y)), bold=True)
		icon = ChatButton(
			"send",
			Vector((button.high.x - (self._SEND_SIDE + self._SEND_ICON) * scale, button.centre.y)),
			button.half,
			"",
		)
		self._paint_icon(pen, icon, self._SEND_ICON * scale, colour)

	def _paint_tip(self, pen: SmoothPen, button: ChatButton) -> None:
		"""Show what the button under the pointer does in a small box just over it."""

		scale = self._scale
		size = self._NOTE_SIZE * scale
		width = TextWrap.width(button.tip, size) + 12.0 * scale
		height = self._line(self._NOTE_SIZE) + 6.0 * scale
		x = min(max(button.centre.x - width / 2.0, 2.0 * scale), self._size[0] - width - 2.0 * scale)
		y = button.high.y + 6.0 * scale
		low, high = Vector((x, y)), Vector((x + width, y + height))
		pen.box(low, high, 5.0 * scale, self._EDGE)
		pen.box(low + Vector((scale, scale)), high - Vector((scale, scale)), 4.0 * scale, self._TIP_FILL)
		self._text(button.tip, self._NOTE_SIZE, self._TEXT, Vector((x + 6.0 * scale, y + height / 2.0)))

	def _caret_line(self) -> int:
		caret = self._draft.caret
		found = 0

		for number, (start, _) in enumerate(self._field_lines):
			if start <= caret:
				found = number

		return found

	def _paint_caret(self, pen: SmoothPen, middle: Vector) -> None:
		half = Vector((0.0, self._TEXT_SIZE * self._scale * 0.65))
		pen.lines([middle - half, middle + half], 1.5 * self._scale, self._CARET)

	def _centred(self, text: str, size: float, colour: Colour, middle_y: float) -> None:
		width = TextWrap.width(text, size * self._scale)
		self._text(text, size, colour, Vector(((self.low.x + self.high.x - width) / 2.0, middle_y)))

	def _text(self, text: str, size: float, colour: Colour, middle_left: Vector, bold: bool = False) -> None:
		"""Draw ``text`` at font size ``size`` at the interface scale 1, its letters centred on ``middle_left``.

		Blender's Python cannot pick a heavier weight of its font: ``bold`` draws the letters twice, a pixel apart.
		"""

		pixels = size * self._scale
		blf.size(self._FONT, pixels)
		blf.color(self._FONT, *colour)
		# The capital letters sit in the middle of the line; tails hang below
		x, y = round(middle_left.x), round(middle_left.y - 0.36 * pixels)

		for shift in (0, 1) if bold else (0,):
			blf.position(self._FONT, x + shift, y, 0)
			blf.draw(self._FONT, text)

		# Drawing text turns blending off: shapes drawn after it would lose their transparency
		gpu.state.blend_set("ALPHA")
