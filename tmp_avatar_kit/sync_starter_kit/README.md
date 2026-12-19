# SYNC Avatar Starter Kit

This is a temporary integration/test kit for the SYNC application. It is designed to help you understand the 3D avatar pipeline before the final professionally modelled and NSL-validated Blender avatar is delivered.

## Contents

- `assets/sync_avatar.glb` — the existing procedural prototype GLB.
- `viewer/index.html` — a simple browser-based 3D viewer with animation selection, play/stop, speed control, orbit/zoom, and drag-and-drop GLB replacement.
- `INTEGRATION_NOTES.md` — how to use the prototype and what the final avatar must provide.

## Run the viewer

The viewer loads Three.js modules from jsDelivr, so an internet connection is required.

1. Extract the ZIP.
2. Open a terminal in the extracted `sync_starter_kit` folder.
3. Start a local static server:

   **Python**
   ```bash
   python -m http.server 8000
   ```

4. Open `http://localhost:8000/viewer/` in your browser.

Do not open the HTML by double-clicking it; browsers commonly block local module and GLB loading under `file://`.

## Important limitation

This GLB is a technical placeholder, not a production-quality human character. It is useful for testing GLB loading, skeleton presence, animation playback, UI wiring and the future asset replacement workflow. Its generic sample movements are not Nigerian Sign Language and must not be presented as NSL translations.

The final artist should deliver a professionally modelled and weighted character, validated finger/hand rig, facial controls, named animation clips or a documented runtime control rig, and a tested GLB export.
