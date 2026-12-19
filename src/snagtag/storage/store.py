"""Snags kept in the scene data of the open file, so they save with the .blend and follow undo."""

from collections.abc import Sequence
from typing import Any, ClassVar

import bpy

from ..core import Author, Entry, Perspective, Snag, SnagCopy, SnagError, Status, Stroke, Viewpoint
from ..core.view import Matrix4
from .data import SceneSnagsData, SnagData, SnagObjectData, SnagViewData


class SnagStore:
	"""Reads and writes the snags of the open file.

	Numbers are unique in the file: a new snag takes the highest number any scene ever gave plus one, so a deleted
	snag's number is not given again.

	The viewport reads the snags at every redraw: ``shown`` keeps what it read until the snags or the scene change.
	"""

	_shown: ClassVar[dict[int, list[Snag]]] = {}
	_read: ClassVar[dict[int, Snag]] = {}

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

	def add(
		self,
		scene: bpy.types.Scene,
		objects: Sequence[bpy.types.Object],
		views: Sequence[Viewpoint] = (),
		strokes: Sequence[Stroke] = (),
		anchor: bpy.types.Object | None = None,
	) -> Snag:
		"""Make an open snag in ``scene``.

		Parameters
		----------
		scene : bpy.types.Scene
			The scene the snag belongs to.
		objects : sequence of bpy.types.Object
			The objects the snag covers; the snag follows them when they are renamed.
		views : sequence of Viewpoint, optional
			The views the snag was drawn from; their Local View names must name objects of the file.
		strokes : sequence of Stroke, optional
			The drawing, in the local coordinates of ``anchor``, world coordinates without one.
		anchor : bpy.types.Object, optional
			The object the snag moves with.
		"""

		self.forget()
		scenes = self._scenes()
		number = max(self._data(other).last_number for other in scenes) + 1

		for other in scenes:
			self._data(other).last_number = number

		data = self._data(scene).snags.add()
		data.number = number
		data.status = Status.OPEN.value

		for obj in objects:
			self._link(data.objects.add(), obj)

		self._write_drawing(data, views, strokes, anchor)
		return self._snag(scene, data)

	def relocate(
		self,
		number: int,
		views: Sequence[Viewpoint],
		strokes: Sequence[Stroke],
		anchor: bpy.types.Object | None,
		objects: Sequence[bpy.types.Object],
	) -> Snag:
		"""Replace the drawing of snag ``number``: its views, strokes, anchor and covered objects.

		Parameters
		----------
		number : int
			The snag.
		views : sequence of Viewpoint
			The views to see the drawing from.
		strokes : sequence of Stroke
			The drawing, in the local coordinates of ``anchor``, world coordinates without one.
		anchor : bpy.types.Object or None
			The object the snag moves with from now on.
		objects : sequence of bpy.types.Object
			The objects the snag covers from now on.
		"""

		self.forget()
		scene, data = self._find(number)
		data.viewpoint.drawn = False
		data.viewpoint.local_view.clear()
		data.views.clear()
		data.objects.clear()

		for obj in objects:
			self._link(data.objects.add(), obj)

		data.strokes.clear()
		data.anchor.object = None
		data.anchor.name = ""
		self._write_drawing(data, views, strokes, anchor)
		return self._snag(scene, data)

	def remember_places(self, moved: set[str] | None = None) -> None:
		"""Keep where the anchors in their scenes are now, for the snag to stay there if the anchor is removed.

		Parameters
		----------
		moved : set of str, optional
			The names of the objects that moved; every anchor when not given.
		"""

		for scene in self._scenes():
			for data in self._data(scene).snags:
				if moved is None or data.anchor.name in moved:
					self._remember(scene, data.anchor)

	def snags(self, scene: bpy.types.Scene) -> list[Snag]:
		"""Return the snags of ``scene`` in number order."""

		return sorted((self._snag(scene, data) for data in self._data(scene).snags), key=lambda snag: snag.number)

	def shown(self, scene: bpy.types.Scene) -> list[Snag]:
		"""Read only active snags for the viewport. An archived drawing needs no projection or hit tests."""

		key = scene.as_pointer()

		if key not in self._shown:
			active = (data for data in self._data(scene).snags if data.status != Status.CLOSED.value)
			self._shown[key] = sorted((self._snag(scene, data) for data in active), key=lambda snag: snag.number)

		return self._shown[key]

	def preview(self, number: int) -> Snag:
		"""Return a read-only snapshot for an open chat. Writers always use a fresh copy from load."""

		if number not in self._read:
			self._read[number] = self.load(number)

		return self._read[number]

	@classmethod
	def forget(cls) -> None:
		"""Drop what ``shown`` read: a snag, an object or the file changed."""

		cls._shown.clear()
		cls._read.clear()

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
		"""Write the status and new thread entries of ``snag`` back to the scene data."""

		self.forget()
		scene, data = self._find(snag.number)
		previous = Status(data.status)
		data.status = snag.status.value
		self._remember(scene, data.anchor)

		for ref in data.objects:
			if ref.object is not None:
				ref.name = ref.object.name

		# The title of an older snag, read as its first message, becomes one
		if data.title:
			self._write_entry(data.thread.add(), snag.thread[0])
			data.thread.move(len(data.thread) - 1, 0)
			data.title = ""

		for entry in snag.thread[len(data.thread) :]:
			self._write_entry(data.thread.add(), entry)

		panel = getattr(scene, "snagtag_panel", None)
		if panel is not None and previous is not snag.status:
			panel.status_changed(self._data(scene).snags, snag.number, previous)

	@staticmethod
	def _write_entry(item: Any, entry: Entry) -> None:
		item.author = entry.author.value
		item.time = entry.time
		item.text = entry.text
		item.status = entry.status.value if entry.status else ""

	def delete(self, number: int) -> None:
		"""Remove snag ``number``; its number is not given again."""

		self.forget()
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

	@classmethod
	def _write_drawing(
		cls,
		data: SnagData,
		views: Sequence[Viewpoint],
		strokes: Sequence[Stroke],
		anchor: bpy.types.Object | None,
	) -> None:
		for view in views:
			cls._write_viewpoint(data.views.add(), view)

		for stroke in strokes:
			item = data.strokes.add()
			item.thickness = stroke.thickness
			item.view = stroke.view

			for point in stroke.points:
				item.points.add().co = point

		if anchor is not None:
			cls._link(data.anchor, anchor)

	@staticmethod
	def _link(ref: SnagObjectData, obj: bpy.types.Object) -> None:
		ref.object = obj
		ref.name = obj.name
		ref.matrix = SnagStore._world_matrix(obj)

	@staticmethod
	def _remember(scene: bpy.types.Scene, ref: SnagObjectData) -> None:
		if ref.object is not None and SnagStore._in_scene(scene, ref.object):
			ref.matrix = SnagStore._world_matrix(ref.object)

	@staticmethod
	def _in_scene(scene: bpy.types.Scene, obj: bpy.types.Object) -> bool:
		# fake-bpy-module 5.1 does not type SceneObjects as a collection
		objects: Any = scene.objects
		return bool(objects.get(obj.name) == obj)

	@staticmethod
	def _world_matrix(obj: bpy.types.Object) -> Matrix4:
		matrix = obj.matrix_world
		return tuple(matrix[row][column] for row in range(4) for column in range(4))

	@classmethod
	def _write_viewpoint(cls, data: SnagViewData, viewpoint: Viewpoint) -> None:
		data.drawn = True
		data.perspective = viewpoint.perspective.value
		data.location = viewpoint.location
		data.rotation = viewpoint.rotation
		data.distance = viewpoint.distance
		data.lens = viewpoint.lens
		data.view_matrix = viewpoint.view_matrix
		data.window_matrix = viewpoint.window_matrix
		data.size = viewpoint.size

		# fake-bpy-module 5.1 does not type BlendDataObjects as a collection
		objects: Any = bpy.data.objects

		# Looking up each name in BlendDataObjects scans the file repeatedly. An isolated
		# object only needs its reference and fallback name, never an anchor matrix.
		if len(viewpoint.local_view) > 16:
			objects = {obj.name: obj for obj in objects}

		for name in viewpoint.local_view:
			obj = objects.get(name)

			if obj is None:
				continue

			ref = data.local_view.add()
			ref.object = obj
			ref.name = name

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
	def entries(data: SnagData, latest: int | None = None) -> list[Entry]:
		"""Read just the requested thread entries. The old title precedes all stored messages."""

		start = max(0, len(data.thread) - latest) if latest is not None else 0
		thread = [
			Entry(Author(item.author), item.time, item.text, Status(item.status) if item.status else None)
			for item in (data.thread[start:] if start else data.thread)
		]

		if data.title and (latest is None or latest > len(data.thread)):
			thread.insert(0, Entry(Author.USER, thread[0].time if thread else Entry.now(), data.title))
		return thread

	@staticmethod
	def _snag(scene: bpy.types.Scene, data: SnagData) -> Snag:
		return Snag(
			number=data.number,
			scene=scene.name,
			objects=[SnagStore._name(ref) for ref in data.objects],
			status=Status(data.status),
			thread=SnagStore.entries(data),
			views=SnagStore._views(data),
			strokes=[SnagStore._stroke(stroke) for stroke in data.strokes],
			anchor=SnagStore._name(data.anchor) if data.anchor.name else None,
			orphan=SnagStore.orphan(scene, data.anchor),
			anchor_matrix=SnagStore._anchor_matrix(data.anchor),
		)

	@staticmethod
	def orphan(scene: bpy.types.Scene, ref: SnagObjectData) -> bool:
		return bool(ref.name) and (ref.object is None or not SnagStore._in_scene(scene, ref.object))

	@staticmethod
	def _anchor_matrix(ref: SnagObjectData) -> Matrix4 | None:
		if ref.object is not None:
			return SnagStore._world_matrix(ref.object)

		return tuple(ref.matrix) if ref.name else None

	@staticmethod
	def _name(ref: SnagObjectData) -> str:
		return ref.object.name if ref.object else ref.name

	@staticmethod
	def _views(data: SnagData) -> list[Viewpoint]:
		if data.views:
			return [SnagStore._viewpoint(view) for view in data.views]

		return [SnagStore._viewpoint(data.viewpoint)] if data.viewpoint.drawn else []

	@staticmethod
	def _viewpoint(data: SnagViewData) -> Viewpoint:
		x, y, z = data.location
		w, i, j, k = data.rotation
		width, height = data.size

		return Viewpoint(
			perspective=Perspective(data.perspective),
			location=(x, y, z),
			rotation=(w, i, j, k),
			distance=data.distance,
			lens=data.lens,
			view_matrix=tuple(data.view_matrix),
			window_matrix=tuple(data.window_matrix),
			size=(width, height),
			# Deleted members cannot be restored by a jump and would prevent a match.
			local_view=tuple(obj.name for ref in data.local_view if (obj := ref.object) is not None),
		)

	@staticmethod
	def _stroke(data: Any) -> Stroke:
		return Stroke(tuple((x, y, z) for x, y, z in (point.co for point in data.points)), data.thickness, data.view)
