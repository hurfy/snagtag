"""What the execute, invoke and modal methods of a Blender operator return."""

from typing import Literal

type Result = set[Literal["RUNNING_MODAL", "CANCELLED", "FINISHED", "PASS_THROUGH", "INTERFACE"]]
