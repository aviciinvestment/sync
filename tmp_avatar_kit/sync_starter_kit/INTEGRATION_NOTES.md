# SYNC integration notes

## Suggested application architecture

Keep these pieces separate:

1. **Avatar asset** — the GLB model, skeleton, materials and animation clips.
2. **Avatar renderer** — loads the GLB and displays/animates it.
3. **Animation controller** — selects clips or applies joint transforms.
4. **NSL AI service** — later converts text into a validated, timed NSL animation representation.
5. **Validation/content layer** — reviewed sign sequences, metadata and expert approval.

The current test viewer implements only the renderer and basic clip controller.

## What to test now

- Does the browser load `assets/sync_avatar.glb`?
- Does the model appear and remain visible when rotating/zooming?
- Does the animation dropdown populate?
- Can you play, stop and change playback speed?
- Can you drag a replacement `.glb` into the viewer?
- Does your eventual app preserve the same asset-loading and animation-control interface?

## Prototype animation clips

The prototype includes sample clips such as:

- `Idle_Breathing`
- `Blink`
- `Head_Gentle_Movement`
- `Hand_Open`
- `Hand_Close`
- `Finger_Articulation`
- `Thumb_Articulation`
- `Two_Hand_Articulation`
- `Basic_Articulation_Demo`
- `Jaw_Open_Close`
- `Brow_Expression`

The actual names shown in the viewer are read from the GLB at runtime.

## Recommended handoff contract for the final Blender artist

Ask the artist to provide:

- `sync_avatar.glb` and editable `.blend`.
- A consistent humanoid skeleton and documented bone naming.
- Separate finger joints for both hands.
- Facial controls (blend shapes/morph targets or a documented equivalent).
- A neutral rest pose and clear forward/up axis conventions.
- Named, tested animation clips or a documented way for the app to drive the rig.
- A short animation demo and a validation report.
- Confirmation that the GLB imports correctly in the target app/runtime.

Do not assume the final rig will use the same bone names as this prototype. Agree on a naming/control contract with the artist before production.

## NSL integrity

Do not use the placeholder movements as sign-language content. NSL vocabulary, grammar, non-manual markers and timing must be developed and checked with qualified Nigerian Sign Language experts and Deaf Nigerian reviewers.
