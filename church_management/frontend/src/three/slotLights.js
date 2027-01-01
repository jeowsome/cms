/**
 * One light per slot of a month's lineup, standing like a choir on risers: a
 * column per service, a step per slot. Filled slots fly to their place and
 * glow; open ones drift around as faint points.
 */
import { AdditiveBlending, BufferAttribute, BufferGeometry, PerspectiveCamera, Points, Scene, ShaderMaterial } from "three";

const MAX = 400;

export function slotLights(services) {
  const scene = new Scene();
  const camera = new PerspectiveCamera(32, 1, 0.1, 60);
  const half = Math.tan((16 * Math.PI) / 180) * 10;
  const attr = (size) => new BufferAttribute(new Float32Array(MAX * size), size);
  const geometry = new BufferGeometry();
  const home = attr(3), from = attr(3), on = attr(1), info = attr(2); // info: evening?, seed
  geometry.setAttribute("position", home);
  geometry.setAttribute("aFrom", from);
  geometry.setAttribute("aOn", on);
  geometry.setAttribute("aInfo", info);
  for (let i = 0; i < MAX; i++) {
    from.setXYZ(i, Math.random() * 2 - 1, Math.random() * 2 - 1, Math.random() * 2 - 1);
    info.setY(i, Math.random());
  }
  const uniforms = { uTime: { value: 0 }, uPx: { value: 1 }, uWide: { value: 5 } };
  const points = new Points(geometry, new ShaderMaterial({
    uniforms, transparent: true, depthTest: false, depthWrite: false, blending: AdditiveBlending,
    vertexShader: `attribute vec3 aFrom; attribute float aOn; attribute vec2 aInfo;
      uniform float uTime, uPx, uWide; varying vec3 vC; varying float vA; varying float vOn;
      void main() {
        float s = aInfo.y, k = aOn * aOn * (3.0 - 2.0 * aOn);
        vec3 drift = vec3(sin(uTime * 0.23 + s * 50.0), cos(uTime * 0.19 + s * 70.0), sin(uTime * 0.17 + s * 30.0));
        vec3 a = aFrom * vec3(uWide * 0.95, ${(half * 0.8).toFixed(2)}, 1.5) + drift * 0.35;
        vec3 b = position * vec3(uWide, 1.0, 1.0) + drift * 0.025;
        vec3 p = mix(a, b, k); p.y += sin(k * 3.14159) * 0.5 * (s - 0.3);
        vC = mix(vec3(0.82, 0.78, 0.78), mix(vec3(1.0, 0.74, 0.36), vec3(0.64, 0.48, 1.0), aInfo.x), k);
        vA = mix(0.42, 1.0, k) * (0.85 + 0.15 * sin(uTime * (0.8 + s) + s * 60.0));
        vOn = k;
        vec4 v = modelViewMatrix * vec4(p, 1.0);
        gl_Position = projectionMatrix * v;
        gl_PointSize = uPx * mix(6.0, 38.0, k) * 10.0 / -v.z;
      }`,
    fragmentShader: `varying vec3 vC; varying float vA; varying float vOn;
      void main() {
        float d = length(gl_PointCoord - 0.5) * 2.0;
        float core = smoothstep(0.34, 0.16, d), halo = pow(max(0.0, 1.0 - d), 2.2) * 0.55;
        float soft = smoothstep(1.0, 0.1, d);
        gl_FragColor = vec4(mix(vC, vec3(1.0, 0.97, 0.9), core * 0.55 * vOn), mix(soft, core + halo, vOn) * vA);
      }`,
  }));
  points.frustumCulled = false;
  scene.add(points);

  let want = [];
  let wait = []; // a short, different wait per light, so they arrive one after another
  function update(list) {
    const before = want.length;
    want = [];
    const rows = Math.max(1, ...list.map((s) => s.slots.length));
    list.forEach((s, c) => s.slots.forEach((filled, r) => {
      const i = want.length;
      if (i >= MAX) return;
      const step = rows > 1 ? r / (rows - 1) : 0;
      // Services of one Sunday stand close together.
      const sunday = Math.floor(c / 2), last = Math.max(1, Math.ceil(list.length / 2));
      const x = ((sunday + 0.5) / last) * 2 - 1 + ((c % 2 ? 0.21 : -0.21) * 2) / last;
      home.setXYZ(i, x * 0.94, (step - 0.5) * half * 1.55, -step * 1.6);
      info.setX(i, s.evening ? 1 : 0);
      want.push(filled ? 1 : 0);
      if (i >= before) on.setX(i, 0);
    }));
    wait = want.map((w, i) => (w > on.getX(i) ? 0.3 + Math.random() * 1.6 : 0));
    geometry.setDrawRange(0, want.length);
    home.needsUpdate = info.needsUpdate = on.needsUpdate = true;
  }
  update(services || []);

  let last = 0;
  return {
    scene,
    camera,
    update,
    resize(w, h, dpr) {
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      uniforms.uWide.value = half * camera.aspect * 0.96;
      uniforms.uPx.value = dpr * Math.min(1, Math.max(0.55, w / 760));
      this.frame(last);
    },
    frame(t) {
      const dt = Math.min(0.1, t - last);
      last = t;
      want.forEach((w, i) => {
        if (wait[i] > 0) { wait[i] -= dt; return; }
        const k = on.getX(i);
        if (k !== w) on.setX(i, w > k ? Math.min(w, k + dt / 1.3) : Math.max(w, k - dt / 1.3));
      });
      on.needsUpdate = true;
      uniforms.uTime.value = t;
      camera.position.set(Math.sin(t * 0.16) * 0.7, 0.25, 10);
      camera.lookAt(0, 0, 0);
    },
  };
}
