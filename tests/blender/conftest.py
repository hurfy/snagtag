"""Snagtag registered in a background Blender, a fresh empty file for every test."""

from collections.abc import Iterator

import bpy
import pytest
from mathutils import Matrix

import snagtag
from snagtag.core import Author, Entry, Perspective, Viewpoint
from snagtag.storage import SnagStore


@pytest.fixture(scope="session", autouse=True)
def registered() -> Iterator[None]:
	snagtag.register()
	yield
	snagtag.unregister()


@pytest.fixture(autouse=True)
def empty_file() -> None:
	bpy.ops.wm.read_homefile(use_empty=True)


class SnagMaker:
	"""Makes snags the way the drawing tool will, until the tool exists."""

	def __call__(self, message: str = "", objects: tuple[str, ...] = (), scene: bpy.types.Scene | None = None) -> str:
		scene = scene or bpy.context.scene

		for name in objects:
			if name not in bpy.data.objects:
				scene.collection.objects.link(bpy.data.objects.new(name, None))

		store = SnagStore()
		snag = store.add(scene, [bpy.data.objects[name] for name in objects])

		# The first message says what the snag is about
		if message:
			snag.change(Author.USER, Entry.now(), None, message)
			store.save(snag)

		bpy.ops.ed.undo_push(message=f"Make {snag.name}")
		return snag.name


@pytest.fixture
def make_snag() -> SnagMaker:
	return SnagMaker()


class ViewMaker:
	"""Viewpoints of a viewport that looks straight down at the origin, as the drawing tool reads them."""

	def __call__(
		self, height: float = 10.0, size: tuple[int, int] = (200, 100), local_view: tuple[str, ...] = ()
	) -> Viewpoint:
		width, tall = size
		near, far, lens = 0.01, 1000.0, 50.0

		# Blender's viewport lens sees 72 mm of sensor across the wider side
		focal = 2.0 * lens / 72.0
		x_scale, y_scale = (focal, focal * width / tall) if width >= tall else (focal * tall / width, focal)

		view = Matrix.Translation((0.0, 0.0, -height))
		window = Matrix((
			(x_scale, 0.0, 0.0, 0.0),
			(0.0, y_scale, 0.0, 0.0),
			(0.0, 0.0, (far + near) / (near - far), 2.0 * far * near / (near - far)),
			(0.0, 0.0, -1.0, 0.0),
		))

		return Viewpoint(
			perspective=Perspective.PERSP,
			location=(0.0, 0.0, 0.0),
			rotation=(1.0, 0.0, 0.0, 0.0),
			distance=height,
			lens=lens,
			view_matrix=tuple(value for row in view for value in row),
			window_matrix=tuple(value for row in window for value in row),
			size=size,
			local_view=local_view,
		)


@pytest.fixture
def top_view() -> ViewMaker:
	return ViewMaker()


@pytest.fixture
def plane() -> bpy.types.Object:
	"""A 2 m plane at the origin, facing up."""

	bpy.ops.mesh.primitive_plane_add(size=2.0)
	obj: bpy.types.Object = bpy.context.active_object
	obj.name = "Plane"
	return obj
