"""Paint the viewport chat, using the same geometry for display and input."""

from bisect import bisect_right
from typing import Any, ClassVar

import gpu
from mathutils import Vector

from ..core import Status
from ..viewport.painter import SmoothPen
from ..viewport.palette import Colour
from ..viewport.text import TextWrap
from ..viewport.ui import Canvas, Theme
from .layout import ChatButton, ChatLayout, Message


class ChatWindow(ChatLayout):
	"""A floating thread in the lower right of the viewport, with one header and a growing composer."""

	# Icons as line ends in a square from -1 to 1
	_ICONS: ClassVar[dict[str, tuple[tuple[float, float], ...]]] = {
		"dismiss": ((-0.7, -0.7), (0.7, 0.7), (-0.7, 0.7), (0.7, -0.7)),
		"previous": ((0.3, 0.75), (-0.35, 0.0), (-0.35, 0.0), (0.3, -0.75)),
		"next": ((-0.3, 0.75), (0.35, 0.0), (0.35, 0.0), (-0.3, -0.75)),
		"send": (
			(-0.88, 0.74),
			(0.97, 0.0),
			(0.97, 0.0),
			(-0.88, -0.74),
			(-0.88, -0.74),
			(-0.56, 0.0),
			(-0.56, 0.0),
			(-0.88, 0.74),
			(-0.56, 0.0),
			(0.94, 0.0),
		),
	}

	def paint(self) -> None:
		"""Draw only the visible entries. Restore Blender's blend mode even on a failed draw."""

		before: Any = gpu.state.blend_get()

		try:
			ui = Canvas(self.scale)
			pen = SmoothPen(self._size)
			ui.surface(self.low, self.high, 16 * self.scale)
			lit = self.button_at(self.pointed)
			self._paint_bar(ui)
			self._paint_thread(ui)
			self._paint_field(ui)

			for button in self.buttons:
				self._paint_button(ui, pen, button, button is lit)

			if lit is not None and lit.tip:
				self._paint_tip(ui, lit)
		finally:
			gpu.state.blend_set(before)

	def _paint_bar(self, ui: Canvas) -> None:
		y = self.high.y - self._header / 2
		ui.text(self._title, 16, Theme.TEXT, self.left, y)
		ui.status(self._snag.status, self._status, self._status_x, y)

		if self._views:
			previous, following = self.buttons[-2:]
			ui.text(self._views, 11.5, Theme.MUTED, (previous.high.x + following.low.x) / 2, y, centre=True)

	def _paint_button(self, ui: Canvas, pen: SmoothPen, button: ChatButton, lit: bool) -> None:
		s = self.scale
		colour = Theme.TEXT if lit else Theme.MUTED

		if button.name == "send":
			ui.box(button.low, button.high, 7 * s, Theme.HOVER if lit else Theme.ACCENT)
			ui.text("Send", 13.5, Theme.WHITE, button.centre.x - 10 * s, button.centre.y, centre=True)
			plane = button.centre + Vector((20 * s, 0))
			self._paint_icon(pen, button.name, plane, 6.5 * s, Theme.WHITE)
			return

		if lit:
			ui.box(button.low, button.high, 7 * s, Theme.CONTROL)

		self._paint_icon(pen, button.name, button.centre, 7 * s, colour)

	def _paint_icon(self, pen: SmoothPen, name: str, centre: Vector, size: float, colour: Colour) -> None:
		ends = [centre + Vector(point) * size for point in self._ICONS[name]]
		gpu.state.blend_set("ALPHA")
		pen.lines(ends, (1.3 if name == "send" else 1.5) * self.scale, colour)

	def _paint_thread(self, ui: Canvas) -> None:
		s = self.scale

		if not self._history.messages:
			return

		left, right = self.low.x + s, self.high.x - s
		ui.box(Vector((left, self._body_low)), Vector((right, self._bar_low)), 0, Theme.DIVIDER)
		ui.box(Vector((left, self._clip_low)), Vector((right, self._clip_high)), 0, Theme.THREAD)

		# Scissors are framebuffer coordinates. A previous handler can have a smaller scissor than the viewport.
		vx, vy, _, _ = gpu.state.viewport_get()
		before = gpu.state.scissor_get()
		gpu.state.scissor_test_set(True)
		gpu.state.scissor_set(
			vx + int(self.low.x),
			vy + round(self._clip_low),
			int(self.high.x - self.low.x),
			round(self._clip_high) - round(self._clip_low),
		)

		try:
			top = self._thread_low + self.content - self.scroll
			start = bisect_right(self._history.bottoms, top - self._clip_high)

			for index in range(start, len(self._history.messages)):
				message = self._history.messages[index]
				bottom = top - self._history.bottoms[index]

				if bottom + message.height <= self._clip_low:
					break

				self._paint_message(ui, message, bottom)
		finally:
			gpu.state.scissor_set(*before)
			gpu.state.scissor_test_set(False)

		if self.content > self.thread:
			height = min(self.thread, max(22 * s, self.thread**2 / self.content))
			bottom = self._thread_low + (self.thread - height) * self.scroll / (self.content - self.thread)
			x = self.high.x - 7 * s
			ui.box(Vector((x, bottom)), Vector((x + 3 * s, bottom + height)), 2 * s, Theme.OUTLINE)

	def _paint_message(self, ui: Canvas, message: Message, bottom: float) -> None:
		s = self.scale

		if not message.lines:
			if self._clip_low <= bottom and bottom + message.height <= self._clip_high:
				ui.text(message.caption, 11, Theme.MUTED, (self.left + self.right) / 2, bottom + 8 * s, centre=True)

			return

		x = self.right - message.width if message.mine else self.left
		top = bottom + message.height
		ui.box(
			Vector((x, bottom)),
			Vector((x + message.width, top)),
			12 * s,
			Theme.MINE if message.mine else Theme.CONTROL,
			tight_corner="RIGHT" if message.mine else "LEFT",
		)
		# One pasted message can be thousands of lines. Skip all lines outside the clip as well.
		first = max(0, int(((top - self._clip_high) / s - 9) / self._LINE))

		for row in range(first, len(message.lines)):
			y = top - (9 + (row + 0.5) * self._LINE) * s

			if y + self._LINE * s / 2 < self._clip_low:
				break

			ui.text(message.lines[row], self._SIZE, Theme.WHITE if message.mine else Theme.TEXT, x + 12 * s, y)

	def _paint_field(self, ui: Canvas) -> None:
		s = self.scale
		low, high = self._field_low, self._field_high
		ui.box(low, high, 11 * s, Theme.INPUT, Theme.OUTLINE, max(1, s))

		if self._notice:
			ui.text(self._notice, 11.5, Theme.NOTICE, low.x, high.y + 11 * s)

		x = low.x + 12 * s

		if not self._draft.text:
			placeholder = "Write a reply…" if self._history.messages else "Message…"

			if self._snag.status is Status.CLOSED:
				placeholder = "Reply to reopen…"

			ui.text(
				TextWrap.fit(placeholder, self._SIZE * s, self._field_room - 3 * s),
				self._SIZE,
				Theme.MUTED,
				x + 3 * s,
				self._field_y(0),
			)

		caret_line = self._caret_line()

		for row in range(self._first, self._first + self._shown):
			start, text = self._field_lines[row]
			y = self._field_y(row)
			ui.text(text, self._SIZE, Theme.TEXT, x, y)

			if row == caret_line:
				advance = TextWrap.width(text[: self._draft.caret - start], self._SIZE * s)
				cursor = round(x + min(advance, self._field_room))
				ui.box(Vector((cursor, y - 9 * s)), Vector((cursor + max(1, 1.5 * s), y + 9 * s)), 0, Theme.FOCUS)

	def _paint_tip(self, ui: Canvas, button: ChatButton) -> None:
		s = self.scale
		tip = TextWrap.fit(button.tip, 11.5 * s, self._size[0] - 24 * s)
		width, height = TextWrap.width(tip, 11.5 * s) + 16 * s, 24 * s
		x = min(max(button.centre.x - width / 2, 2 * s), self._size[0] - width - 2 * s)
		y = button.high.y + 6 * s

		if y + height > self._size[1]:
			y = button.low.y - 6 * s - height

		ui.box(Vector((x, y)), Vector((x + width, y + height)), 6 * s, Theme.INPUT, Theme.EDGE)
		ui.text(tip, 11.5, Theme.TEXT, x + 8 * s, y + height / 2)
