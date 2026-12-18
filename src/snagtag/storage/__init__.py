"""Snags in the scene data and the copy written beside the .blend on save."""

import bpy
from bpy.app.handlers import persistent
from bpy.props import PointerProperty

from .data import CLASSES, SceneSnagsData
from .store import SnagStore

__all__ = ["SnagStore", "register", "unregister"]


@persistent
def _remember_places_before_save(*_args: object) -> None:
	SnagStore().remember_places()


@persistent
def _remember_places_after_move(_scene: bpy.types.Scene, depsgraph: bpy.types.Depsgraph) -> None:
	# Only object transforms: the matrix written here updates the scene, which must not start another round
	moved = {
		update.id.name
		for update in depsgraph.updates
		if update.is_updated_transform and isinstance(update.id, bpy.types.Object)
	}

	if moved:
		SnagStore().remember_places(moved)


@persistent
def _forget_shown(*_args: object) -> None:
	SnagStore.forget()


@persistent
def _write_copy_after_save(filepath: str, *_args: object) -> None:
	# Save Copy passes the copy's path while bpy.data.filepath stays the open file's
	SnagStore().write_copy(filepath)


_FORGETTING = (
	bpy.app.handlers.depsgraph_update_post,
	bpy.app.handlers.undo_post,
	bpy.app.handlers.redo_post,
	bpy.app.handlers.load_post,
)


def register() -> None:
	"""Register the scene data, the places kept for orphans and the copy written on save."""

	for cls in CLASSES:
		bpy.utils.register_class(cls)

	bpy.types.Scene.snagtag = PointerProperty(type=SceneSnagsData)  # type: ignore[attr-defined]
	bpy.app.handlers.save_pre.append(_remember_places_before_save)
	bpy.app.handlers.depsgraph_update_post.append(_remember_places_after_move)
	bpy.app.handlers.save_post.append(_write_copy_after_save)

	# Anything that may change the snags or where their objects are: the viewport reads them again
	for handlers in _FORGETTING:
		handlers.append(_forget_shown)


def unregister() -> None:
	"""Undo ``register``; the scene data stays in the files."""

	for handlers in _FORGETTING:
		handlers.remove(_forget_shown)

	SnagStore.forget()
	bpy.app.handlers.save_post.remove(_write_copy_after_save)
	bpy.app.handlers.depsgraph_update_post.remove(_remember_places_after_move)
	bpy.app.handlers.save_pre.remove(_remember_places_before_save)
	del bpy.types.Scene.snagtag  # type: ignore[attr-defined]

	for cls in reversed(CLASSES):
		bpy.utils.unregister_class(cls)
