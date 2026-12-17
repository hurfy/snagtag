"""The agent's API, called from ``execute_blender_code`` of the official Blender MCP server.

Answers are short text by default; refused requests raise ``SnagError`` with a sentence that says what to do.
"""

from collections.abc import Iterable

import bpy
from mathutils import Vector

from ..core import Author, Entry, Perspective, Snag, SnagNumber, Status, Viewpoint
from ..shots import SnagShot
from ..storage import SnagStore
from ..viewport.geometry import ViewGeometry
from ..viewport.placement import SnagPlacement

_REFERENCE = """\
Snagtag: the user's review snags in this file, S1, S2, ... You answer them as the agent.

import snagtag
snagtag.find(status=None, scene=None, limit=20)
	Snags of a scene: number, status, title, objects, thread length.
	Default: every status but closed, in the current scene. status: one name or a list.
snagtag.get(snag, detail=False)
	One snag with its thread. snag: "S3" or 3.
	detail=True adds the viewpoint, the anchor object, the strokes in world coordinates and the time of each entry.
snagtag.show(snag, orbit=0)
	Draw the snag's viewpoint with its drawing off screen and return the PNG path; read the image to see it.
	orbit: degrees to turn the view around the drawing, to look from the side. The user's view stays.
snagtag.update(snag, status=None, message=None)
	Change the status and/or answer in the thread, in one call; Ctrl+Z undoes it.

Statuses. You set:
	wip       you take the snag into work
	question  you need the user's answer before you go on
	waiting   done, or no longer applies: the user checks it
The user sets open (made, or returned after a check) and closed (accepted), and makes or deletes snags.
The usual path: open -> wip -> waiting -> closed, with wip -> question -> wip and waiting -> open.
"""


class AgentApi:
	"""Finds, reads and answers snags on behalf of the agent."""

	_ACTIVE = tuple(status for status in Status if status is not Status.CLOSED)

	def __init__(self) -> None:
		self._store = SnagStore()

	def find(self, status: str | Iterable[str] | None = None, scene: str | None = None, limit: int = 20) -> str:
		"""List the snags of a scene, one line each.

		Parameters
		----------
		status : str or iterable of str, optional
			Status names to list; every status but closed by default.
		scene : str, optional
			Scene name; the current scene by default.
		limit : int, optional
			Most lines to list; the last line says how many more there are.
		"""

		statuses = self._statuses(status)
		target = self._store.scene(scene)
		snags = [snag for snag in self._store.snags(target) if snag.status in statuses]
		names = ", ".join(statuses)

		if not snags:
			return f"No snags in scene '{target.name}' with status {names}."

		lines = [f"{self._count(len(snags), 'snag', 'snags')} in scene '{target.name}' ({names}):"]
		lines += [self._line(snag) for snag in snags[:limit]]

		if len(snags) > limit:
			lines.append(f"... {len(snags) - limit} more: find(limit={len(snags)})")

		return "\n".join(lines)

	def get(self, snag: str | int, detail: bool = False) -> str:
		"""Show one snag with its thread.

		Parameters
		----------
		snag : str or int
			``"S3"`` or ``3``.
		detail : bool, optional
			Add the time of each thread entry.
		"""

		found = self._store.load(SnagNumber.parse(snag))
		lines = [f"{found.name} {found.status} {self._title(found)} in scene '{found.scene}' | {self._objects(found)}"]

		if detail:
			lines += self._drawing(found)

		lines.append("thread:")

		if not found.thread:
			lines.append("  empty")

		lines += [f"  {self._entry(entry, detail)}" for entry in found.thread]
		return "\n".join(lines)

	def update(self, snag: str | int, status: str | None = None, message: str | None = None) -> str:
		"""Change the status and add a message in one thread entry; Ctrl+Z undoes it.

		Parameters
		----------
		snag : str or int
			``"S3"`` or ``3``.
		status : str, optional
			``wip``, ``question`` or ``waiting``; only the user sets open and closed.
		message : str, optional
			The answer for the thread.
		"""

		found = self._store.load(SnagNumber.parse(snag))
		before = found.status
		new_status = Status.parse(status) if status is not None else None

		found.change(Author.AGENT, Entry.now(), new_status, message or "")
		self._store.save(found)
		bpy.ops.ed.undo_push(message=f"Snagtag: {found.name}")

		verb = "stays" if found.status == before else "is"
		return (
			f"{found.name} {verb} {found.status}; the thread has {self._count(len(found.thread), 'entry', 'entries')}"
		)

	def show(self, snag: str | int, orbit: float = 0.0) -> str:
		"""Draw the snag's viewpoint with its drawing off screen and return the PNG path; the user's view stays.

		Parameters
		----------
		snag : str or int
			``"S3"`` or ``3``.
		orbit : float, optional
			Degrees to turn the view around the drawing, about the world Z axis.
		"""

		return SnagShot().take(self._store.load(SnagNumber.parse(snag)), orbit)

	def help(self) -> None:
		"""Print a short reference of the API."""

		print(_REFERENCE)

	def _statuses(self, status: str | Iterable[str] | None) -> tuple[Status, ...]:
		if status is None:
			return self._ACTIVE

		names = [status] if isinstance(status, str) else list(status)
		return tuple(Status.parse(name) for name in names)

	def _line(self, snag: Snag) -> str:
		thread = self._count(len(snag.thread), "entry", "entries")
		return f"{snag.name} {snag.status} {self._title(snag)} | {self._objects(snag)} | {thread}"

	def _drawing(self, snag: Snag) -> list[str]:
		if snag.viewpoint is None:
			return ["drawing: none"]

		lines = [f"viewpoint: {self._viewpoint(snag.viewpoint)}"]
		lines.append(f"anchor: {snag.anchor}; the strokes follow it" if snag.anchor else "anchor: none")
		lines.append("strokes, world coordinates:")

		for number, (points, thickness) in enumerate(SnagPlacement(snag).strokes(), 1):
			count = self._count(len(points), "point", "points")
			ends = f"at {self._vector(points[0])}"

			if len(points) > 1:
				ends = f"from {self._vector(points[0])} to {self._vector(points[-1])}"

			lines.append(f"  {number}: {count}, {thickness:g} px, {ends}")

		return lines

	def _viewpoint(self, viewpoint: Viewpoint) -> str:
		eye = ViewGeometry(viewpoint).view_matrix.inverted().translation
		target = Vector(viewpoint.location)
		width, height = viewpoint.size

		if viewpoint.perspective is Perspective.CAMERA:
			view = f"camera, eye {self._vector(eye)}, {width}x{height} px"
		else:
			lens = f", lens {viewpoint.lens:g} mm" if viewpoint.perspective is Perspective.PERSP else ""
			view = f"{viewpoint.perspective}, eye {self._vector(eye)} looking at {self._vector(target)}{lens}"
			view += f", {width}x{height} px"

		if viewpoint.local_view:
			view += f"; local view: {', '.join(viewpoint.local_view)}"

		return view

	@staticmethod
	def _vector(vector: Vector) -> str:
		return "(" + ", ".join(f"{round(value, 3) + 0.0:g}" for value in (vector.x, vector.y, vector.z)) + ")"

	@staticmethod
	def _title(snag: Snag) -> str:
		return f'"{snag.title}"' if snag.title else "(no title)"

	@staticmethod
	def _objects(snag: Snag) -> str:
		return ", ".join(snag.objects) or "no objects"

	@staticmethod
	def _entry(entry: Entry, detail: bool) -> str:
		who = f"{entry.author} -> {entry.status}" if entry.status else str(entry.author)
		text = f"{who}: {entry.text}" if entry.text else who
		return f"{entry.time} {text}" if detail else text

	@staticmethod
	def _count(number: int, one: str, many: str) -> str:
		return f"{number} {one if number == 1 else many}"


_api = AgentApi()

find = _api.find
get = _api.get
update = _api.update
show = _api.show
help = _api.help
