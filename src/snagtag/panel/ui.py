"""The Snagtag panel in the Scene tab: the list of snags and the chosen snag with its thread."""

import textwrap
from typing import Any, ClassVar

import bpy

from ..core import Author, Entry, Snag
from ..storage import SnagStore
from .operators import SNAGTAG_OT_set_status
from .rows import SnagFilter, SnagRow


class SNAGTAG_UL_snags(bpy.types.UIList):
	"""The snags of the scene that pass the panel's filter; a click goes to the snag."""

	def draw_item(
		self,
		context: bpy.types.Context | None,
		layout: bpy.types.UILayout,
		data: Any,
		item: Any,
		icon: int | None,
		active_data: Any,
		active_property: str | None,
		index: int | None = 0,
		flt_flag: int | None = 0,
	) -> None:
		"""Draw the row of snag ``item``: its status colour, number and title, and the orphan icon."""

		# The row's right-click menu finds its snag here
		layout.context_pointer_set("snagtag_snag", item)
		row = SnagRow(SnagStore().load(item.number))
		line = layout.row(align=True)
		line.label(text=row.text, icon=row.icon)

		if row.orphan_icon != "NONE":
			line.label(text="", icon=row.orphan_icon)

	def filter_items(
		self, context: bpy.types.Context | None, data: Any, property: str
	) -> tuple[Any, Any]:  # fake-bpy-module wants prop arrays; Blender takes lists
		"""Hide the snags the panel's filter leaves out; keep the order."""

		# fake-bpy-module 5.1 does not know the add-on's scene properties
		scene: Any = context.scene if context else None
		shows = SnagFilter(scene.snagtag_panel.filter).shows
		snags = {snag.number: snag for snag in SnagStore().snags(scene)}
		flags = [self.bitflag_filter_item if shows(snags[item.number]) else 0 for item in getattr(data, property)]
		return flags, []


class SNAGTAG_PT_snags(bpy.types.Panel):
	"""The snags of the scene: pick one to go to it, read its thread and answer it."""

	bl_idname = "SNAGTAG_PT_snags"
	bl_label = "Snagtag"
	bl_space_type = "PROPERTIES"
	bl_region_type = "WINDOW"
	bl_context = "scene"

	_CHARACTER = 7.0

	def draw(self, context: bpy.types.Context) -> None:
		"""Draw the filter and list, then the chosen snag: title, thread, message field and buttons."""

		layout = self.layout
		# fake-bpy-module 5.1 does not know the add-on's scene properties
		scene: Any = context.scene

		if layout is None or scene is None:
			return

		panel = scene.snagtag_panel
		snags = scene.snagtag.snags

		layout.prop(panel, "filter", text="")
		layout.template_list("SNAGTAG_UL_snags", "", scene.snagtag, "snags", panel, "active_index", rows=4)

		if not 0 <= panel.active_index < len(snags):
			return

		data = snags[panel.active_index]
		snag = SnagStore().load(data.number)
		row = SnagRow(snag)
		layout.prop(data, "title", text="", icon=row.icon)

		if snag.orphan:
			layout.label(text=f"{snag.anchor} is gone: the snag stays at its last place", icon=row.orphan_icon)

		self._thread(context, layout.box(), snag)
		message = layout.row(align=True)
		message.prop(panel, "draft", text="", placeholder="Answer")
		message.operator("snagtag.reply", text="", icon="FORWARD").snag = snag.number

		buttons = layout.row(align=True)

		for status in row.choices:
			label, _, icon = SNAGTAG_OT_set_status.BUTTONS[status]
			button = buttons.operator("snagtag.set_status", text=label, icon=icon)
			button.snag, button.status = snag.number, status.value

		buttons.operator("snagtag.delete", text="", icon="TRASH").snag = snag.number

	def _thread(self, context: bpy.types.Context, box: bpy.types.UILayout, snag: Snag) -> None:
		if not snag.thread:
			box.label(text="No messages yet")
			return

		preferences = context.preferences
		scale = preferences.system.ui_scale if preferences else 1.0
		width = context.region.width if context.region else 300
		characters = max(20, int(width / (self._CHARACTER * scale)) - 4)
		column = box.column(align=True)

		for entry in snag.thread:
			column.label(text=self._who(entry), icon="USER" if entry.author is Author.USER else "TOOL_SETTINGS")

			for line in textwrap.wrap(entry.text, characters):
				column.label(text=f"    {line}")

	@staticmethod
	def _who(entry: Entry) -> str:
		who = f"{entry.author} -> {entry.status}" if entry.status else str(entry.author)
		return f"{who}, {entry.time}"


class SnagListInput:
	"""The snag list's Delete key and the snag's answers in the right-click menu of its row."""

	_keys: ClassVar[list[tuple[Any, Any]]] = []

	@classmethod
	def register(cls) -> None:
		"""Add the menu items and the key."""

		bpy.types.UI_MT_list_item_context_menu.append(cls.menu)
		manager = bpy.context.window_manager
		keyconfig = manager.keyconfigs.addon if manager else None

		# A background Blender has no key configuration for add-ons
		if keyconfig is not None:
			keymap = keyconfig.keymaps.new("Property Editor", space_type="PROPERTIES")
			key = keymap.keymap_items.new("snagtag.delete", "DEL", "PRESS")
			# fake-bpy-module 5.1 types the operator's properties as optional and without its own
			properties: Any = key.properties
			properties.confirm = False
			cls._keys.append((keymap, key))

	@classmethod
	def unregister(cls) -> None:
		"""Undo ``register``."""

		for keymap, key in cls._keys:
			keymap.keymap_items.remove(key)

		cls._keys.clear()
		bpy.types.UI_MT_list_item_context_menu.remove(cls.menu)

	@staticmethod
	def menu(menu: bpy.types.Menu, context: bpy.types.Context) -> None:
		"""Offer the answers to the snag of the row: close, return to open, delete; other lists get nothing."""

		item: Any = getattr(context, "snagtag_snag", None)
		layout = menu.layout

		if item is None or layout is None:
			return

		snag = SnagStore().load(item.number)
		layout.separator()

		for status in SnagRow(snag).choices:
			label, _, icon = SNAGTAG_OT_set_status.BUTTONS[status]
			button = layout.operator("snagtag.set_status", text=label, icon=icon)
			button.snag, button.status, button.drafted = snag.number, status.value, False

		button = layout.operator("snagtag.delete", text="Delete", icon="TRASH")
		button.snag, button.confirm = snag.number, False


CLASSES = (SNAGTAG_UL_snags, SNAGTAG_PT_snags)
