"""The Snagtag tool sits in the viewport toolbar right above Annotate."""

import pytest
from bl_ui.space_toolsystem_common import ToolSelectPanelHelper


@pytest.mark.parametrize("mode", ["OBJECT", "EDIT_MESH"])
def test_the_tool_is_right_above_annotate(mode: str) -> None:
	tools = ToolSelectPanelHelper._tool_class_from_space_type("VIEW_3D")._tools[mode]
	names = [getattr(tool, "idname", None) for tool in tools]
	place = names.index("snagtag.snag")

	assert tools[place - 1] is None
	assert tools[place + 1][0].idname == "builtin.annotate"
