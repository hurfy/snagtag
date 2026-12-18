"""Snagtag: review snags drawn in the 3D scene, read and answered by an agent.

The agent calls ``snagtag.find``, ``snagtag.get``, ``snagtag.show``, ``snagtag.update`` and ``snagtag.help``
(see ``agent``). The package imports ``bpy`` only on first use of these, so ``snagtag.core`` runs without Blender.
"""

import sys
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
	from .agent import find, get, help, show, update

__all__ = ["find", "get", "help", "register", "show", "unregister", "update"]

_API = ("find", "get", "help", "show", "update")
_ALIAS = "snagtag"


def __getattr__(name: str) -> Any:
	if name in _API:
		from . import agent

		return getattr(agent, name)

	raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def register() -> None:
	"""Register the scene data, the Snag tool, the overlay and the panel, and make the API importable as ``snagtag``."""

	from . import chat, drawing, panel, storage, viewport

	storage.register()
	drawing.register()
	viewport.register()
	chat.register()
	panel.register()
	sys.modules.setdefault(_ALIAS, sys.modules[__name__])


def unregister() -> None:
	"""Unregister what ``register`` added."""

	from . import chat, drawing, panel, storage, viewport

	if __name__ != _ALIAS and sys.modules.get(_ALIAS) is sys.modules[__name__]:
		del sys.modules[_ALIAS]

	panel.unregister()
	chat.unregister()
	viewport.unregister()
	drawing.unregister()
	storage.unregister()
