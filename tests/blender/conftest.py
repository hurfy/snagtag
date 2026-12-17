"""Snagtag registered in a background Blender, a fresh empty file for every test."""

from collections.abc import Iterator

import bpy
import pytest

import snagtag
from snagtag.store import SnagStore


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

	def __call__(self, title: str = "", objects: tuple[str, ...] = (), scene: bpy.types.Scene | None = None) -> str:
		scene = scene or bpy.context.scene

		for name in objects:
			if name not in bpy.data.objects:
				scene.collection.objects.link(bpy.data.objects.new(name, None))

		snag = SnagStore().add(scene, title, [bpy.data.objects[name] for name in objects])
		bpy.ops.ed.undo_push(message=f"Make {snag.name}")
		return snag.name


@pytest.fixture
def make_snag() -> SnagMaker:
	return SnagMaker()
