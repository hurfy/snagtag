"""Tests under ``blender/`` need Blender's ``bpy``; plain pytest skips them."""

import importlib.util

collect_ignore = [] if importlib.util.find_spec("bpy") else ["blender"]
