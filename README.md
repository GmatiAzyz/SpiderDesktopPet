# Spider Desktop Pet

**A small animated 3D tarantula that lives on your Windows desktop.**

Spider Desktop Pet is a native desktop companion built with Python and PySide6, with its animated 3D character rendered in an embedded Three.js scene. It wanders around the screen, pauses to rest, and reacts to mouse interactions.

## Features

- Frameless, transparent, always-on-top desktop window.
- Random initial placement within the active screen's available geometry.
- Autonomous walking with smoothly changing heading and speed.
- Occasional direction changes and turns toward the screen interior near display edges.
- Idle/rest periods between walking periods.
- Drag the pet with the left mouse button.
- Double-click to trigger the rear animation.
- Right-click to trigger the die animation, fade out, and respawn elsewhere.
- Escape to quit when the pet window has keyboard focus.

The model contains idle, walk, bite, rear, and die animation clips. The active application currently uses idle, walk, rear, and die; the bite clip is present in the asset but is not triggered.

## Preview

No screenshots or demonstration video are currently committed to this repository. Add a short GIF or video here when one is available.

## How it works

Python owns the desktop window, movement, and input behavior. It starts a loopback-only HTTP server on an ephemeral port and opens `web/index.html` in a transparent Qt WebEngine view.

The embedded page owns the Three.js scene, model loading, orientation, animation mixer, and rendering. Python sends state, heading, speed, and opacity updates to JavaScript through Qt WebEngine's `runJavaScript` bridge.

```mermaid
flowchart LR
  User[Mouse / Escape] --> View[PySide6 transparent view]
  View -->|Qt signals| App[Python movement and behavior]
  App -->|state, heading, speed, opacity| Page[Embedded Three.js page]
  Server[Loopback HTTP server] -->|HTML and GLB| View
  Page -->|CDN requests| CDN[Three.js and GLTFLoader]
  Page --> WebGL[Transparent WebGL canvas]
```

## Technology

| Layer | Technology |
| --- | --- |
| Desktop application | Python |
| Native window and input | PySide6 |
| Embedded browser | Qt WebEngine |
| 3D rendering | Three.js r128, WebGL |
| Model and animation | GLB / glTF 2.0 |
| Local asset delivery | Python HTTP server |

## Requirements

- Windows.
- Python available as `python` in Command Prompt or PowerShell.
- Internet access at launch, because the active page currently loads Three.js r128 and GLTFLoader from public CDNs.
- The `spider.glb` model file in the project root.

The current `requirements.txt` declares PySide6. The repository does not pin a Python or PySide6 version.

## Install and run

Clone the repository:

```bash
git clone https://github.com/GmatiAzyz/SpiderDesktopPet.git
cd SpiderDesktopPet
```

Install the dependency:

```powershell
python -m pip install -r requirements.txt
```

Launch using the included Windows batch file:

```powershell
.\run.bat
```

Use `run.bat` rather than launching `main.py` directly. The batch file configures the Qt WebEngine Chromium graphics flags required by the current WebGL startup path, then starts Python with unbuffered output. If startup fails, the console remains open so the error can be inspected.

The application starts its own local HTTP server bound to `127.0.0.1` on a dynamically selected port. No separate server command is needed.

## Controls

| Input | Action |
| --- | --- |
| Left mouse press and drag | Pick up and move the pet. It pauses and uses its idle animation while held. |
| Left mouse release | Resume autonomous walking. |
| Double-click left button | Play the rear animation, then resume walking. |
| Right-click | Play the die animation, fade out, and respawn at a new position. |
| Escape | Quit when the pet window has keyboard focus. |

## Project structure

```text
SpiderDesktopPet/
├── main.py              # Application entry point, movement, and behavior
├── server.py            # Loopback static HTTP server
├── view.py              # Transparent Qt WebEngine view and mouse bridge
├── run.bat              # Windows launcher
├── requirements.txt     # Python dependencies
├── spider.glb           # 3D tarantula model and animation clips
├── index.html           # Alternate standalone experiment; not used by run.bat
└── web/
    ├── index.html       # Active embedded 3D page
    ├── pet.js           # Separate renderer implementation; not loaded by active page
    ├── three.min.js     # Vendored Three.js; not loaded by active page
    └── GLTFLoader.js    # Vendored loader; not loaded by active page
```

## 3D model attribution

The GLB asset metadata identifies the model as **“Tarantula animation”** by **hino** (Sketchfab profile: Slava251114), under the **Creative Commons Attribution 4.0 International (CC BY 4.0)** license.

- Model: [Tarantula animation on Sketchfab](https://sketchfab.com/3d-models/tarantula-animation-bbce8db885ae40dbb635c42f2d16da8d)
- Creator: [Slava251114](https://sketchfab.com/Slava251114)
- License: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

The tarantula model is a third-party asset, not an original model created for this application. Preserve the required attribution and license information when redistributing it.

## Implementation notes

- The Qt window and embedded WebGL canvas both need transparent backgrounds for the desktop effect.
- The launcher configures Qt WebEngine's graphics backend before Python starts.
- Desktop movement and 3D animation use separate update loops. Python sends movement state to JavaScript, which adjusts model orientation and animation playback.
- The model is skinned. The active renderer measures its animated vertices to fit and position it within the canvas.

## Limitations and possible improvements

These are future ideas, not current features:

- Bundle the active Three.js and GLTFLoader dependencies locally for offline startup.
- Add screenshots and a short demo recording.
- Document and test supported Python, PySide6, Windows, and graphics configurations.
- Add automated checks for startup, mouse controls, and model loading.
- Expose movement and rendering settings through a small preferences interface.

## Author

**Mohamed Aziz Gmati**  
[GitHub](https://github.com/GmatiAzyz) · [Portfolio](https://github.com/GmatiAzyz/MyPortfolio)
