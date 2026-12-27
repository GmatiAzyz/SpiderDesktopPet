/* pet.js - scene setup + animation state machine for the desktop tarantula.
 *
 * Public API (window.pet):
 *   ready      -> true once the model and all clips are loaded
 *   setState(name)              'idle' | 'walk' | 'rear' | 'die'  (crossfaded)
 *   setFacing(dir)              dir >= 0 faces right, < 0 faces left
 *   setOpacity(v)               0..1, canvas CSS opacity (reliable under
 *                               WA_TranslucentBackground, unlike window opacity)
 */
(function () {
  "use strict";

  var params = new URLSearchParams(window.location.search);
  var SIZE = parseInt(params.get("size") || "400", 10);
  var MODEL = params.get("model") || "/spider.glb";
  var ROT_X = parseFloat(params.get("rotx") || "0"); // tweak if the model lies flat
  var ROT_Y = parseFloat(params.get("roty") || "0");
  var FACING = parseFloat(params.get("facing") || "1"); // -1 if it walks backwards

  var scene, camera, renderer, pivot, mixer, clock;
  var baseScale = 1;
  var actions = {};
  var current = null;
  var modelReady = false;
  var facingDir = 1;

  function fail(msg) {
    var el = document.getElementById("glfail");
    if (el) {
      el.style.display = "flex";
      el.textContent = msg;
    }
    var ld = document.getElementById("loading");
    if (ld) ld.remove();
    console.error("[pet] " + msg);
  }

  function setOpacity(v) {
    if (renderer) {
      renderer.domElement.style.opacity = String(Math.max(0, Math.min(1, v)));
    }
  }

  function setFacing(dir) {
    facingDir = dir >= 0 ? 1 : -1;
    if (!pivot) return;
    var sx = baseScale * facingDir * FACING;
    pivot.scale.set(sx, baseScale, baseScale);
  }

  function play(name, fade) {
    if (!modelReady) return;
    var next = actions[name];
    if (!next || next === current) return;
    if (fade === undefined) fade = 0.25;
    next.reset();
    if (current) next.crossFadeFrom(current, fade, false);
    next.play();
    current = next;
  }

  function onModel(gltf) {
    var model = gltf.scene;
    model.rotation.set(ROT_X, ROT_Y, 0);
    model.traverse(function (c) {
      if (c.isMesh) c.frustumCulled = false;
    });
    pivot.add(model);
    pivot.updateMatrixWorld(true);

    var box = new THREE.Box3().setFromObject(pivot);
    var size = box.getSize(new THREE.Vector3());
    var center = box.getCenter(new THREE.Vector3());
    var maxDim = Math.max(size.x, size.y, size.z);
    if (isFinite(maxDim) && maxDim > 0) {
      model.position.sub(center);
      baseScale = (SIZE * 0.8) / maxDim;
      setFacing(facingDir);
    }

    mixer = new THREE.AnimationMixer(model);
    (gltf.animations || []).forEach(function (clip) {
      actions[clip.name] = mixer.clipAction(clip);
    });
    if (actions.die) {
      actions.die.setLoop(THREE.LoopOnce, 1);
      actions.die.clampWhenFinished = true; // freeze on its back
    }

    modelReady = true;
    // Python starts the pet in WALK state; begin that animation as soon as
    // the model is ready so it doesn't glide until the first state change.
    play("walk", 0);
    window.pet.ready = true;
    var ld = document.getElementById("loading");
    if (ld) ld.remove();
    console.log(
      "[pet] model loaded, clips: " + Object.keys(actions).join(", "),
    );
  }

  function init() {
    if (
      typeof THREE === "undefined" ||
      typeof THREE.GLTFLoader === "undefined"
    ) {
      fail("three.js failed to initialise");
      return;
    }
    clock = new THREE.Clock();
    scene = new THREE.Scene();
    camera = new THREE.PerspectiveCamera(40, 1, 0.01, 100);
    camera.position.set(0, 2.6, 6.2);
    camera.lookAt(0, 0.4, 0);

    try {
      renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true });
    } catch (err) {
      fail("WebGL initialization failed: " + err.message);
      return;
    }
    renderer.setSize(SIZE, SIZE);
    renderer.setPixelRatio(window.devicePixelRatio || 1);
    renderer.setClearColor(0x000000, 0);
    if ("outputEncoding" in renderer && THREE.sRGBEncoding) {
      renderer.outputEncoding = THREE.sRGBEncoding; // correct texture colours
    }
    renderer.domElement.addEventListener("webglcontextlost", function (e) {
      e.preventDefault();
      fail("WebGL context lost - restart the pet");
    });
    document.body.appendChild(renderer.domElement);

    scene.add(new THREE.AmbientLight(0xffffff, 0.85));
    var key = new THREE.DirectionalLight(0xffffff, 1.15);
    key.position.set(4, 8, 6);
    scene.add(key);
    var rim = new THREE.DirectionalLight(0xaaccff, 0.35);
    rim.position.set(-5, 3, -6);
    scene.add(rim);

    pivot = new THREE.Group();
    scene.add(pivot);

    new THREE.GLTFLoader().load(MODEL, onModel, undefined, function (err) {
      fail("model load failed: " + err);
    });
    animate();
  }

  function animate() {
    requestAnimationFrame(animate);
    var dt = Math.min(clock.getDelta(), 0.1);
    if (mixer) mixer.update(dt);
    if (renderer) renderer.render(scene, camera);
  }

  window.pet = {
    ready: false,
    setState: play,
    setFacing: setFacing,
    setOpacity: setOpacity,
  };

  init();
})();
