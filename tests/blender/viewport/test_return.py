"""Badge jumps when the layer contains many hidden objects."""

from dataclasses import replace
from types import SimpleNamespace

import bpy
import pytest
from mathutils import Matrix

from snagtag.core import Perspective
from snagtag.storage import SnagStore
from snagtag.viewport import LocalViewSwitch
from snagtag.viewport.geometry import ViewGeometry
from snagtag.viewport.jump import SNAGTAG_OT_jump
from snagtag.viewport.reader import ViewpointReader


def test_jump_selects_the_same_ticket_in_the_sidebar(top_view) -> None:
	scene = bpy.context.scene
	store = SnagStore()
	store.add(scene, [], [top_view()])
	second = store.add(scene, [], [top_view(height=6.0)])
	panel = scene.snagtag_panel
	assert panel.active_index == 0

	context = SimpleNamespace(
		scene=scene,
		view_layer=bpy.context.view_layer,
		space_data=SimpleNamespace(local_view=None),
		region_data=SimpleNamespace(),
		preferences=None,
	)
	jump = SimpleNamespace(snag=second.number, view=0)

	assert SNAGTAG_OT_jump.invoke(jump, context, None) == {"FINISHED"}
	assert context.region_data.view_distance == 6.0
	assert scene.snagtag.snags[panel.active_index].number == second.number


def test_jump_keeps_hidden_members_isolated_without_changing_the_selection() -> None:
	local = SimpleNamespace(as_pointer=lambda: 1)
	space = SimpleNamespace(local_view=local, as_pointer=lambda: 2)
	members = {"Visible"}
	changes = []

	def part(name, visible):
		def assign(space, value):
			changes.append((name, value))

			if value:
				members.add(name)
			else:
				members.remove(name)

		return SimpleNamespace(
			name=name, visible_get=lambda: visible, local_view_get=lambda space: name in members, local_view_set=assign
		)

	class LayerObjects(list):
		def get(self, key):
			raise AssertionError("a jump must not perform one layer search per object")

	layer = SimpleNamespace(objects=LayerObjects([part("Visible", True), part("Hidden", False)]), as_pointer=lambda: 3)
	ctx = SimpleNamespace(space_data=space, view_layer=layer, region=None)
	ViewpointReader.forget()
	switch = LocalViewSwitch(ctx)

	switch.switch(("Visible", "Hidden"))
	assert members == {"Visible", "Hidden"}
	assert switch.isolated() == members

	switch.switch(("Hidden", "Visible"))
	assert changes == [("Hidden", True)]

	switch.switch(("Visible",))
	assert changes[-1] == ("Hidden", False)
	assert switch.isolated() == {"Visible"}

	ViewpointReader.forget()


def test_deleted_part_does_not_prevent_a_jump_to_the_remaining_drawing(plane, top_view) -> None:
	spare = bpy.data.objects.new("Spare", None)
	bpy.context.scene.collection.objects.link(spare)
	view = top_view(local_view=(plane.name, spare.name))
	store = SnagStore()
	snag = store.add(bpy.context.scene, [plane], [view])

	bpy.data.objects.remove(spare, do_unlink=True)

	assert store.load(snag.number).view_of(top_view(local_view=(plane.name,))) == 0


def test_projection_stays_on_the_pixel_far_from_the_origin(top_view) -> None:
	view = top_view(height=8.0, size=(2100, 1268))
	rotation = Matrix.Rotation(0.7, 4, "Y") @ Matrix.Rotation(0.4, 4, "Z")
	world = Matrix.Translation((81.33, 1.42, 49.19)) @ rotation
	view = replace(view, view_matrix=ViewGeometry.values(world.inverted()), perspective=Perspective.PERSP)
	geometry = ViewGeometry(view)

	for pixel in [(100, 100), (1025, 745), (1750, 938)]:
		origin, direction = geometry.ray(pixel)

		for distance in (2, 8, 50):
			assert geometry.pixel(origin + direction * distance) == pytest.approx(pixel, abs=0.035)
