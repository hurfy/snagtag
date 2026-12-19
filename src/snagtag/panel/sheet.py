"""The selected snag's thread and actions in Scene Properties."""

from datetime import date
from typing import Any

import bpy

from ..core import Author, Entry
from ..storage import SnagStore
from ..viewport.palette import StatusPalette
from ..viewport.text import TextWrap
from .rows import SnagRow


class SnagSheet:
	"""Keep the composer within reach in long discussions, with earlier entries one click away."""

	_RECENT = 4
	_BIG = 1.14

	def __init__(self, width: float) -> None:
		self._share = 0.9 if width < 340 else 0.84
		self._room = max(80.0, (width - 48) * self._share - 28)

	def draw(self, layout: bpy.types.UILayout, panel: Any, item: Any, *, sidebar: bool = False) -> None:
		snag = SnagRow(item)

		if sidebar:
			actions = layout.row()
			actions.scale_y = self._BIG
			chat = actions.row(align=True)
			chat.operator_context = "INVOKE_REGION_WIN"
			chat.operator("snagtag.chat", text="Open Chat").snag = item.number
			actions.operator("snagtag.delete", text="", icon="TRASH", emboss=False).snag = item.number
		else:
			header = layout.row()
			header.label(text=f"#{snag.number}   ·   {StatusPalette.label(snag.status)}", icon=snag.icon)
			header.operator("snagtag.delete", text="", icon="TRASH", emboss=False).snag = snag.number
			self._conversation(layout, panel, item)

		if snag.orphan:
			layout.label(text=f"Missing object · {item.anchor.name}", icon=snag.orphan_icon)

	def _conversation(self, layout: bpy.types.UILayout, panel: Any, item: Any) -> None:
		count = len(item.thread) + bool(item.title)

		if count > self._RECENT:
			earlier = count - self._RECENT
			label = (
				"Show recent only"
				if panel.history
				else f"Show {earlier} earlier " + ("entry" if earlier == 1 else "entries")
			)
			layout.prop(panel, "history", text=label, icon="TRIA_DOWN" if panel.history else "TRIA_RIGHT", emboss=False)

		if count:
			today = date.today().isoformat()
			thread = layout.column()

			for entry in SnagStore.entries(item, None if panel.history else self._RECENT):
				self._entry(thread, entry, today)

		field = layout.row()
		field.scale_y = self._BIG
		field.prop(panel, "draft", text="", placeholder="Reply to reopen…" if item.status == "closed" else "Message…")

	def _entry(self, column: bpy.types.UILayout, entry: Entry, today: str) -> None:
		meta = entry.caption(today)

		if not entry.text.strip():
			line = column.row()
			line.alignment = "CENTER"
			line.active = False
			line.label(text=meta)
			return

		mine = entry.author is Author.USER
		split = column.split(factor=1 - self._share if mine else self._share)

		if mine:
			split.column()

		bubble = split.column(align=True)

		if not mine:
			split.column()

		box = bubble.box().column(align=True)

		for _, text in TextWrap.lines(entry.text.strip(), 13, self._room):
			box.label(text=text.rstrip(), translate=False)
