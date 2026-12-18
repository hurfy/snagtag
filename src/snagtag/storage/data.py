"""The snag data kept in each scene, saved with the .blend and following undo."""

import bpy
from bpy.props import (
	BoolProperty,
	CollectionProperty,
	EnumProperty,
	FloatProperty,
	FloatVectorProperty,
	IntProperty,
	IntVectorProperty,
	PointerProperty,
	StringProperty,
)

from ..core import Status


class SnagEntryData(bpy.types.PropertyGroup):
	"""One thread entry; an empty status means the status stayed."""

	author: StringProperty()  # type: ignore[valid-type]
	time: StringProperty()  # type: ignore[valid-type]
	text: StringProperty()  # type: ignore[valid-type]
	status: StringProperty()  # type: ignore[valid-type]


class SnagObjectData(bpy.types.PropertyGroup):
	"""An object the snag covers; ``name`` and ``matrix`` keep its last known name and place for when it is gone."""

	object: PointerProperty(type=bpy.types.Object)  # type: ignore[valid-type]
	matrix: FloatVectorProperty(size=16)  # type: ignore[valid-type]


class SnagPointData(bpy.types.PropertyGroup):
	"""One point of a stroke."""

	co: FloatVectorProperty(size=3)  # type: ignore[valid-type]


class SnagStrokeData(bpy.types.PropertyGroup):
	"""One stroke: its points, width and the snag's view it was drawn from."""

	thickness: FloatProperty()  # type: ignore[valid-type]
	view: IntProperty()  # type: ignore[valid-type]
	points: CollectionProperty(type=SnagPointData)  # type: ignore[valid-type]


class SnagViewData(bpy.types.PropertyGroup):
	"""The viewpoint of a drawn snag; ``drawn`` is off for a snag made without drawing."""

	drawn: BoolProperty()  # type: ignore[valid-type]
	perspective: StringProperty()  # type: ignore[valid-type]
	location: FloatVectorProperty(size=3)  # type: ignore[valid-type]
	rotation: FloatVectorProperty(size=4)  # type: ignore[valid-type]
	distance: FloatProperty()  # type: ignore[valid-type]
	lens: FloatProperty()  # type: ignore[valid-type]
	view_matrix: FloatVectorProperty(size=16)  # type: ignore[valid-type]
	window_matrix: FloatVectorProperty(size=16)  # type: ignore[valid-type]
	size: IntVectorProperty(size=2)  # type: ignore[valid-type]
	local_view: CollectionProperty(type=SnagObjectData)  # type: ignore[valid-type]


class SnagData(bpy.types.PropertyGroup):
	"""One snag in the scene data."""

	number: IntProperty()  # type: ignore[valid-type]
	# The label of snags kept before the first message said what a snag is about; read as that message
	title: StringProperty()  # type: ignore[valid-type]
	status: EnumProperty(items=[(status.value, status.value, "") for status in Status])  # type: ignore[valid-type]
	objects: CollectionProperty(type=SnagObjectData)  # type: ignore[valid-type]
	thread: CollectionProperty(type=SnagEntryData)  # type: ignore[valid-type]
	# The one view of snags kept before a snag could have several; read when ``views`` is empty
	viewpoint: PointerProperty(type=SnagViewData)  # type: ignore[valid-type]
	views: CollectionProperty(type=SnagViewData)  # type: ignore[valid-type]
	strokes: CollectionProperty(type=SnagStrokeData)  # type: ignore[valid-type]
	anchor: PointerProperty(type=SnagObjectData)  # type: ignore[valid-type]


class SceneSnagsData(bpy.types.PropertyGroup):
	"""The snags of one scene and the highest number it ever gave."""

	snags: CollectionProperty(type=SnagData)  # type: ignore[valid-type]
	last_number: IntProperty()  # type: ignore[valid-type]


CLASSES = (
	SnagEntryData,
	SnagObjectData,
	SnagPointData,
	SnagStrokeData,
	SnagViewData,
	SnagData,
	SceneSnagsData,
)
