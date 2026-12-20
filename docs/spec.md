# Snagtag specification

Snagtag is a Blender extension for reviewing a scene with an agent. Instead of sending screenshots to a chat, the
user draws snags right in the 3D viewport, like an inspector who marks defects with bright tape during an apartment
walkthrough. The agent reads the snags through a Blender MCP server, fixes the scene and answers in each
snag's thread. Terms are defined in [GLOSSARY.md](../GLOSSARY.md).

Snagtag knows nothing about any particular project: it works in any scene.

## Who does what

- Only the user makes and deletes snags.
- The agent takes a snag into work, answers in its thread, asks questions, moves a snag whose object changed
  and closes the snag when the work is done.
- The user tells the agent in the chat when there are snags to look at; Blender does not notify the agent.

## Status

```
open -> wip -> closed
          |-> question -> wip
          |-> waiting -> closed
closed -> open (new message)
```

| Status | Set by | Meaning |
|---|---|---|
| `open` | user or automatic | new snag or first reply after closure |
| `wip` | agent | the agent works on it |
| `question` | agent | the agent needs an answer from the user |
| `waiting` | agent | done, or no longer applies; waits for the user's check |
| `closed` | agent | finished and archived, hidden from the scene |

Every status change is a thread entry. A nonempty reply from either participant to a closed snag sets it to
`open` in the same entry. Reading a thread or entering a blank reply leaves it closed.

## Drawing a snag

- The Snagtag tool sits in the viewport toolbar right above Annotate.
- The user draws from the current view: dots, arrows, circles, anything. All strokes until Enter or Escape make one
  snag.
- A snag can hold several views. Turning the view and drawing again adds the new view to the same snag; a view left
  without strokes by erasing or undo is dropped. Only strokes in the current view appear while drawing.
  Erasing touches only those strokes.
- Ctrl-drag erases, Ctrl+Z undoes the last stroke and Shift-drag steadies the brush.
- Enter keeps the snag and opens its chat: the first message says what is wrong. Escape drops the whole snag.
  Switching to another tool keeps the snag.
- Strokes, dots and badges are drawn smooth, with soft edges, at any thickness.
- Each stroke lies flat, facing the view, at the depth of the nearest surface it touches: a ring around a post
  stays at the post, a dot lies on its surface. A stroke over no surface uses the depth of the 3D cursor or the
  view centre if the cursor is behind the near clip plane. Hidden objects and objects shown as wire or bounds
  let strokes through. The snag remembers the objects its strokes cover.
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
  with its isolated objects. Objects keep their hidden state and selection. A snag drawn outside leaves Local View.
  The sidebar selects the same snag when the current filter includes it.
- Right click on a badge, or a double click on a label, opens the snag's chat.
- In Local View only the snags whose objects are visible show their badges.
- A badge hides while the model covers its whole drawing, so a crowded model shows only the snags in sight. X-ray
  shows every badge. Hidden objects and objects shown as wire or bounds do not cover.
- A toggle in the viewport Overlays popover, next to Annotations, hides all snags.

## Chat

A snag has no title and no separate comments: everything is said in its chat, and the first message is what the
snag is about.

- The chat sits in the lower right of the viewport. It uses the space below the Snagtag sidebar when there
  is room and moves beside the sidebar on short viewports or other tabs. The header shows the number,
  a coloured status label, view controls when needed and a dismiss button.
- User messages are blue on the right, agent messages grey on the left. A status change without a message
  appears as a short caption. The wheel scrolls the thread. The blue **Send** button stays visible even
  when the field is empty. A blank draft sends nothing.
- Clicking the message field moves the caret. Up and Down follow the wrapped lines.
- Enter sends, Shift+Enter starts a new line, Ctrl+V pastes, Ctrl+Backspace erases a word. An unsent message is
  kept per snag until the chat opens again.
- A closed snag has the same message field. Sending a reply reopens it and returns the selection to Active.
- Esc or a left or right click outside dismisses the chat. With the Snag brush active, a click that dismisses
  the chat leaves no dot. A drag can start the next stroke immediately. Middle-mouse orbit and pan keep it open,
  even when navigation starts immediately after Enter. Opening another file closes the chat.

## Sidebar and Scene panel

The Snagtag tab of the 3D View sidebar has the drawing tool and visibility switch. During a drawing, Finish,
Undo Stroke and Discard take their place. The sidebar shares the list, filter and selection with Scene Properties.
Open Chat launches the floating chat in that viewport.

Both lists search by number and message text within the selected status filter. The Scene panel initially shows
the latest four thread entries. Expand earlier entries to read the whole thread.

Click a row to go to the snag. The sidebar opens its floating chat. Scene Properties also supports inline replies.
Closed snags appear under Archive. Delete is the only manual management action, available from the trash button and
row context menu. The Delete key works over the list in Scene Properties. Ctrl+Z restores a deleted snag.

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

The agent calls Snagtag's Python API through `execute_blender_code` on Blender Lab MCP or MCP for Blender.
Both can connect to the same Blender session. See [Agent access](development.md#agent-access)
and [ADR 0001](adr/0001-official-mcp-and-python-api.md).

The API follows Anthropic's guidance on tools for agents: few functions shaped around the work, concise results by
default with a detailed option, readable ids, errors that say what to do.

| Function | Does |
|---|---|
| `find(status=None, scene=None, limit=20)` | concise list: number, status, objects, the first line of the first message, thread length. Default: everything not closed in the current scene |
| `get(snag, detail=False)` | the snag with its thread; `detail=True` adds the viewpoint, strokes and anchor |
| `show(snag, orbit=0.0, view=1)` | renders one of the snag's views off screen with the strokes drawn from it, saves a PNG and returns its path; the user's view does not move. A Local View shot shows only its isolated objects. `orbit` turns the view around the drawing in degrees; `view` picks the view of a snag drawn from several (`views: N` in `get`), from 1 |
| `update(snag, status=None, message=None, move_to=None)` | changes the status, adds a thread message and moves the anchor in one call |
| `help()` | prints a short reference of the API |

The agent can close a snag with `snagtag.update(12, status="closed", message="Fixed")`.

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
