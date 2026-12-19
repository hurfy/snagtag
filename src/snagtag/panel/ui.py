"""The Snagtag panel in the Scene tab: the list of snags and the chosen snag with its thread."""

from itertools import islice
from typing import Any, ClassVar

import bpy

from ..drawing.pending import PendingSnag
from .rows import SnagFilter, SnagRow
from .sheet import SnagSheet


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
		"""Draw the row of snag ``item``: its status colour, number and first line, and the orphan icon."""

		# The row's right-click menu finds its snag here
		layout.context_pointer_set("snagtag_snag", item)
		row = SnagRow(item)
		line = layout.row(align=True)
		line.label(text=row.text, icon=row.icon, translate=False)

		if row.orphan_icon != "NONE":
			line.label(text="", icon=row.orphan_icon)

	def filter_items(
		self, context: bpy.types.Context | None, data: Any, property: str
	) -> tuple[Any, Any]:  # fake-bpy-module wants prop arrays; Blender takes lists
		"""Hide the snags the panel's filter leaves out; keep the order."""

		# fake-bpy-module 5.1 does not know the add-on's scene properties
		scene: Any = context.scene if context else None

		if scene is None:
			return [], []

		panel = scene.snagtag_panel
		shows = SnagFilter(panel.filter, panel.query).shows
		flags = [self.bitflag_filter_item if shows(item) else 0 for item in getattr(data, property)]
		return flags, []


def _draw_tools(layout: bpy.types.UILayout, context: bpy.types.Context) -> None:
	"""Keep the drawing controls in the viewport where the sidebar was opened."""

	tools = layout.row()
	tools.scale_y = 1.14
	tools.operator_context = "INVOKE_REGION_WIN"

	if PendingSnag.active():
		tools.operator("snagtag.finish", text="Finish", icon="CHECKMARK")
		tools.operator("snagtag.undo_stroke", text="", icon="LOOP_BACK")
		tools.operator("snagtag.drop", text="", icon="X")
		return

	brush = tools.row(align=True)
	brush.enabled = context.mode in {"OBJECT", "EDIT_MESH"}
	workspace: Any = context.workspace
	active = workspace.tools.from_space_view3d_mode(context.mode, create=False) if workspace and brush.enabled else None
	brush.operator(
		"wm.tool_set_by_id",
		text="Draw",
		icon="GREASEPENCIL",
		depress=bool(active and active.idname == PendingSnag.TOOL),
	).name = PendingSnag.TOOL
	screen: Any = context.screen

	if screen is not None:
		icon: Any = "HIDE_OFF" if screen.snagtag_show else "HIDE_ON"
		tools.prop(screen, "snagtag_show", text="", icon=icon, toggle=True)


def _draw_snags(layout: bpy.types.UILayout, context: bpy.types.Context) -> None:
	"""The same selection, filtering and answers in Scene Properties and the viewport sidebar."""

	# fake-bpy-module 5.1 does not know the add-on's scene properties
	scene: Any = context.scene

	if scene is None:
		return

	panel = scene.snagtag_panel
	snags = scene.snagtag.snags
	sidebar = context.area is not None and context.area.type == "VIEW_3D"

	if sidebar:
		_draw_tools(layout, context)

	if not snags:
		if not sidebar:
			layout.label(text="No snags yet")

		return

	preferences = context.preferences
	scale = preferences.system.ui_scale if preferences else 1.0
	width = context.region.width / scale if context.region else 300
	top = layout.split(factor=0.45) if width >= 270 else layout.column(align=True)
	top.scale_y = 1.08
	top.prop(panel, "filter", text="")
	top.prop(panel, "query", text="", icon="VIEWZOOM", placeholder="Search")

	visible = SnagFilter(panel.filter, panel.query)
	count = sum(1 for _ in islice(filter(visible.shows, snags), 6))

	if not count:
		layout.label(text="No matching snags" if panel.query else "No snags in this filter", icon="INFO")
		return

	rows = layout.column()
	rows.scale_y = 1.14
	rows.template_list(
		"SNAGTAG_UL_snags",
		"",
		scene.snagtag,
		"snags",
		panel,
		"active_index",
		rows=max(2, count),
		sort_lock=True,
	)

	if not 0 <= panel.active_index < len(snags) or not visible.shows(snags[panel.active_index]):
		layout.label(text="Select a snag to read its thread", icon="INFO")
		return

	SnagSheet(width).draw(layout, panel, snags[panel.active_index], sidebar=sidebar)


class SNAGTAG_PT_snags(bpy.types.Panel):
	"""The snags of the scene: pick one to go to it, read its thread and answer it."""

	bl_idname = "SNAGTAG_PT_snags"
	bl_label = "Snagtag"
	bl_space_type = "PROPERTIES"
	bl_region_type = "WINDOW"
	bl_context = "scene"

	def draw(self, context: bpy.types.Context) -> None:
		if self.layout is not None:
			_draw_snags(self.layout, context)


class SNAGTAG_PT_sidebar(bpy.types.Panel):
	"""Review snags without leaving the 3D View."""

	bl_idname = "SNAGTAG_PT_sidebar"
	bl_label = "Snagtag"
	bl_space_type = "VIEW_3D"
	bl_region_type = "UI"
	bl_category = "Snagtag"

	def draw(self, context: bpy.types.Context) -> None:
		if self.layout is not None:
			_draw_snags(self.layout, context)


class SnagListInput:
	"""Delete from the list with the keyboard or its row's context menu."""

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
		"""Offer deletion only on a Snagtag row."""

		item: Any = getattr(context, "snagtag_snag", None)
		layout = menu.layout

		if item is None or layout is None:
			return

		snag = SnagRow(item)
		layout.separator()

		button = layout.operator("snagtag.delete", text="Delete", icon="TRASH")
		button.snag = snag.number


CLASSES = (SNAGTAG_UL_snags, SNAGTAG_PT_snags, SNAGTAG_PT_sidebar)
