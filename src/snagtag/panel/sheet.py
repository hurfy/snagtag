"""The chosen snag under the panel's list: its thread as a chat, the field to write in and its buttons."""

import textwrap
from datetime import date
from typing import Any

import bpy

from ..core import Author, Entry, Snag
from ..storage import SnagStore
from .operators import SNAGTAG_OT_set_status
from .rows import SnagRow


class SnagSheet:
	"""The thread, message field and buttons of one snag, laid out as a chat.

	The user's messages stand on the right, the agent's on the left; Enter in the field sends the message.

	Parameters
	----------
	width : float
		Room for the sheet in pixels at the interface scale 1: the lines of the thread break to fit it.
	"""

	_CHARACTER = 7.0
	_SHARE = 0.8
	_BIG = 1.4

	def __init__(self, width: float) -> None:
		self._characters = max(16, int(width * self._SHARE / self._CHARACTER) - 4)

	def draw(self, layout: bpy.types.UILayout, panel: Any, item: Any) -> None:
		"""Draw the snag of the list item ``item``, with the message being written in the panel state ``panel``."""

		snag = SnagStore().load(item.number)
		row = SnagRow(snag)

		if snag.orphan:
			layout.label(text=f"{snag.anchor} is gone: the snag stays at its last place", icon=row.orphan_icon)

		self._thread(layout.column(), snag)

		field = layout.row()
		field.scale_y = self._BIG
		field.prop(panel, "draft", text="", placeholder="Message, Enter sends")

		buttons = layout.row(align=True)
		buttons.scale_y = self._BIG

		for status in row.choices:
			label, _, icon = SNAGTAG_OT_set_status.BUTTONS[status]
			button = buttons.operator("snagtag.set_status", text=label, icon=icon)
			button.snag, button.status = snag.number, status.value

		button = buttons.operator("snagtag.delete", text="", icon="TRASH")
		button.snag = snag.number

	def _thread(self, column: bpy.types.UILayout, snag: Snag) -> None:
		if not snag.thread:
			column.label(text="No messages yet: say what is wrong", icon="INFO")
			return

		for entry in snag.thread:
			self._entry(column, entry)

	def _entry(self, column: bpy.types.UILayout, entry: Entry) -> None:
		meta = entry.caption(date.today().isoformat())

		if not entry.text.strip():
			line = column.row()
			line.alignment = "CENTER"
			line.enabled = False
			line.label(text=meta)
			return

		# The user's bubble keeps the left fifth empty, the agent's the right fifth
		mine = entry.author is Author.USER
		split = column.split(factor=1.0 - self._SHARE if mine else self._SHARE)

		if mine:
			split.column()

		bubble = split.column()
		box = bubble.box().column(align=True)

		for paragraph in entry.text.strip().split("\n"):
			for text in textwrap.wrap(paragraph, self._characters) or [""]:
				box.label(text=text)

		under = bubble.row()
		under.alignment = "RIGHT" if mine else "LEFT"
		under.enabled = False
		under.label(text=meta)
