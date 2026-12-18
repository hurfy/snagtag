"""Files beside the .blend: the copy of its snags and the shots of them."""

import json
from pathlib import Path

from .snag import Snag, SnagError


class SnagCopy:
	"""The copy of a file's snags written beside the .blend on every save."""

	VERSION = 1

	@staticmethod
	def path_for(blend_path: str) -> Path | None:
		"""Return ``<name>.snags/snags.json`` beside the .blend, None for an unsaved file."""

		if not blend_path:
			return None

		blend = Path(blend_path)
		return blend.with_name(f"{blend.stem}.snags") / "snags.json"

	@classmethod
	def write(cls, path: Path, snags: list[Snag]) -> None:
		"""Write ``snags`` to ``path``, creating its folder."""

		data = {"version": cls.VERSION, "snags": [snag.to_dict() for snag in snags]}

		path.parent.mkdir(parents=True, exist_ok=True)
		path.write_text(json.dumps(data, ensure_ascii=False, indent="\t") + "\n", encoding="utf-8", newline="\n")

	@staticmethod
	def read(path: Path) -> list[Snag]:
		"""Read the snags written by ``write``."""

		data = json.loads(path.read_text(encoding="utf-8"))
		return [Snag.from_dict(snag) for snag in data["snags"]]


class ShotPath:
	"""Where ``show()`` writes the shot of a snag: ``<name>.snags/shots/`` beside the .blend."""

	@staticmethod
	def for_snag(blend_path: str, name: str, orbit: float = 0.0, view: int = 1) -> Path:
		"""Return the PNG path of the shot of view ``view`` of snag ``name``, from 1, turned by ``orbit`` degrees.

		Raises
		------
		SnagError
			For an unsaved file: shots never go to the system temp folder.
		"""

		if not blend_path:
			raise SnagError("Save the .blend first: show() writes shots beside it, to <name>.snags/shots/")

		blend = Path(blend_path)
		stem = f"{name}-view{view}" if view > 1 else name
		stem = f"{stem}-orbit{orbit:g}" if orbit else stem
		return blend.with_name(f"{blend.stem}.snags") / "shots" / f"{stem}.png"
