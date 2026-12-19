"""The overlay and drawing tool must stay responsive in a large Local View."""

from types import SimpleNamespace

import bpy
import pytest
from mathutils import Vector

import snagtag
from snagtag.chat import ChatWindow, SNAGTAG_OT_chat
from snagtag.core import ChatDraft, Snag
from snagtag.drawing import SnagDrawing
from snagtag.storage import SnagStore
from snagtag.viewport import ViewpointReader
from snagtag.viewport.cover import CoverMemory
from snagtag.viewport.surfaces import SeenSurfaces


def test_closed_snags_are_skipped_before_requesting_the_viewpoint(make_snag) -> None:
	make_snag("Done")
	snagtag.update(1, status="closed")
	store = SnagStore()

	assert store.shown(bpy.context.scene) == []
	assert store.load(1).gist == "Done"


def test_repeated_draw_passes_share_the_isolated_objects_until_a_change() -> None:
	reads = []
	obj = SimpleNamespace(name="Box", local_view_get=lambda space: reads.append(True) or True)
	layer = SimpleNamespace(objects=[obj], as_pointer=lambda: 10)
	space = SimpleNamespace(local_view=SimpleNamespace(as_pointer=lambda: 21), as_pointer=lambda: 20)

	for _ in range(4):
		assert ViewpointReader(space, None)._isolated(layer) == ("Box",)

	assert len(reads) == 1

	obj.name = "Renamed"
	CoverMemory.forget()

	assert ViewpointReader(space, None)._isolated(layer) == ("Renamed",)

	space.local_view = None
	assert ViewpointReader(space, None)._isolated(layer) == ()


def test_an_orbit_queued_after_enter_preserves_the_new_chat() -> None:
	window = ChatWindow(Snag(4, "Scene"), ChatDraft(), 1, (1000, 800))
	closed = []
	operator = SimpleNamespace(
		_region=SimpleNamespace(x=0, y=0),
		_closed=False,
		_exists=lambda: True,
		_PASSING=SNAGTAG_OT_chat._PASSING,
		_CLICKS=SNAGTAG_OT_chat._CLICKS,
		_WHEEL=SNAGTAG_OT_chat._WHEEL,
		_close=lambda: closed.append(True),
		window=lambda context: window,
	)
	operator._click = lambda *args: SNAGTAG_OT_chat._click(operator, *args)

	for value in ("PRESS", "RELEASE"):
		event = SimpleNamespace(type="MIDDLEMOUSE", value=value, mouse_x=440, mouse_y=400)
		assert "PASS_THROUGH" in SNAGTAG_OT_chat.modal(operator, None, event)

	assert not closed


def test_many_points_on_isolated_geometry_do_not_cast_per_point_against_the_scene(plane, top_view) -> None:
	mesh = plane.data

	for i in range(270):
		part = bpy.data.objects.new("Part", mesh)
		part.location.x = 100 + i
		bpy.context.scene.collection.objects.link(part)

	bpy.context.view_layer.update()
	view = top_view(local_view=tuple(obj.name for obj in bpy.context.scene.objects))
	scene = bpy.context.scene
	casts = []

	def count(*args, **kwargs):
		casts.append(True)
		return scene.ray_cast(*args, **kwargs)

	draw = SnagDrawing(SimpleNamespace(cursor=scene.cursor, ray_cast=count))
	draw.add_stroke(view, [(98 + i / 32, 50) for i in range(128)])
	draw.scene = scene
	snag = draw.finish()

	assert snag.objects == [plane.name]
	assert len(snag.strokes[0].points) == 128
	assert snag.viewpoint.local_view == view.local_view
	assert len(casts) < 4


def test_index_matches_native_rays_after_moves_and_visibility_changes(plane, monkeypatch) -> None:
	monkeypatch.setattr(SeenSurfaces, "_INDEX_THRESHOLD", 0)
	bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 2))
	box = bpy.context.active_object
	box.scale = (-0.5, 1.8, 0.6)
	box.rotation_euler = (0.25, 0.5, 0.2)
	scene = bpy.context.scene
	origin, down = Vector((0, 0, 10)), Vector((0, 0, -1))

	def surfaces(isolated=()):
		return SeenSurfaces(scene, bpy.context.evaluated_depsgraph_get(), isolated)

	fast = surfaces()
	native = surfaces()
	native._use_index = False

	for x in (-0.8, -0.15, 0.0, 0.35, 0.7):
		start = origin + Vector((x, 0, 0))
		a, b = fast.hit(start, down), native.hit(start, down)

		assert a[1] == b[1]
		assert tuple(a[0]) == pytest.approx(tuple(b[0]), abs=1e-5)

	assert fast.hit(origin, down, 5) is None
	assert fast.hit(origin, down, 9)[1] == box
	assert surfaces((plane.name,)).hit(origin, down)[1] == plane

	box.display_type = "WIRE"
	assert surfaces().hit(origin, down)[1] == plane

	box.display_type = "SOLID"
	box.location.x = 5
	bpy.context.view_layer.update()

	assert surfaces().hit(origin, down)[1] == plane
	assert surfaces().hit(Vector((5, 0, 10)), down)[1] == box


def test_local_view_storage_tracks_object_renames_for_a_large_selection(plane, top_view) -> None:
	objects = [plane]

	for _ in range(24):
		obj = bpy.data.objects.new("Part", None)
		bpy.context.scene.collection.objects.link(obj)
		objects.append(obj)

	view = top_view(local_view=tuple(obj.name for obj in objects))
	store = SnagStore()
	snag = store.add(bpy.context.scene, [], [view])
	plane.name = "Renamed"

	assert store.load(snag.number).viewpoint.local_view == ("Renamed", *view.local_view[1:])
