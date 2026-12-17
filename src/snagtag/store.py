"""Snags kept in the scene data of the open file, so they save with the .blend and follow undo."""

from typing import Any

import bpy
from bpy.app.handlers import persistent
from bpy.props import CollectionProperty, EnumProperty, IntProperty, PointerProperty, StringProperty

from .model import Author, Entry, Snag, SnagCopy, SnagError, Status


class SnagEntryData(bpy.types.PropertyGroup):
	"""One thread entry; an empty status means the status stayed."""

	author: StringProperty()  # type: ignore[valid-type]
	time: StringProperty()  # type: ignore[valid-type]
	text: StringProperty()  # type: ignore[valid-type]
	status: StringProperty()  # type: ignore[valid-type]


class SnagObjectData(bpy.types.PropertyGroup):
	"""An object the snag covers; ``name`` keeps its last known name for when it is deleted."""

	object: PointerProperty(type=bpy.types.Object)  # type: ignore[valid-type]


class SnagData(bpy.types.PropertyGroup):
	"""One snag in the scene data."""

	number: IntProperty()  # type: ignore[valid-type]
	title: StringProperty()  # type: ignore[valid-type]
	status: EnumProperty(items=[(status.value, status.value, "") for status in Status])  # type: ignore[valid-type]
	objects: CollectionProperty(type=SnagObjectData)  # type: ignore[valid-type]
	thread: CollectionProperty(type=SnagEntryData)  # type: ignore[valid-type]


class SceneSnagsData(bpy.types.PropertyGroup):
	"""The snags of one scene and the highest number it ever gave."""

	snags: CollectionProperty(type=SnagData)  # type: ignore[valid-type]
	last_number: IntProperty()  # type: ignore[valid-type]


class SnagStore:
	"""Reads and writes the snags of the open file.

	Numbers are unique in the file: a new snag takes the highest number any scene ever gave plus one, so a deleted
	snag's number is not given again.
	"""

	def scene(self, name: str | None = None) -> bpy.types.Scene:
		"""Return the scene called ``name``, the current one for None.

		Raises
		------
		SnagError
			When no scene has this name; the text lists the scenes.
		"""

		if name is None:
			current = bpy.context.scene

			if current is None:
				raise SnagError("No current scene: pass scene= with a scene name")

			return current

		for scene in self._scenes():
			if scene.name == name:
				return scene

		names = ", ".join(f"'{scene.name}'" for scene in self._scenes())
		raise SnagError(f"No scene '{name}': scenes are {names}")

	def add(self, scene: bpy.types.Scene, title: str, objects: list[bpy.types.Object]) -> Snag:
		"""Make an open snag in ``scene``.

		Parameters
		----------
		scene : bpy.types.Scene
			The scene the snag belongs to.
		title : str
			The label text, may be empty.
		objects : list of bpy.types.Object
			The objects the snag covers; the snag follows them when they are renamed.
		"""

		scenes = self._scenes()
		number = max(self._data(other).last_number for other in scenes) + 1

		for other in scenes:
			self._data(other).last_number = number

		data = self._data(scene).snags.add()
		data.number = number
		data.title = title
		data.status = Status.OPEN.value

		for obj in objects:
			ref = data.objects.add()
			ref.object = obj
			ref.name = obj.name

		return self._snag(scene, data)

	def snags(self, scene: bpy.types.Scene) -> list[Snag]:
		"""Return the snags of ``scene`` in number order."""

		return sorted((self._snag(scene, data) for data in self._data(scene).snags), key=lambda snag: snag.number)

	def all(self) -> list[Snag]:
		"""Return the snags of every scene in number order."""

		snags = (snag for scene in self._scenes() for snag in self.snags(scene))
		return sorted(snags, key=lambda snag: snag.number)

	def load(self, number: int) -> Snag:
		"""Return snag ``number`` from whichever scene holds it.

		Raises
		------
		SnagError
			When no scene, or more than one, holds the number.
		"""

		scene, data = self._find(number)
		return self._snag(scene, data)

	def save(self, snag: Snag) -> None:
		"""Write the status, title and new thread entries of ``snag`` back to the scene data."""

		_, data = self._find(snag.number)
		data.title = snag.title
		data.status = snag.status.value

		for ref in data.objects:
			if ref.object is not None:
				ref.name = ref.object.name

		for entry in snag.thread[len(data.thread) :]:
			item = data.thread.add()
			item.author = entry.author.value
			item.time = entry.time
			item.text = entry.text
			item.status = entry.status.value if entry.status else ""

	def delete(self, number: int) -> None:
		"""Remove snag ``number``; its number is not given again."""

		scene, data = self._find(number)
		snags = self._data(scene).snags
		snags.remove(list(snags).index(data))

	def write_copy(self, blend_path: str) -> None:
		"""Write the copy beside the saved .blend; an unsaved file gets none."""

		path = SnagCopy.path_for(blend_path)

		if path is not None:
			SnagCopy.write(path, self.all())

	def _find(self, number: int) -> tuple[bpy.types.Scene, SnagData]:
		found = [(scene, data) for scene in self._scenes() for data in self._data(scene).snags if data.number == number]

		if not found:
			raise SnagError(f"No snag S{number} in this file; find() lists the snags of a scene")

		if len(found) > 1:
			names = " and ".join(f"'{scene.name}'" for scene, _ in found)
			raise SnagError(
				f"S{number} is in scenes {names}, copies of one scene: ask the user to delete the extra snag"
			)

		return found[0]

	@staticmethod
	def _scenes() -> list[bpy.types.Scene]:
		# fake-bpy-module 5.1 does not type BlendDataScenes as a collection
		scenes: Any = bpy.data.scenes
		return list(scenes)

	@staticmethod
	def _data(scene: bpy.types.Scene) -> SceneSnagsData:
		data: SceneSnagsData = scene.snagtag  # type: ignore[attr-defined]
		return data

	@staticmethod
	def _snag(scene: bpy.types.Scene, data: SnagData) -> Snag:
		return Snag(
			number=data.number,
			title=data.title,
			scene=scene.name,
			objects=[ref.object.name if ref.object else ref.name for ref in data.objects],
			status=Status(data.status),
			thread=[
				Entry(Author(item.author), item.time, item.text, Status(item.status) if item.status else None)
				for item in data.thread
			],
		)


@persistent
def _write_copy_after_save(filepath: str, *_args: object) -> None:
	# Save Copy passes the copy's path while bpy.data.filepath stays the open file's
	SnagStore().write_copy(filepath)


_CLASSES = (SnagEntryData, SnagObjectData, SnagData, SceneSnagsData)


def register() -> None:
	"""Register the scene data and the copy written on save."""

	for cls in _CLASSES:
		bpy.utils.register_class(cls)

	bpy.types.Scene.snagtag = PointerProperty(type=SceneSnagsData)  # type: ignore[attr-defined]
	bpy.app.handlers.save_post.append(_write_copy_after_save)


def unregister() -> None:
	"""Undo ``register``; the scene data stays in the files."""

	bpy.app.handlers.save_post.remove(_write_copy_after_save)
	del bpy.types.Scene.snagtag  # type: ignore[attr-defined]

	for cls in reversed(_CLASSES):
		bpy.utils.unregister_class(cls)
