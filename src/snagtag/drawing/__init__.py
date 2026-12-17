"""Drawing snags in the viewport: the tool, its operators and the strokes put onto the surfaces."""

import bpy

from .operators import CLASSES
from .pending import PendingSnag, drop_on_load
from .session import SnagDrawing
from .tool import TOOLS

__all__ = ["SnagDrawing", "register", "unregister"]


def register() -> None:
	"""Register the operators and the Snag tool right above Annotate."""

	for cls in CLASSES:
		bpy.utils.register_class(cls)

	for tool in TOOLS:
		bpy.utils.register_tool(tool, after={"builtin.transform"}, separator=True)

	bpy.app.handlers.load_pre.append(drop_on_load)


def unregister() -> None:
	"""Undo ``register`` and drop the snag being drawn."""

	bpy.app.handlers.load_pre.remove(drop_on_load)
	PendingSnag.drop()

	for tool in reversed(TOOLS):
		bpy.utils.unregister_tool(tool)

	for cls in reversed(CLASSES):
		bpy.utils.unregister_class(cls)
