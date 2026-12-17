"""Snags in the scene data and the copy written beside the .blend on save."""

import bpy
from bpy.app.handlers import persistent
from bpy.props import PointerProperty

from .data import CLASSES, SceneSnagsData
from .store import SnagStore

__all__ = ["SnagStore", "register", "unregister"]


@persistent
def _write_copy_after_save(filepath: str, *_args: object) -> None:
	# Save Copy passes the copy's path while bpy.data.filepath stays the open file's
	SnagStore().write_copy(filepath)


def register() -> None:
	"""Register the scene data and the copy written on save."""

	for cls in CLASSES:
		bpy.utils.register_class(cls)

	bpy.types.Scene.snagtag = PointerProperty(type=SceneSnagsData)  # type: ignore[attr-defined]
	bpy.app.handlers.save_post.append(_write_copy_after_save)


def unregister() -> None:
	"""Undo ``register``; the scene data stays in the files."""

	bpy.app.handlers.save_post.remove(_write_copy_after_save)
	del bpy.types.Scene.snagtag  # type: ignore[attr-defined]

	for cls in reversed(CLASSES):
		bpy.utils.unregister_class(cls)
