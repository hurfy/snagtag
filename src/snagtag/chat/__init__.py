"""A snag's chat over the viewport: its thread as message bubbles and a field to write in, Enter sends."""

from typing import Any

import bpy
from bpy.app.handlers import persistent

from .operator import SNAGTAG_OT_chat
from .session import ChatKey, ChatSession, KeyPress
from .window import ChatButton, ChatWindow, TextWrap

__all__ = [
	"SNAGTAG_OT_chat",
	"ChatButton",
	"ChatKey",
	"ChatSession",
	"ChatWindow",
	"KeyPress",
	"TextWrap",
	"register",
	"unregister",
]


@persistent
def _close_on_load(*_args: Any) -> None:
	SNAGTAG_OT_chat.close_all()


def register() -> None:
	"""Add the chat operator; another file closes the open chats."""

	bpy.utils.register_class(SNAGTAG_OT_chat)
	bpy.app.handlers.load_pre.append(_close_on_load)


def unregister() -> None:
	"""Undo ``register``."""

	bpy.app.handlers.load_pre.remove(_close_on_load)

	bpy.utils.unregister_class(SNAGTAG_OT_chat)
