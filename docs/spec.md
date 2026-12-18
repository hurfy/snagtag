# Snagtag specification

Snagtag is a Blender extension for reviewing a scene with an agent. Instead of sending screenshots to a chat, the
user draws snags right in the 3D viewport, like an inspector who marks defects with bright tape during an apartment
walkthrough. The agent reads the snags through the official Blender MCP server, fixes the scene and answers in each
snag's thread. Terms are defined in [GLOSSARY.md](../GLOSSARY.md).

Snagtag knows nothing about any particular project: it works in any scene.

## Who does what

- Only the user makes, closes and deletes snags. The agent does not make snags: workers fix, the inspector marks.
- The agent takes a snag into work, answers in its thread, asks questions, moves a snag whose object changed and
  hands a snag back for the check.
- The user tells the agent in the chat when there are snags to look at; Blender does not notify the agent.

## Status

```
open -> wip -> waiting -> closed
          \-> question -> wip
waiting -> open (the user returns it, with a message)
```

| Status | Set by | Meaning |
|---|---|---|
| `open` | user | made, or returned after a check |
| `wip` | agent | the agent works on it |
| `question` | agent | the agent needs an answer from the user |
| `waiting` | agent | done, or no longer applies; waits for the user's check |
| `closed` | user | accepted; hidden from the scene, kept in the archive |

Every status change is a thread entry.

## Drawing a snag

- The Snagtag tool sits in the viewport toolbar right above Annotate.
- The user draws from the current view: dots, arrows, circles, anything. All strokes until Enter or Escape make one
  snag.
- A snag can hold several views. Turning the view and drawing again adds the new view to the same snag; a view left
  without strokes by erasing or undo is dropped. Erasing touches only the strokes of the current view.
- Enter keeps the snag and opens its chat: the first message says what is wrong. Escape drops the whole snag.
  Switching to another tool keeps the snag.
- Strokes, dots and badges are drawn smooth, with soft edges, at any thickness.
- Each stroke lies flat, facing the view, at the depth of the nearest surface it touches: a ring around a post
  stays at the post, a dot lies on its surface. A stroke over no surface lies at the depth of the 3D cursor. Hidden
  objects and objects shown as wire or bounds let strokes through. The snag remembers the objects its strokes cover.
- The tool header has the stroke thickness and stroke smoothing; there is no colour picker and no placement mode.
- Snags belong to the scene they were drawn in.
- A view drawn in Local View (`/`) keeps the isolated objects as part of its viewpoint.

## Seeing snags

- While the view matches one of a snag's views, the strokes drawn from that view and the label are shown:
  the number and the first line of the first message.
- Any navigation away from the viewpoint fades the drawings out, and every snag shows as a badge: an outline circle
  with the snag number (`1`, `2`, ...) at the centre of its drawing on the surface. The user sees snag numbers
  without a prefix everywhere; only the agent API names snags `S1`, `S2`, ...
- The badge outline has the status colour: `open` blue, `wip` yellow, `question` orange, `waiting` green. A
  `waiting` badge is dashed, the rest are solid. Closed snags are not drawn.
- Over a badge the pointer turns into the plain arrow with any tool, the Snag brush included, and the badge takes
  the click instead of the tool. Holding Shift or Ctrl lets the click through to the tool.
- Hovering a badge shows a card beside it: the number, the status and the thread, read-only.
- Left click on a badge moves the view smoothly to the snag's first view. A snag drawn in Local View enters Local View
  with its isolated objects; a snag drawn outside leaves Local View.
- Right click on a badge, or a double click on a label, opens the snag's chat.
- In Local View only the snags whose objects are visible show their badges.
- A badge hides while the model covers its whole drawing, so a crowded model shows only the snags in sight. X-ray
  shows every badge. Hidden objects and objects shown as wire or bounds do not cover.
- A toggle in the viewport Overlays popover, next to Annotations, hides all snags.

## Chat

A snag has no title and no separate comments: everything is said in its chat, and the first message is what the
snag is about.

- The chat is a rounded window in the viewport corner, beside the sidebar, in Blender's dark greys: a top bar with
  `Snag #N`, a pill tinted with the status colour and the buttons; the thread below it; a bottom bar with the
  message field and a Send button. The user's messages sit on the right in Blender's selection blue, the agent's on
  the left in grey; a status change shows as a caption with its author and time. A long thread scrolls with the
  wheel. A button shows what it does in a tip over it.
- Enter sends, Shift+Enter starts a new line, Ctrl+V pastes, Ctrl+Backspace erases a word. An unsent message is
  kept per snag until the chat opens again.
- Buttons on the window: Close or Return to Open by the status, Delete, the previous and next view of a snag drawn
  from several sides, dismiss, and Send (dimmed while the field is empty). Return to Open sends the typed message with it and refuses without one.
- Esc or a click outside closes the chat; the click goes on to the viewport. Opening another file closes it too.

## Scene panel

A Snagtag panel in the Scene tab of the Properties editor:

- the list of the scene's snags, a row a number and the first line of the first message, with a status filter (closed ones only in the archive
  filter);
- clicking a row moves the viewport to the snag;
- the right-click menu of a row offers the snag's answers: close, return to `open`, delete; the Delete key over the
  list deletes the chosen snag;
- the selected snag's thread as a chat and a message field: Enter sends;
- buttons to close, return to `open` and delete.

Deleting never asks first, from the panel, the list or the chat: Ctrl+Z brings the snag back.

The filter, the list, the field and the buttons are drawn larger than Blender's default rows.

## Objects that change

A snag is anchored to an object in the object's local coordinates and moves with it. When the object is deleted the
snag becomes an orphan: it stays where the object last was and the list marks it. The agent may move a snag to a new
object or point when the scene changed under it.

## Storage

- Snags live in the scene data inside the `.blend` and follow undo: Ctrl+Z also undoes the agent's last change.
- On every save Snagtag writes a copy to `<name>.snags/snags.json` beside the `.blend`. The copy guards against a
  headless Blender run overwriting the file and lets tools read snags without Blender.
- `show()` writes shots to `<name>.snags/shots/`. Nothing goes to the system temp folder; in an unsaved file `show()`
  refuses and asks to save first.

## Agent access

The agent reaches Blender through the official Blender Lab MCP server (`execute_blender_code`) and calls Snagtag's
Python API from code. See [ADR 0001](adr/0001-official-mcp-and-python-api.md).

The API follows Anthropic's guidance on tools for agents: few functions shaped around the work, concise results by
default with a detailed option, readable ids, errors that say what to do.

| Function | Does |
|---|---|
| `find(status=None, scene=None, limit=20)` | concise list: number, status, objects, the first line of the first message, thread length. Default: everything not closed in the current scene |
| `get(snag, detail=False)` | the snag with its thread; `detail=True` adds the viewpoint, strokes and anchor |
| `show(snag, orbit=0.0, view=1)` | renders one of the snag's views off screen with the strokes drawn from it, saves a PNG and returns its path; the user's view does not move. A Local View shot shows only its isolated objects. `orbit` turns the view around the drawing in degrees; `view` picks the view of a snag drawn from several (`views: N` in `get`), from 1 |
| `update(snag, status=None, message=None, move_to=None)` | changes the status, adds a thread message and moves the anchor in one call |
| `help()` | prints a short reference of the API |

Errors are plain sentences, for example `S12 is closed: only the user closes or reopens a snag`.

A `reviewing-snags` skill (`SKILL.md`, written to Anthropic's skill guidance) teaches Claude Code the workflow:
find the open snags, look at each shot, take it into work, fix, answer, hand back.

## Code

- An extension (`blender_manifest.toml`) for Blender 5.1 and newer, in `src/snagtag`. During development the folder
  is linked into Blender's `user_default` extensions repository.
- Object-oriented design; code laid out in paragraphs.
- Style of synapse-engine: tabs, line length 120, Python 3.13, ruff (F, E, W, C, UP, I, preview), mypy with typed
  definitions, numpy docstrings. `fake-bpy-module` gives mypy and the editor the types of `bpy`.
- Tests: plain pytest for the logic without `bpy` (status rules, thread, ids, the JSON copy) and pytest inside
  `blender --background --factory-startup` for the add-on (drawing data, API, storage, `show()`).
- The skill is checked on three scenarios with and without it, on Sonnet and Opus: look at the snags, ask a question,
  hand a snag back.

## Not in scope

- Snags made by the agent.
- An own MCP server.
- Notifying the agent from Blender.
- A colour picker or placement modes for strokes.
