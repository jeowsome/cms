/**
 * Stage lights: soft beams sweeping slowly from above, with dust that lights up
 * as it drifts through them. Warm gold for a morning service, violet and rose
 * for an evening one.
 */
import {
  AdditiveBlending, BufferAttribute, BufferGeometry, ConeGeometry, Mesh, PerspectiveCamera, Points, Scene, ShaderMaterial, Vector3,
} from "three";

const LENGTH = 12;
// x: across the banner (-1 left, 1 right); aim/swing in radians; power keeps the
// side with the text dimmer.
const LIGHTS = [
  { x: -0.55, z: -2.0, aim: 0.30, swing: 0.16, speed: 0.23, radius: 2.3, power: 0.34 },
  { x: 0.12, z: -1.0, aim: -0.22, swing: 0.20, speed: 0.17, radius: 2.6, power: 0.46 },
  { x: 0.58, z: 0.0, aim: 0.26, swing: 0.18, speed: 0.20, radius: 2.9, power: 0.85 },
  { x: 0.95, z: -1.4, aim: -0.42, swing: 0.15, speed: 0.26, radius: 2.8, power: 0.95 },
];
const PALETTES = {
  Morning: [[1.0, 0.72, 0.36], [1.0, 0.56, 0.38], [1.0, 0.80, 0.46], [1.0, 0.62, 0.34]],
  Evening: [[0.56, 0.38, 1.0], [0.98, 0.30, 0.58], [0.46, 0.42, 1.0], [0.86, 0.34, 0.86]],
};
const N = LIGHTS.length;

export function stageLights(service) {
  const scene = new Scene();
  const camera = new PerspectiveCamera(40, 1, 0.1, 60);
  camera.position.z = 10;
  const top = Math.tan((20 * Math.PI) / 180) * 10;

  const palette = (name) => (PALETTES[name] || PALETTES.Morning).map((c) => new Vector3(...c));
  const colors = palette(service);
  let want = palette(service);
  const shared = {
    uTime: { value: 0 }, uPx: { value: 1 }, uGain: { value: 1 }, uHalf: { value: new Vector3(6, top, 3) },
    uFrom: { value: LIGHTS.map(() => new Vector3()) }, uDir: { value: LIGHTS.map(() => new Vector3(0, -1, 0)) },
    uColor: { value: colors }, uPower: { value: LIGHTS.map((l) => l.power) },
  };
  const light = { transparent: true, depthTest: false, depthWrite: false, blending: AdditiveBlending };

  const beams = LIGHTS.map((l, i) => {
    const geometry = new ConeGeometry(l.radius, LENGTH, 40, 1, true);
    geometry.translate(0, -LENGTH / 2, 0); // swing from the lamp, not the middle
    const mesh = new Mesh(geometry, new ShaderMaterial({
      ...light,
      uniforms: { uTime: shared.uTime, uGain: shared.uGain, uTint: { value: colors[i] }, uPower: { value: l.power }, uSeed: { value: i * 2.7 } },
      vertexShader: `varying float vAlong; varying vec3 vN; varying vec3 vV; varying vec3 vP;
        void main() {
          vAlong = -position.y / ${LENGTH.toFixed(1)};
          vec4 p = modelViewMatrix * vec4(position, 1.0);
          vN = normalMatrix * normal; vV = -p.xyz; vP = (modelMatrix * vec4(position, 1.0)).xyz;
          gl_Position = projectionMatrix * p;
        }`,
      fragmentShader: `varying float vAlong; varying vec3 vN; varying vec3 vV; varying vec3 vP;
        uniform float uTime, uPower, uSeed, uGain; uniform vec3 uTint;
        void main() {
          float soft = pow(abs(dot(normalize(vN), normalize(vV))), 2.6);
          float haze = 0.78 + 0.22 * sin(vP.x * 0.9 + vP.y * 1.3 + uTime * 0.35 + uSeed) * sin(vP.y * 0.7 - uTime * 0.22 + uSeed);
          float fall = pow(1.0 - vAlong, 1.5) * smoothstep(0.0, 0.03, vAlong);
          gl_FragColor = vec4(uTint, soft * haze * fall * uPower * uGain * 0.62);
        }`,
    }));
    scene.add(mesh);
    return mesh;
  });

  const n = window.matchMedia("(max-width: 767px)").matches ? 150 : 320;
  const fill = (size) => new BufferAttribute(Float32Array.from({ length: n * size }, Math.random), size);
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", fill(3));
  geometry.setAttribute("aSeed", fill(1));
  const dust = new Points(geometry, new ShaderMaterial({
    ...light,
    uniforms: shared,
    vertexShader: `attribute float aSeed; uniform float uTime, uPx; uniform vec3 uHalf;
      uniform vec3 uFrom[${N}]; uniform vec3 uDir[${N}]; uniform vec3 uColor[${N}]; uniform float uPower[${N}];
      varying vec3 vC; varying float vA;
      void main() {
        vec3 q = position;
        q.x = fract(q.x + uTime * 0.006 * (aSeed - 0.35) + sin(uTime * 0.16 + aSeed * 40.0) * 0.012);
        q.y = fract(q.y + uTime * 0.010 * (0.4 + aSeed));
        float edge = smoothstep(0.0, 0.1, q.y) * smoothstep(1.0, 0.9, q.y);
        vec3 p = (q * 2.0 - 1.0) * uHalf;
        vec3 c = vec3(0.0); float lit = 0.0;
        for (int i = 0; i < ${N}; i++) {
          vec3 d = p - uFrom[i];
          float on = smoothstep(0.955, 0.995, dot(normalize(d), uDir[i])) * uPower[i] * (1.0 - min(length(d) / ${LENGTH.toFixed(1)}, 1.0) * 0.6);
          lit += on; c += uColor[i] * on;
        }
        vC = mix(vec3(1.0, 0.88, 0.84), c / max(lit, 0.001), min(lit, 1.0) * 0.45);
        vA = edge * (0.14 + 0.86 * min(lit * 1.5, 1.0)) * (0.65 + 0.35 * sin(uTime * (0.6 + aSeed) + aSeed * 60.0));
        vec4 v = modelViewMatrix * vec4(p, 1.0);
        gl_Position = projectionMatrix * v;
        gl_PointSize = uPx * mix(1.8, 7.0, pow(fract(aSeed * 13.0), 3.0)) * 10.0 / -v.z;
      }`,
    fragmentShader: `varying vec3 vC; varying float vA;
      void main() { gl_FragColor = vec4(vC, smoothstep(0.5, 0.08, length(gl_PointCoord - 0.5)) * vA); }`,
  }));
  dust.frustumCulled = false;
  scene.add(dust);

  const down = new Vector3();
  return {
    scene,
    camera,
    update(name) { want = palette(name); },
    resize(w, h, dpr) {
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      shared.uHalf.value.x = top * camera.aspect;
      shared.uPx.value = dpr;
      shared.uGain.value = Math.min(1, Math.max(0.4, camera.aspect / 2 - 0.15)); // narrow: text covers all of it
      this.frame(shared.uTime.value);
    },
    frame(t) {
      shared.uTime.value = t;
      colors.forEach((c, i) => c.lerp(want[i], 0.04));
      LIGHTS.forEach((l, i) => {
        const b = beams[i];
        b.position.set(l.x * shared.uHalf.value.x, top + 0.9, l.z);
        b.rotation.set(Math.sin(t * l.speed * 0.7 + i) * 0.08, 0, l.aim + Math.sin(t * l.speed + i * 1.9) * l.swing);
        shared.uFrom.value[i].copy(b.position);
        shared.uDir.value[i].copy(down.set(0, -1, 0).applyEuler(b.rotation));
      });
      camera.position.x = Math.sin(t * 0.11) * 0.35;
      camera.lookAt(0, 0, 0);
    },
  };
}
