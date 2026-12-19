"""Translate strokes and viewpoints between Blender scene data and plain Snagtag values."""

from collections.abc import Sequence
from typing import Any

import bpy

from ..core import Perspective, Stroke, Viewpoint
from .data import SnagData, SnagViewData


def write_drawing(data: SnagData, views: Sequence[Viewpoint], strokes: Sequence[Stroke]) -> None:
	"""Replace all views together so each stroke refers to the same view after a save."""

	data.viewpoint.drawn = False
	data.viewpoint.local_view.clear()
	data.views.clear()
	data.strokes.clear()

	# Blender searches by name linearly. Share one lookup across large Local Views.
	objects: Any = bpy.data.objects

	if sum(len(view.local_view) for view in views) > 16:
		objects = {obj.name: obj for obj in objects}

	for view in views:
		_write_viewpoint(data.views.add(), view, objects)

	for stroke in strokes:
		item = data.strokes.add()
		item.thickness = stroke.thickness
		item.view = stroke.view

		for point in stroke.points:
			item.points.add().co = point


def _write_viewpoint(data: SnagViewData, viewpoint: Viewpoint, objects: Any) -> None:
	data.drawn = True
	data.perspective = viewpoint.perspective.value
	data.location = viewpoint.location
	data.rotation = viewpoint.rotation
	data.distance = viewpoint.distance
	data.lens = viewpoint.lens
	data.view_matrix = viewpoint.view_matrix
	data.window_matrix = viewpoint.window_matrix
	data.size = viewpoint.size

	for name in viewpoint.local_view:
		obj = objects.get(name)

		if obj is None:
			continue

		ref = data.local_view.add()
		ref.object = obj
		ref.name = name


def read_views(data: SnagData) -> list[Viewpoint]:
	"""Read both current drawings and the single viewpoint in older files."""

	if data.views:
		return [_viewpoint(view) for view in data.views]

	return [_viewpoint(data.viewpoint)] if data.viewpoint.drawn else []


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


def read_strokes(data: SnagData) -> list[Stroke]:
	"""Keep the point order and the view index of every stroke."""

	return [
		Stroke(tuple((x, y, z) for x, y, z in (point.co for point in line.points)), line.thickness, line.view)
		for line in data.strokes
	]
