"""The user's answers from the panel: closing or returning to open, deleting."""

from typing import Any, ClassVar

import bpy
from bpy.props import EnumProperty, IntProperty, StringProperty

from ..core import Author, Entry, SnagError, Status
from ..result import Result
from ..storage import SnagStore
from .rows import SnagFilter


class _SnagAnswer:
	"""An operator that answers one snag."""

	snag: IntProperty(name="Snag", options={"HIDDEN", "SKIP_SAVE"})  # type: ignore[valid-type]

	def answer(self, status: Status, message: str) -> Result:
		"""Give the snag ``status`` with ``message``."""

		store = SnagStore()
		# The mixin is no Operator for the type checker; the classes that use it are
		operator: Any = self

		try:
			snag = store.load(self.snag)
			snag.change(Author.USER, Entry.now(), status, message)
		except SnagError as error:
			operator.report({"ERROR"}, str(error))
			return {"CANCELLED"}

		store.save(snag)
		return {"FINISHED"}


class SNAGTAG_OT_set_status(_SnagAnswer, bpy.types.Operator):
	"""Close the snag or return it to open"""

	bl_idname = "snagtag.set_status"
	bl_label = "Set Snag Status"
	bl_options = {"INTERNAL", "UNDO"}  # noqa: RUF012 - fake-bpy-module declares it on instances

	# fake-bpy-module types icons as a literal union, which a str does not fit
	BUTTONS: ClassVar[dict[Status, tuple[str, str, Any]]] = {
		Status.CLOSED: ("Close", "Accept the snag: it goes to the archive", "CHECKMARK"),
		Status.OPEN: ("Return to Open", "The snag needs more work", "LOOP_BACK"),
	}

	status: EnumProperty(  # type: ignore[valid-type]
		name="Status",
		items=[(status.value, label, text) for status, (label, text, _) in BUTTONS.items()],
		options={"SKIP_SAVE"},
	)
	reason: StringProperty(name="Why", description="What still needs work", options={"SKIP_SAVE"})  # type: ignore[valid-type]

	@classmethod
	def description(cls, context: bpy.types.Context, properties: Any) -> str:
		"""The tooltip of the button: what the status it sets means."""

		return cls.BUTTONS[Status(properties.status)][1]

	def invoke(self, context: bpy.types.Context, event: bpy.types.Event) -> Result:
		if not self._needs_reason():
			return self.execute(context)

		# fake-bpy-module 5.1 types the window manager as optional
		manager: Any = context.window_manager
		title = f"Why does snag {self.snag} go back to open?"
		result: Result = manager.invoke_props_dialog(self, title=title, confirm_text="Return to Open")
		return result

	def draw(self, context: bpy.types.Context) -> None:
		layout = self.layout
		assert layout is not None
		layout.activate_init = True
		layout.prop(self, "reason", text="")

	def execute(self, context: bpy.types.Context) -> Result:
		if self._needs_reason():
			self.report({"ERROR"}, f"Say why snag {self.snag} goes back to open")
			return {"CANCELLED"}

		return self.answer(Status(self.status), self.reason.strip())

	def _needs_reason(self) -> bool:
		"""A waiting snag goes back to open only with a word on what is still wrong."""

		waiting = SnagStore().load(self.snag).status is Status.WAITING
		return waiting and Status(self.status) is Status.OPEN and not self.reason.strip()


class SNAGTAG_OT_delete(bpy.types.Operator):
	"""Delete the snag with its drawing and thread"""

	bl_idname = "snagtag.delete"
	bl_label = "Delete Snag"
	bl_options = {"INTERNAL", "UNDO"}  # noqa: RUF012 - fake-bpy-module declares it on instances

	# The panel's list, as Blender names the row under the mouse
	LIST_ROW = "snagtag_panel.active_index"

	snag: IntProperty(  # type: ignore[valid-type]
		name="Snag",
		description="The snag to delete; 0 for the chosen one, under the mouse in the list",
		options={"HIDDEN", "SKIP_SAVE"},
	)

	def invoke(self, context: bpy.types.Context, event: bpy.types.Event) -> Result:
		if not self.snag:
			self.snag = self.chosen(context)

		# The Delete key over anything but the list belongs to Blender
		if not self.snag:
			return {"PASS_THROUGH"}

		# No question first: Ctrl+Z brings the snag back
		return self.execute(context)

	def execute(self, context: bpy.types.Context) -> Result:
		SnagStore().delete(self.snag)

		# fake-bpy-module 5.1 does not know the add-on's scene properties
		scene: Any = context.scene
		panel = scene.snagtag_panel
		panel["active_index"] = max(0, min(panel.active_index, len(scene.snagtag.snags) - 1))
		return {"FINISHED"}

	@classmethod
	def chosen(cls, context: bpy.types.Context) -> int:
		"""The number of the snag chosen in the list while the mouse is over the list, else 0."""

		# fake-bpy-module 5.1 knows neither the hovered property nor the add-on's scene properties
		hovered: Any = getattr(context, "property", None)
		scene: Any = context.scene

		if scene is None or not hovered or hovered[0] != scene or hovered[1] != cls.LIST_ROW:
			return 0

		snags = scene.snagtag.snags
		panel = scene.snagtag_panel

		if not 0 <= panel.active_index < len(snags):
			return 0

		number: int = snags[panel.active_index].number
		return number if SnagFilter(panel.filter).shows(SnagStore().load(number)) else 0


CLASSES = (SNAGTAG_OT_set_status, SNAGTAG_OT_delete)
