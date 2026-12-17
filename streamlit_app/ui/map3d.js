// JanSetu AI - 3D map of Andhra Pradesh and Telangana districts (three.js, vendored).
// Python gets the chosen state back through setStateValue("state", "AP" | "TS" | null).
// Data shown here is our own static map file; no user or model text is rendered as HTML.

const PALETTE = {
  TS: ["#8DB580", "#9FC492", "#7FAB73", "#B5CF9B", "#6E9C64"],
  AP: ["#A9C9D6", "#9CC0CF", "#B8D3DD", "#8FB6C6", "#C3DAE2"],
  muted: "#DCE4DE",
  side: { TS: "#5F8F5A", AP: "#6E97A8" },
  turmeric: "#E0B44C",
};
const STATE_NAMES = { AP: "Andhra Pradesh", TS: "Telangana" };
const BASE_DEPTH = 0.32;

export default function (component) {
  const { parentElement, data, setStateValue } = component;
  const root = parentElement;

  // Re-render from Python: only refresh the selection, never rebuild the scene.
  if (root.__jansetu) {
    root.__jansetu.select(data?.selected ?? null, false);
    return;
  }

  const wrap = document.createElement("div");
  wrap.className = "js-map";
  wrap.innerHTML = `
    <div class="js-stage" aria-hidden="true"></div>
    <div class="js-tip" role="status" aria-live="polite"></div>
    <div class="js-label" data-state="TS">Telangana</div>
    <div class="js-label" data-state="AP">Andhra Pradesh</div>
    <div class="js-legend" role="group" aria-label="Filter schemes by state">
      <button type="button" data-pick="">All schemes</button>
      <button type="button" data-pick="AP">Andhra Pradesh</button>
      <button type="button" data-pick="TS">Telangana</button>
    </div>
    <p class="js-hint">Drag to turn the map. Click a district to see its state's schemes.</p>
    <p class="js-credit"></p>`;
  root.appendChild(wrap);

  const stage = wrap.querySelector(".js-stage");
  const tip = wrap.querySelector(".js-tip");
  const labels = [...wrap.querySelectorAll(".js-label")];
  const buttons = [...wrap.querySelectorAll(".js-legend button")];
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  let current = data?.selected ?? null;
  let api = { select: () => {} };
  root.__jansetu = { select: (s, notify) => api.select(s, notify) };

  const pick = (value, notify = true) => {
    current = value || null;
    buttons.forEach((b) => b.setAttribute("aria-pressed", String((b.dataset.pick || null) === current)));
    if (notify) setStateValue("state", current);
  };
  buttons.forEach((b) =>
    b.addEventListener("click", () => {
      const v = b.dataset.pick || null;
      api.select(v === current ? null : v, true);
    })
  );
  api.select = (s, notify) => pick(s, notify);
  pick(current, false);

  let disposed = false;
  let cleanup = () => {};

  (async () => {
    let THREE, OrbitControls, map;
    try {
      // Component code runs from a blob: URL, so resolve paths against the page address.
      // Relative to the app's own path: "/" locally, "/~/+/" on Streamlit Community Cloud.
      const base = window.location.origin + window.location.pathname.replace(/[^/]*$/, "");
      const abs = (p) => new URL(p, base).href;
      THREE = await import(abs(data.threeUrl));
      ({ OrbitControls } = await import(abs(data.controlsUrl)));
      map = await (await fetch(abs(data.mapUrl))).json();
    } catch (err) {
      console.error("JanSetu map failed to load:", err);
      stage.innerHTML = '<p class="js-fallback">The 3D map could not load. Use the buttons below to filter schemes.</p>';
      return;
    }
    if (disposed) return;
    wrap.querySelector(".js-credit").textContent = "Boundaries: geoBoundaries (LGD data), ODbL";
    wrap.querySelector(".js-credit").title = map.attribution;
    wrap.classList.add("ready");

    const width = () => stage.clientWidth || 800;
    const height = () => stage.clientHeight || 440;

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(width(), height());
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.05;
    stage.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(30, width() / height(), 0.1, 200);
    // Narrow screens need the camera further back so the whole map fits.
    const target = new THREE.Vector3(0, 0, 1.15);
    const home = new THREE.Vector3(0.5, 17.5, 13.2);
    // Narrow screens: widen the horizontal view by raising the vertical field of view.
    const fitFov = () => {
      const aspect = width() / height();
      const hFov = 2 * Math.atan(Math.tan((30 * Math.PI) / 360) * 2.0); // horizontal view the desktop layout needs
      const vFov = (2 * Math.atan(Math.tan(hFov / 2) / aspect) * 180) / Math.PI;
      return Math.min(62, Math.max(30, vFov));
    };
    camera.fov = fitFov();
    camera.updateProjectionMatrix();
    camera.position.copy(reduceMotion ? home : new THREE.Vector3(-7, 11, 18));

    scene.add(new THREE.HemisphereLight("#F6F9FF", "#C9D8C6", 1.25));
    const sun = new THREE.DirectionalLight("#FFF1DA", 1.9);
    sun.position.set(-6, 14, 6);
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    Object.assign(sun.shadow.camera, { left: -9, right: 9, top: 9, bottom: -9, near: 1, far: 40 });
    sun.shadow.radius = 4;
    scene.add(sun);

    const ground = new THREE.Mesh(
      new THREE.PlaneGeometry(60, 60),
      new THREE.ShadowMaterial({ opacity: 0.13 })
    );
    ground.rotation.x = -Math.PI / 2;
    ground.receiveShadow = true;
    scene.add(ground);

    // Districts: extrude each polygon ring, lay the map flat (north away from the viewer).
    const group = new THREE.Group();
    group.rotation.x = -Math.PI / 2;
    scene.add(group);
    const meshes = [];
    const stateCenters = { AP: [0, 0, 0], TS: [0, 0, 0] };
    const counts = { AP: 0, TS: 0 };

    map.districts.forEach((d, i) => {
      const shapes = d.rings.map((ring) => new THREE.Shape(ring.map(([x, y]) => new THREE.Vector2(x, y))));
      const geom = new THREE.ExtrudeGeometry(shapes, {
        depth: BASE_DEPTH, bevelEnabled: true, bevelThickness: 0.03, bevelSize: 0.025, bevelSegments: 2,
      });
      const color = new THREE.Color(PALETTE[d.state][i % PALETTE[d.state].length]);
      const top = new THREE.MeshStandardMaterial({ color: color.clone(), roughness: 0.82, metalness: 0 });
      const side = new THREE.MeshStandardMaterial({ color: new THREE.Color(PALETTE.side[d.state]), roughness: 0.9 });
      const mesh = new THREE.Mesh(geom, [top, side]);
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      mesh.userData = { name: d.name, state: d.state, base: color, lift: 1, target: 1 };
      group.add(mesh);
      meshes.push(mesh);
      d.rings[0].forEach(([x, y]) => {
        stateCenters[d.state][0] += x; stateCenters[d.state][1] += y; counts[d.state] += 1;
      });
    });
    Object.keys(stateCenters).forEach((s) => {
      stateCenters[s] = new THREE.Vector3(stateCenters[s][0] / counts[s], 0.9, -stateCenters[s][1] / counts[s]);
    });

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.target.copy(target);
    controls.enableZoom = false;
    controls.enablePan = false;
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.minPolarAngle = 0.45;
    controls.maxPolarAngle = 1.05;
    controls.minAzimuthAngle = -0.7;
    controls.maxAzimuthAngle = 0.7;
    controls.rotateSpeed = 0.6;

    let hovered = null;
    const muted = new THREE.Color(PALETTE.muted);
    const applyLook = () => {
      meshes.forEach((m) => {
        const inFocus = !current || m.userData.state === current;
        m.userData.target = m === hovered ? 2.1 : inFocus && current ? 1.55 : 1;
        m.material[0].color.copy(inFocus ? m.userData.base : m.userData.base.clone().lerp(muted, 0.7));
        if (m === hovered) m.material[0].color.lerp(new THREE.Color(PALETTE.turmeric), 0.35);
      });
    };
    api.select = (s, notify) => { pick(s, notify); applyLook(); };
    applyLook();

    const ray = new THREE.Raycaster();
    const ndc = new THREE.Vector2();
    const hit = (ev) => {
      const r = renderer.domElement.getBoundingClientRect();
      ndc.set(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1);
      ray.setFromCamera(ndc, camera);
      return ray.intersectObjects(meshes, false)[0]?.object ?? null;
    };
    let downAt = null;
    const onMove = (ev) => {
      const m = hit(ev);
      if (m !== hovered) { hovered = m; applyLook(); }
      renderer.domElement.style.cursor = m ? "pointer" : "grab";
      if (m) {
        tip.textContent = `${m.userData.name}, ${STATE_NAMES[m.userData.state]}`;
        const r = stage.getBoundingClientRect();
        tip.style.transform = `translate(${ev.clientX - r.left + 14}px, ${ev.clientY - r.top + 14}px)`;
        tip.classList.add("on");
      } else tip.classList.remove("on");
    };
    const onLeave = () => { hovered = null; tip.classList.remove("on"); applyLook(); };
    const onDown = (ev) => { downAt = [ev.clientX, ev.clientY]; };
    const onUp = (ev) => {
      if (!downAt || Math.hypot(ev.clientX - downAt[0], ev.clientY - downAt[1]) > 5) return; // a drag, not a click
      const m = hit(ev);
      if (m) api.select(m.userData.state === current ? null : m.userData.state, true);
    };
    const el = renderer.domElement;
    el.addEventListener("pointermove", onMove);
    el.addEventListener("pointerleave", onLeave);
    el.addEventListener("pointerdown", onDown);
    el.addEventListener("pointerup", onUp);

    const onResize = () => {
      camera.aspect = width() / height();
      camera.fov = fitFov();
      camera.updateProjectionMatrix();
      renderer.setSize(width(), height());
    };
    const ro = new ResizeObserver(onResize);
    ro.observe(stage);

    const v = new THREE.Vector3();
    const placeLabels = () => {
      labels.forEach((lab) => {
        v.copy(stateCenters[lab.dataset.state]).project(camera);
        lab.style.transform = `translate(-50%, -50%) translate(${(v.x * 0.5 + 0.5) * width()}px, ${(-v.y * 0.5 + 0.5) * height()}px)`;
        lab.classList.toggle("dim", Boolean(current) && current !== lab.dataset.state);
      });
    };

    const t0 = performance.now();
    const from = camera.position.clone();
    let raf = 0;
    const loop = (t) => {
      raf = requestAnimationFrame(loop);
      if (document.hidden) return;
      if (!reduceMotion) {
        const k = Math.min(1, (t - t0) / 1800);
        if (k < 1) camera.position.lerpVectors(from, home, 1 - Math.pow(1 - k, 3));
      }
      meshes.forEach((m) => {
        const u = m.userData;
        u.lift += (u.target - u.lift) * (reduceMotion ? 1 : 0.14);
        m.scale.z = u.lift;
      });
      controls.update();
      placeLabels();
      renderer.render(scene, camera);
    };
    raf = requestAnimationFrame(loop);

    cleanup = () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      controls.dispose();
      meshes.forEach((m) => { m.geometry.dispose(); m.material.forEach((x) => x.dispose()); });
      renderer.dispose();
    };
  })();

  return () => {
    disposed = true;
    cleanup();
    delete root.__jansetu;
    wrap.remove();
  };
}
