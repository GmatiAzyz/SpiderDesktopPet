# Spider Desktop Pet

## Introduction

Spider Desktop Pet is an interactive 3D desktop companion for Windows. A rigged tarantula wanders over the desktop, changes direction, pauses to rest, and responds to mouse interactions with animated states. The project combines a native Python window and desktop movement with a browser-based Three.js renderer.

## Preview

Add your own screenshots to the screenshots/ directory and update these placeholders.

### Main desktop appearance

![Spider Desktop Pet on the Windows desktop](screenshots/spider-desktop.png)

### Autonomous movement

![The spider moving across the desktop](screenshots/autonomous-movement.png)

### Interactive animations

![The spider responding to mouse interaction](screenshots/interactive-animations.png)

### Technical implementation

![The desktop window and 3D rendering implementation](screenshots/technical-implementation.png)

## Features

- A 300 × 300 logical-pixel, frameless, transparent Qt tool window that stays above other windows.
- Random initial placement within the active screen's available geometry.
- Autonomous walking with smoothly changing heading and speed, occasional direction changes, and turns toward the screen interior near its edges.
- Walking speed selected between 55 and 105 pixels per second for each walking period.
- Rest periods after walking; the spider uses its idle animation while resting.
- Left-button dragging to move the pet. While held, it stops and uses the idle animation; releasing starts a new walk.
- Double-click to play the rear animation, then resume walking after about 2.4 seconds.
- Right-click to play the die animation and fade out, then reappear at a new random position after a delay.
- Escape to quit when the pet window has keyboard focus.

The model contains five clips: idle, walk, bite, rear, and die. The current Python interaction logic uses idle, walk, rear, and die; bite is present in the asset but is not triggered by the active application.

## Technology stack

- **Python** runs the desktop application, movement and behaviour state logic, and local static HTTP server.
- **PySide6** provides the Qt application, transparent always-on-top window, embedded QWebEngineView, timers, and mouse-event bridge.
- **JavaScript** runs in the embedded web page. The active page creates the scene, loads the model, advances its animation mixer, and renders frames.
- **Three.js (r128)** supplies the 3D scene and WebGL renderer. In the active page, Three.js and its GLTFLoader are requested from public CDNs.
- **WebGL** is used by Three.js to draw the transparent 3D canvas.
- **GLB / glTF 2.0 model** stores the skinned tarantula, embedded image data, and animation clips.

## Architecture

The Python process starts a loopback-only HTTP server on an ephemeral port and opens web/index.html inside a transparent Qt WebEngine view. Python owns desktop movement and input. It sends state, heading, speed, and opacity updates to the page through runJavaScript; the page owns model loading, 3D orientation, animation playback, and canvas rendering.

~~~mermaid
flowchart LR
    User["Mouse / Escape"] --> View["PySide6 PetView<br/>transparent QWebEngineView"]
    View -->|Qt signals| App["Python PetWindow<br/>movement and behaviour"]
    App -->|runJavaScript: state, heading, speed, opacity| Page["web/index.html<br/>Three.js scene and animation"]
    App -->|opens loopback URL| View
    Server["Python PetServer<br/>127.0.0.1, ephemeral port"] -->|serves web page and spider.glb| View
    Page -->|CDN requests for Three.js r128 and GLTFLoader| CDN["Public CDNs"]
    Page -->|WebGL draw calls| Canvas["Transparent canvas in desktop window"]
~~~

PetView consumes the mouse events and emits Qt signals instead of forwarding those events to the web page. Python converts them into window dragging or state changes. The active page exposes window.pet.set(...), window.pet.setState(...), and window.pet.setOpacity(...) for those updates.

## Project structure

~~~text
SpiderDesktopPet/
├── main.py              # Active entry point, window, movement, and interaction logic
├── server.py            # Active loopback static HTTP server
├── view.py              # Active transparent WebEngine view and mouse bridge
├── run.bat              # Windows launcher
├── requirements.txt     # Python dependency declaration
├── spider.glb           # Tarantula model and animation clips
├── index.html           # Alternate standalone experiment; not used by run.bat
└── web/
    ├── index.html       # Active browser rendering page
    ├── pet.js           # Separate renderer implementation; not loaded by active page
    ├── three.min.js     # Vendored Three.js; not loaded by active page
    └── GLTFLoader.js    # Vendored loader; not loaded by active page
~~~

## Getting started

### Prerequisites

- Windows.
- Python installed and available as python in Command Prompt or PowerShell.
- Internet access when launching the active application, because web/index.html loads Three.js r128 and GLTFLoader from CDNs.
- The spider.glb file alongside main.py.

requirements.txt contains one dependency, PySide6. The project does not specify a Python version or pin a PySide6 version.

### Install and launch

From the project directory, install the declared Python dependency:

~~~powershell
python -m pip install -r requirements.txt
~~~

Then launch using the included batch file:

~~~powershell
.\run.bat
~~~

The batch file sets QTWEBENGINE_CHROMIUM_FLAGS to request ANGLE with SwiftShader, enable WebGL, and configure Chromium logging. It then runs main.py with unbuffered Python output. If Python exits with an error, the batch file pauses so the console remains visible. On Windows, main.py checks for the SwiftShader flag and exits with an instruction to use run.bat if it is missing.

The application serves its page and model from a local HTTP server bound to 127.0.0.1 on a dynamically selected port. No separate server setup is required. The browser libraries are not currently served locally: the active page requires its CDN requests to succeed.

## Controls

| Input | Action |
| --- | --- |
| Left-button press and drag | Pick up and move the pet; it stops and uses its idle animation while held. |
| Left-button release | Resume autonomous walking. |
| Double-click left button | Play the rear/threat display, then resume walking. |
| Right-click | Play the death animation, fade out, and respawn elsewhere. |
| Escape | Quit while the pet window has keyboard focus. |

## 3D model attribution

The GLB asset metadata identifies the model as **“Tarantula animation”** by **hino** (Sketchfab profile: Slava251114). It lists the **Creative Commons Attribution 4.0 International (CC BY 4.0)** license.

- Model page: [Tarantula animation on Sketchfab](https://sketchfab.com/3d-models/tarantula-animation-bbce8db885ae40dbb635c42f2d16da8d)
- Creator profile: [Slava251114 on Sketchfab](https://sketchfab.com/Slava251114)
- License: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

The model is a third-party asset, not an original 3D asset by the application author. Preserve appropriate creator and license attribution when redistributing the model, and confirm the attribution format required for your intended use.

## Technical challenges

- Keeping a frameless Qt window transparent while embedding a browser-based WebGL canvas requires transparent backgrounds in both the Qt view and the page.
- The launcher configures Qt WebEngine's graphics backend before Python starts. This is part of the current startup path for WebGL rendering.
- The desktop window and 3D scene use different coordinate systems. Python sends heading and speed to JavaScript, which rotates the model and adjusts the walking clip's playback rate.
- Desktop movement and 3D animation run on separate timers. Python uses elapsed-time movement updates and sends changed values to the page; JavaScript advances the animation mixer and renders continuously.
- The GLB contains a skinned mesh. The active renderer measures the skinned vertices to fit and place the animated model in its canvas.

## Limitations and future improvements

These are possible follow-up improvements, not current features:

- Bundle or otherwise make the Three.js r128 and GLTFLoader dependencies available locally if offline startup is required.
- Add screenshots and a short demonstration recording to the repository.
- Document supported Python and PySide6 versions and verify startup on the intended range of Windows and graphics configurations.
- Add automated checks for startup, controls, and model loading.
- Consider exposing the existing movement and rendering configuration through a user-facing settings interface.

## Author

**Mohamed Aziz Gmati**

## License

No license file for the application was found in the project files. The application license therefore needs to be confirmed by the author before others are given permission to reuse, modify, or redistribute the application.

The bundled spider.glb identifies its own CC BY 4.0 license in its glTF metadata; see [3D model attribution](#3d-model-attribution). That model license does not establish a license for the application code or other project files.

## GitHub readiness audit

Before making the repository public:

- Confirm and add an application license if you want to grant reuse rights.
- Review attribution and redistribution requirements for the Spider model and the bundled Three.js and GLTFLoader files.
- Decide whether the CDN dependency is acceptable for users and document the expected network requirement.
- Add real screenshots under screenshots/ to replace the preview placeholders.
- Check the complete repository and its history for secrets, credentials, personal data, or files you do not intend to publish.

