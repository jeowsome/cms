/**
 * Light on the home page, drawn with three.js:
 *  - [data-light="beams"]: sunbeams with dust drifting through them (hero);
 *  - [data-light="cross"]: scattered points of light that gather into a cross
 *    over the [data-light-target] element as the section scrolls into view.
 *
 * Decoration only. It is skipped for reduced motion, data saving and browsers
 * without WebGL, and it stops drawing while off screen or in a hidden tab.
 */
const THREE_URL = "https://cdn.jsdelivr.net/npm/three@0.188.0/build/three.module.min.js";
const GOLD = "vec3(0.98, 0.80, 0.22)";
const WARM = "vec3(1.0, 0.95, 0.80)";

const calm = matchMedia("(prefers-reduced-motion: reduce)");
const small = matchMedia("(max-width: 767px)");

// How strongly the beams light a point. `p` is 0–1 across, 0–1 up.
const BEAM = `
uniform float uTime; uniform vec2 uSource; uniform float uAspect;
float beam(vec2 p) {
  vec2 d = p - uSource; d.x *= uAspect;
  float a = atan(d.x, -d.y);
  float r = 0.5 + 0.5 * sin(a * 9.0 + uTime * 0.11);
  r *= 0.55 + 0.45 * sin(a * 21.0 - uTime * 0.17 + 1.7);
  r += 0.35 * (0.5 + 0.5 * sin(a * 37.0 + uTime * 0.07));
  return r * smoothstep(1.9, 0.05, length(d)) * smoothstep(1.5, 0.5, abs(a + 0.45));
}`;

function beams(THREE, host) {
  const uniforms = { uTime: { value: 0 }, uSource: { value: new THREE.Vector2(0.82, 1.12) }, uAspect: { value: 1 }, uPx: { value: 1 }, uFade: { value: 1 } };
  const base = { uniforms, transparent: true, depthTest: false, depthWrite: false, blending: THREE.AdditiveBlending };
  const scene = new THREE.Scene();
  const rays = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({
    ...base,
    vertexShader: "varying vec2 vP; void main() { vP = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }",
    fragmentShader: `varying vec2 vP; uniform float uFade; ${BEAM}
      void main() { float b = beam(vP); gl_FragColor = vec4(mix(${GOLD}, ${WARM}, 0.45), b * 0.30 * uFade); }`,
  }));
  rays.frustumCulled = false;

  const n = small.matches ? 130 : 340;
  const pos = new Float32Array(n * 3);
  const seed = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    pos.set([Math.random(), Math.random(), Math.random()], i * 3); // z = nearness
    seed[i] = Math.random();
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  geometry.setAttribute("aSeed", new THREE.BufferAttribute(seed, 1));
  const dust = new THREE.Points(geometry, new THREE.ShaderMaterial({
    ...base,
    vertexShader: `attribute float aSeed; uniform float uPx; varying float vA; ${BEAM}
      void main() {
        float near = position.z;
        vec2 p = position.xy;
        p.x = fract(p.x + sin(uTime * 0.13 + aSeed * 40.0) * 0.012 - uTime * 0.0025 * (0.4 + near));
        p.y = fract(p.y + uTime * 0.007 * (0.35 + near) + sin(uTime * 0.2 + aSeed * 20.0) * 0.006);
        float edge = smoothstep(0.0, 0.08, p.y) * smoothstep(1.0, 0.92, p.y);
        vA = edge * (0.10 + 0.95 * beam(p)) * (0.6 + 0.4 * sin(uTime * 0.9 + aSeed * 60.0));
        gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
        gl_PointSize = uPx * mix(2.0, 7.5, near * near);
      }`,
    fragmentShader: `varying float vA; uniform float uFade;
      void main() { float d = length(gl_PointCoord - 0.5); gl_FragColor = vec4(${WARM}, smoothstep(0.5, 0.05, d) * vA * uFade); }`,
  }));
  dust.frustumCulled = false;
  scene.add(rays, dust);

  const lean = { x: 0, to: 0 };
  addEventListener("pointermove", (e) => (lean.to = (e.clientX / innerWidth - 0.5) * 0.10), { passive: true });
  return {
    scene,
    resize(w, h, dpr) { uniforms.uAspect.value = w / h; uniforms.uPx.value = dpr; },
    frame(t) {
      lean.x += (lean.to - lean.x) * 0.03;
      uniforms.uTime.value = t;
      uniforms.uSource.value.x = 0.82 + lean.x;
      const r = host.getBoundingClientRect();
      uniforms.uFade.value = Math.min(1, Math.max(0, r.bottom / r.height + 0.1));
    },
  };
}

/** Random points on the surface of a Latin cross 1 unit tall. */
function crossPoints(n) {
  const boxes = [[0.07, 0.5, 0.07, 0, 0], [0.33, 0.07, 0.07, 0, 0.17]]; // half sizes, centre x/y
  const out = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) {
    const [w, h, d, cx, cy] = boxes[Math.random() < 0.6 ? 0 : 1];
    const p = [w, h, d].map((s) => (Math.random() * 2 - 1) * s);
    const areas = [h * d, w * d, w * h];
    let pick = Math.random() * (areas[0] + areas[1] + areas[2]);
    const face = pick < areas[0] ? 0 : (pick - areas[0]) < areas[1] ? 1 : 2;
    p[face] = [w, h, d][face] * (Math.random() < 0.5 ? -1 : 1);
    out.set([p[0] + cx, p[1] + cy, p[2]], i * 3);
  }
  return out;
}

function cross(THREE, host) {
  const target = host.parentElement.querySelector("[data-light-target]");
  const uniforms = {
    uTime: { value: 0 }, uForm: { value: 0 }, uPx: { value: 1 },
    uDims: { value: new THREE.Vector2(1, 1) }, uCenter: { value: new THREE.Vector2() }, uSize: { value: 1 },
  };
  const n = small.matches ? 1500 : 3200;
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(crossPoints(n), 3));
  geometry.setAttribute("aFrom", new THREE.BufferAttribute(Float32Array.from({ length: n * 2 }, () => Math.random() - 0.5), 2));
  geometry.setAttribute("aSeed", new THREE.BufferAttribute(Float32Array.from({ length: n }, Math.random), 1));
  const points = new THREE.Points(geometry, new THREE.ShaderMaterial({
    uniforms, transparent: true, depthTest: false, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: `
      attribute vec2 aFrom; attribute float aSeed;
      uniform float uTime, uForm, uPx, uSize; uniform vec2 uDims, uCenter;
      varying float vA; varying float vG;
      void main() {
        float k = smoothstep(aSeed * 0.45, aSeed * 0.45 + 0.55, uForm);
        k = k * k * (3.0 - 2.0 * k);
        vec2 from = aFrom * uDims * 1.05 + vec2(sin(uTime * 0.21 + aSeed * 50.0), cos(uTime * 0.17 + aSeed * 70.0)) * 18.0;
        float a = sin(uTime * 0.25) * 0.55, c = cos(a), s = sin(a);
        vec3 q = vec3(position.x * c + position.z * s, position.y, position.z * c - position.x * s);
        float depth = 1.0 / (1.0 - q.z * 0.35);
        vec2 to = uCenter + q.xy * depth * uSize + vec2(sin(uTime + aSeed * 90.0), cos(uTime * 0.8 + aSeed * 40.0)) * 0.9;
        vec2 mid = vec2(-(to - from).y, (to - from).x) * 0.18 * sin(k * 3.14159) * (aSeed - 0.3);
        vec2 p = mix(from, to, k) + mid;
        vG = aSeed;
        vA = mix(0.16, 0.62 * depth * depth, k) * (0.72 + 0.28 * sin(uTime * 1.3 + aSeed * 80.0));
        gl_Position = vec4(p / (uDims * 0.5), 0.0, 1.0);
        gl_PointSize = uPx * mix(1.6, 3.4, fract(aSeed * 7.0)) * mix(1.0, depth, k);
      }`,
    fragmentShader: `varying float vA; varying float vG;
      void main() { float d = length(gl_PointCoord - 0.5); gl_FragColor = vec4(mix(${GOLD}, ${WARM}, vG), smoothstep(0.5, 0.1, d) * vA); }`,
  }));
  points.frustumCulled = false;
  const scene = new THREE.Scene();
  scene.add(points);
  return {
    scene,
    resize(w, h, dpr) {
      const box = host.getBoundingClientRect();
      const t = target.getBoundingClientRect();
      uniforms.uDims.value.set(w, h);
      uniforms.uPx.value = dpr;
      uniforms.uSize.value = Math.min(t.height, t.width * 1.4) * 0.94;
      uniforms.uCenter.value.set(t.left + t.width / 2 - box.left - w / 2, h / 2 - (t.top + t.height / 2 - box.top));
    },
    frame(t) {
      const r = target.getBoundingClientRect();
      const seen = (innerHeight - r.top) / (innerHeight * 0.35 + r.height * 0.6);
      const want = Math.min(1, Math.max(0, seen));
      uniforms.uForm.value += (want - uniforms.uForm.value) * 0.05;
      uniforms.uTime.value = t;
    },
  };
}

function mount(THREE, host, make) {
  const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: false, powerPreference: "low-power" });
  renderer.setClearColor(0x000000, 0);
  const canvas = renderer.domElement;
  canvas.style.cssText = "position:absolute;inset:0;width:100%;height:100%;opacity:0;transition:opacity 1.4s ease";
  const camera = new THREE.Camera();
  const view = make(THREE, host);
  const dpr = Math.min(devicePixelRatio || 1, small.matches ? 1.5 : 1.75);
  let raf = 0;
  let visible = false;
  let clock = 0;
  let last = 0;

  const fit = () => {
    const { width, height } = host.getBoundingClientRect();
    if (!width || !height) return;
    renderer.setPixelRatio(dpr);
    renderer.setSize(width, height, false);
    view.resize(width, height, dpr);
  };
  const draw = (now) => {
    raf = requestAnimationFrame(draw);
    clock += Math.min(0.05, (now - last) / 1000); // no jump after a pause
    last = now;
    view.frame(clock);
    renderer.render(view.scene, camera);
  };
  const update = () => {
    const run = visible && !document.hidden && !calm.matches;
    if (run && !raf) {
      last = performance.now();
      raf = requestAnimationFrame(draw);
    } else if (!run && raf) {
      cancelAnimationFrame(raf);
      raf = 0;
    }
  };
  const leave = () => { // back to the plain page
    visible = false;
    update();
    canvas.remove();
    host.parentElement.classList.remove("is-lit");
  };
  canvas.addEventListener("webglcontextlost", leave);
  calm.addEventListener("change", () => calm.matches && leave());
  document.addEventListener("visibilitychange", update);
  new ResizeObserver(fit).observe(host);
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; update(); }, { rootMargin: "80px" }).observe(host);

  host.append(canvas);
  fit();
  host.parentElement.classList.add("is-lit");
  requestAnimationFrame(() => (canvas.style.opacity = "1"));
}

async function start() {
  const hosts = [...document.querySelectorAll("[data-light]")];
  if (!hosts.length || calm.matches || navigator.connection?.saveData) return;
  const probe = document.createElement("canvas");
  if (!probe.getContext("webgl2")) return;
  const THREE = await import(THREE_URL);
  for (const host of hosts) mount(THREE, host, host.dataset.light === "cross" ? cross : beams);
}

// After the page itself has loaded, so it never holds anything up.
const later = window.requestIdleCallback || ((fn) => setTimeout(fn, 300));
const go = () => later(() => start().catch(() => {}));
document.readyState === "complete" ? go() : addEventListener("load", go, { once: true });
