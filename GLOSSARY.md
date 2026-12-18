# Snagtag

A Blender add-on for leaving review remarks right in the 3D scene, the way an inspector marks defects with bright
tape during a walkthrough, so that an agent can read them, answer and fix them.

## Language

**Snag**:
One remark of the user about one problem in the scene: one or more viewpoints, optional strokes, an optional label
and a thread. Only the user makes snags; the agent answers and fixes them.
_Avoid_: Note, mark, annotation, comment, pin, issue

**Viewpoint**:
A view the snag was drawn from, with the objects isolated in it if any, kept so the problem can be seen exactly
as its author saw it. A snag drawn from several sides has a viewpoint for each; its strokes belong to one of them.
_Avoid_: Camera, perspective, view state

**Badge**:
The circle that stands for a snag in the scene while the view is anywhere but one of the snag's viewpoints.
_Avoid_: Icon, marker, dot, pin

**Stroke**:
A freehand line of a snag drawn in the scene: a dot, an arrow, a circle around an object.
_Avoid_: Annotation, drawing, sketch

**Label**:
The strip of tape with the snag's text, stuck to a point in the scene.
_Avoid_: Tag, sticker, note, caption

**Thread**:
The short messages of a snag, from the user and from the agent, and its status changes, in order.
_Avoid_: Comments, chat, history

**Orphan**:
A snag whose object is gone; it stays where the object last was.
_Avoid_: Broken snag, detached snag

## Status

**Open**:
The user made the snag and nobody works on it yet.

**WIP**:
The agent took the snag into work.
_Avoid_: In progress

**Question**:
The agent needs an answer from the user before it can go on.

**Waiting**:
The agent is done and the snag waits for the user's check, also when the agent thinks the snag no longer applies.
_Avoid_: Fixed, done, review

**Closed**:
The user accepted the snag; only the user closes one, and a closed snag stays in the archive.
_Avoid_: Resolved, deleted
