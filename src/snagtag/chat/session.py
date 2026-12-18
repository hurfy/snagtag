"""What an open chat keeps between events: its snag, the message being written, the scroll and a word to the user."""

from dataclasses import dataclass
from enum import StrEnum
from typing import ClassVar

from ..core import Author, ChatDraft, Entry, Snag, SnagError, Status
from ..storage import SnagStore


class ChatKey(StrEnum):
	"""What a key press did in the chat."""

	TYPED = "typed"
	SEND = "send"
	DISMISS = "dismiss"
	IGNORED = "ignored"


@dataclass(frozen=True)
class KeyPress:
	"""One key press as the chat reads it.

	Attributes
	----------
	key : str
		Blender's name of the key, such as ``RET`` or ``A``.
	letters : str
		The text the key types, empty for a key that types none.
	ctrl, alt, shift, command : bool
		The modifier keys held.
	"""

	key: str
	letters: str = ""
	ctrl: bool = False
	alt: bool = False
	shift: bool = False
	command: bool = False


class ChatSession:
	"""The chat of one snag: the draft kept per snag until it is sent, and the answers it sends.

	Parameters
	----------
	number : int
		The snag's number.
	"""

	REASON = "Write what is still wrong first"

	# Drafts outlive the chat: closing it and opening it again finds the message where it was left
	_drafts: ClassVar[dict[int, ChatDraft]] = {}

	_MOVES: ClassVar[dict[str, int]] = {"LEFT_ARROW": -1, "RIGHT_ARROW": 1}
	_ENTER = frozenset({"RET", "NUMPAD_ENTER"})
	# Ctrl with these keys stays in the chat; with any other it goes to Blender
	_CONTROL = frozenset({"V", "Z", "BACK_SPACE", "LEFT_ARROW", "RIGHT_ARROW"})

	def __init__(self, number: int) -> None:
		self.number = number
		self.draft = self._drafts.setdefault(number, ChatDraft())
		self.scroll = 0.0
		self.notice = ""

	@classmethod
	def forget(cls) -> None:
		"""Drop every kept draft, as when another file opens."""

		cls._drafts.clear()

	@property
	def snag(self) -> Snag:
		"""The snag as it is stored now."""

		return SnagStore().load(self.number)

	def press(self, press: KeyPress, clipboard: str = "") -> ChatKey:
		"""Apply a key press to the draft; ``clipboard`` is what Ctrl+V pastes."""

		key, draft = press.key, self.draft

		if key == "ESC":
			return ChatKey.DISMISS

		if key in self._ENTER:
			if not press.shift:
				return ChatKey.SEND

			draft.type("\n")
			return self._typed()

		# AltGr is Ctrl and Alt together: it types letters on many keyboards
		control = (press.ctrl and not press.alt) or press.command

		if control and key not in self._CONTROL:
			return ChatKey.IGNORED

		if control and key == "V":
			draft.type(clipboard)
		elif control and key == "Z":
			pass
		elif key == "BACK_SPACE":
			draft.back(word=control)
		elif key == "DEL":
			draft.forward()
		elif key in self._MOVES:
			draft.move(self._MOVES[key])
		elif key == "HOME":
			draft.home()
		elif key == "END":
			draft.end()
		elif press.letters and press.letters.isprintable():
			draft.type(press.letters)
		else:
			return ChatKey.IGNORED

		return self._typed()

	def send(self) -> bool:
		"""Send the draft to the thread; tell whether there was anything to send."""

		if not self.draft.text.strip():
			return False

		return self.answer(None)

	def answer(self, status: Status | None) -> bool:
		"""Give the snag ``status``, None to keep it, with the draft as the message; tell whether it changed.

		A waiting snag goes back to open only with a word on what is still wrong: without one the notice asks for it.
		"""

		store, message = SnagStore(), self.draft.text.strip()

		try:
			snag = store.load(self.number)

			if status is Status.OPEN and snag.status is Status.WAITING and not message:
				self.notice = self.REASON
				return False

			snag.change(Author.USER, Entry.now(), status, message)
		except SnagError as error:
			self.notice = str(error)
			return False

		store.save(snag)
		self.draft.take()
		self.scroll, self.notice = 0.0, ""
		return True

	def _typed(self) -> ChatKey:
		self.notice = ""
		return ChatKey.TYPED
