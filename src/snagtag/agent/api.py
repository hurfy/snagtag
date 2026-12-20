"""The agent's API, called through ``execute_blender_code`` in Blender.

Answers are short text by default; refused requests raise ``SnagError`` with a sentence that says what to do.
"""

from collections.abc import Iterable

import bpy
from mathutils import Vector

from ..core import Author, Entry, Perspective, Snag, SnagError, SnagNumber, Status, Viewpoint
from ..shots import SnagShot
from ..storage import SnagStore
from ..viewport.geometry import ViewGeometry
from ..viewport.placement import SnagPlacement
from .move import SnagMove, Target

_REFERENCE = """\
Snagtag: the user's review snags in this file, S1, S2, ... You answer them as the agent.
MCP connections to this Blender session share threads. Send each reply once.

import snagtag
print(snagtag.find())  # Print return values so either MCP server can show them.

snagtag.find(status=None, scene=None, limit=20)
	Snags of a scene: number, status, the first line of the first message, objects, thread length.
	Default: every status but closed, in the current scene. status: one name or a list.
snagtag.get(snag, detail=False)
	One snag with its thread. snag: "S3" or 3.
	detail=True adds the viewpoint, the anchor object, the strokes in world coordinates and the time of each entry.
snagtag.show(snag, orbit=0, view=1)
	Draw the snag's viewpoint with its drawing off screen and return the PNG path; read the image to see it.
	orbit: degrees to turn the view around the drawing, to look from the side. The user's view stays.
	view: a snag drawn from several views ("views: 3" in get) has a shot for each, view=1 to 3.
snagtag.update(snag, status=None, message=None, move_to=None)
	Change the status and/or answer in the thread, in one call; Ctrl+Z undoes it.
	move_to: an object name or a point (x, y, z). An object name anchors the drawing to that object where it is;
	a point carries the middle of the drawing there with its viewpoint. Use it for an orphan, a snag whose object
	is gone (find and get mark it), or when the place the snag is about has moved.

Statuses. You set:
	wip       you take the snag into work
	question  you need the user's answer before you go on
	waiting   awaiting a check
	closed    you finished the work and archive the snag, optionally with a final message
Only the user makes or deletes snags. A new message on a closed snag automatically reopens it.
The usual path is open -> wip -> closed. Use question when you need more information.
"""


class AgentApi:
	"""Finds, reads and answers snags on behalf of the agent."""

	_ACTIVE = tuple(status for status in Status if status is not Status.CLOSED)

	def __init__(self) -> None:
		self._store = SnagStore()
		self._move = SnagMove(self._store)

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
		lines = [f"{found.name} {found.status} {self._gist(found)} in scene '{found.scene}' | {self._objects(found)}"]

		if found.orphan:
			lines[0] += f" | orphan: {found.anchor} is gone; update(move_to=...) moves the snag"

		if detail:
			lines += self._drawing(found)

		lines.append("thread:")

		if not found.thread:
			lines.append("  empty")

		lines += [f"  {self._entry(entry, detail)}" for entry in found.thread]
		return "\n".join(lines)

	def update(
		self, snag: str | int, status: str | None = None, message: str | None = None, move_to: Target | None = None
	) -> str:
		"""Change the status, add a message in one thread entry and move the snag; Ctrl+Z undoes it.

		Parameters
		----------
		snag : str or int
			``"S3"`` or ``3``.
		status : str, optional
			``wip``, ``question``, ``waiting`` or ``closed``. A reply to a closed snag reopens it.
		message : str, optional
			The answer for the thread.
		move_to : str or (x, y, z), optional
			An object name to anchor the drawing to where it is, or a point to carry the middle of the drawing to.
		"""

		found = self._store.load(SnagNumber.parse(snag))
		before = found.status
		new_status = Status.parse(status) if status is not None else None

		if found.status is Status.CLOSED and move_to is not None:
			raise SnagError(f"{found.name} is closed: reopen it with a message before moving it")

		found.check(Author.AGENT, new_status, message or "")
		moved = None

		if move_to is not None:
			moved = self._move.apply(found, move_to)
		elif new_status is None and not message:
			raise SnagError("Nothing to change: pass status, message, move_to or a mix")

		if new_status is not None or message:
			found.change(Author.AGENT, Entry.now(), new_status, message or "")

		self._store.save(found)
		bpy.ops.ed.undo_push(message=f"Snagtag: {found.name}")

		verb = "stays" if found.status == before else "is"
		thread = self._count(len(found.thread), "entry", "entries")
		state = f"{verb} {found.status}; the thread has {thread}"

		if moved is None:
			return f"{found.name} {state}"

		return f"{found.name} is {moved}; it {state}"

	def show(self, snag: str | int, orbit: float = 0.0, view: int = 1) -> str:
		"""Draw the snag's viewpoint with its drawing off screen and return the PNG path; the user's view stays.

		Parameters
		----------
		snag : str or int
			``"S3"`` or ``3``.
		orbit : float, optional
			Degrees to turn the view around the drawing, about the world Z axis.
		view : int, optional
			Which of the snag's views to draw, from 1.
		"""

		return SnagShot().take(self._store.load(SnagNumber.parse(snag)), orbit, view)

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
		views = f" | views: {len(snag.views)}" if len(snag.views) > 1 else ""
		orphan = " | orphan" if snag.orphan else ""
		return f"{snag.name} {snag.status} {self._gist(snag)} | {self._objects(snag)} | {thread}{views}{orphan}"

	def _drawing(self, snag: Snag) -> list[str]:
		if not snag.views:
			return ["drawing: none"]

		several = len(snag.views) > 1
		placement = SnagPlacement(snag)
		lines: list[str] = []
		number = 0

		for view, viewpoint in enumerate(snag.views):
			name = f"view {view + 1}" if several else "viewpoint"
			lines.append(f"{name}: {self._viewpoint(viewpoint)}")

			if view == 0:
				lines.append(f"anchor: {snag.anchor}; the strokes follow it" if snag.anchor else "anchor: none")

			lines.append("strokes, world coordinates:")

			for points, thickness in placement.strokes(view):
				number += 1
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
	def _gist(snag: Snag) -> str:
		return f'"{snag.gist}"' if snag.gist else "(no message)"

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
