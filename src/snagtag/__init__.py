"""Snagtag: review snags drawn in the 3D scene, read and answered by an agent.

The agent calls ``snagtag.find``, ``snagtag.get``, ``snagtag.update`` and ``snagtag.help`` (see ``api``). The
package imports ``bpy`` only on first use of these, so ``snagtag.model`` runs without Blender.
"""

import sys
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
	from .api import find, get, help, update

__all__ = ["find", "get", "help", "register", "unregister", "update"]

_API = ("find", "get", "help", "update")
_ALIAS = "snagtag"


def __getattr__(name: str) -> Any:
	if name in _API:
		from . import api

		return getattr(api, name)

	raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def register() -> None:
	"""Register the scene data and make the API importable as ``snagtag``."""

	from . import store

	store.register()
	sys.modules.setdefault(_ALIAS, sys.modules[__name__])


def unregister() -> None:
	"""Unregister what ``register`` added."""

	from . import store

	if __name__ != _ALIAS and sys.modules.get(_ALIAS) is sys.modules[__name__]:
		del sys.modules[_ALIAS]

	store.unregister()
