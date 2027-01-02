/**
 * Sunbeams from the upper right with dust drifting through them: the home
 * page's hero light (public/js/light.js), fitted to wide, low headers.
 *
 * With `light` ({ progress: 0-1, scrolled: px }, read on every frame) the dust
 * moves with the page, the beams brighten while it moves, and a line of light
 * along the bottom edge runs as far as the page has been read.
 */
import { AdditiveBlending, BufferAttribute, BufferGeometry, Camera, Mesh, PlaneGeometry, Points, Scene, ShaderMaterial, Vector2 } from "three";

const GOLD = "vec3(0.98, 0.80, 0.22)";
const WARM = "vec3(1.0, 0.95, 0.80)";
// How strongly the beams light a point. `p` is 0-1 across, 0-1 up.
const BEAM = `
uniform float uTime; uniform float uAspect;
float beam(vec2 p) {
  vec2 d = p - vec2(0.80, 1.35); d.x *= uAspect;
  float a = atan(d.x, -d.y);
  float r = 0.5 + 0.5 * sin(a * 9.0 + uTime * 0.11);
  r *= 0.55 + 0.45 * sin(a * 21.0 - uTime * 0.17 + 1.7);
  r += 0.35 * (0.5 + 0.5 * sin(a * 37.0 + uTime * 0.07));
  return r * smoothstep(2.6, 0.1, length(d)) * smoothstep(1.6, 0.6, abs(a + 0.35));
}`;

export function sunbeams(light) {
  const scene = new Scene();
  const uniforms = { uTime: { value: 0 }, uAspect: { value: 1 }, uPx: { value: 1 }, uGain: { value: 1 },
    uDrift: { value: 0 }, uRush: { value: 0 }, uProgress: { value: 0 }, uSize: { value: new Vector2(1, 1) } };
  const base = { uniforms, transparent: true, depthTest: false, depthWrite: false, blending: AdditiveBlending };
  const rays = new Mesh(new PlaneGeometry(2, 2), new ShaderMaterial({
    ...base,
    vertexShader: "varying vec2 vP; void main() { vP = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }",
    fragmentShader: `varying vec2 vP; uniform float uGain; uniform float uRush; ${BEAM}
      void main() { gl_FragColor = vec4(mix(${GOLD}, ${WARM}, 0.35), beam(vP) * (0.42 + 0.3 * uRush) * uGain); }`,
  }));
  rays.frustumCulled = false;

  const n = window.matchMedia("(max-width: 767px)").matches ? 70 : 180;
  const fill = (size) => new BufferAttribute(Float32Array.from({ length: n * size }, Math.random), size);
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", fill(3));
  geometry.setAttribute("aSeed", fill(1));
  const dust = new Points(geometry, new ShaderMaterial({
    ...base,
    vertexShader: `attribute float aSeed; uniform float uPx; uniform float uDrift; uniform float uRush; varying float vA; ${BEAM}
      void main() {
        float near = position.z;
        vec2 p = position.xy;
        p.x = fract(p.x + sin(uTime * 0.13 + aSeed * 40.0) * 0.012 - uTime * 0.0025 * (0.4 + near));
        p.y = fract(p.y + (uTime * 0.02 + uDrift) * (0.35 + near));
        float edge = smoothstep(0.0, 0.15, p.y) * smoothstep(1.0, 0.85, p.y);
        vA = edge * (0.12 + 0.95 * beam(p) + 0.35 * uRush) * (0.6 + 0.4 * sin(uTime * 0.9 + aSeed * 60.0));
        gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
        gl_PointSize = uPx * mix(1.8, 5.5, near * near);
      }`,
    fragmentShader: `varying float vA;
      void main() { gl_FragColor = vec4(${WARM}, smoothstep(0.5, 0.05, length(gl_PointCoord - 0.5)) * vA); }`,
  }));
  dust.frustumCulled = false;
  scene.add(rays, dust);

  if (light) {
    // The line, with a spark at its end. Sizes are in CSS pixels.
    const line = new Mesh(new PlaneGeometry(2, 2), new ShaderMaterial({
      ...base,
      vertexShader: "varying vec2 vP; void main() { vP = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }",
      fragmentShader: `varying vec2 vP; uniform vec2 uSize; uniform float uProgress; uniform float uRush; uniform float uTime;
        void main() {
          vec2 p = vP * uSize;
          float end = uProgress * uSize.x;
          float on = smoothstep(0.0, 24.0, end);
          float trail = smoothstep(end + 1.0, end - 1.0, p.x) * mix(0.35, 1.0, p.x / max(end, 1.0));
          float core = smoothstep(2.6, 1.4, p.y) * trail;
          float glow = exp(-p.y * 0.22) * trail * (0.20 + 0.25 * uRush);
          float d = length((p - vec2(end, 1.5)) * vec2(0.55, 1.0));
          float spark = exp(-d * 0.16) * (0.55 + 0.45 * uRush + 0.08 * sin(uTime * 2.0));
          gl_FragColor = vec4(mix(${GOLD}, ${WARM}, clamp(spark, 0.0, 1.0)), min(1.0, core + glow + spark) * on);
        }`,
    }));
    line.frustumCulled = false;
    scene.add(line);
  }
  let clock = 0;
  let at = light?.scrolled || 0;
  return {
    scene,
    camera: new Camera(),
    resize(w, h, dpr) { uniforms.uAspect.value = Math.min(w / h, 4.5); uniforms.uPx.value = dpr; uniforms.uGain.value = w < 640 ? 0.6 : 1; uniforms.uSize.value.set(w, h); },
    frame(t) {
      const dt = Math.min(0.1, t - clock);
      clock = t;
      uniforms.uTime.value = t;
      if (!light) return;
      const ease = 1 - Math.exp(-dt * 8);
      const moved = light.scrolled - at;
      at = light.scrolled;
      uniforms.uDrift.value += Math.max(-0.06, Math.min(0.06, moved * 0.0004)); // a jump isn't a storm
      const rush = Math.min(1, Math.abs(moved) / 90);
      uniforms.uRush.value += (rush - uniforms.uRush.value) * (rush > uniforms.uRush.value ? ease : ease * 0.35);
      uniforms.uProgress.value += (light.progress - uniforms.uProgress.value) * ease;
    },
  };
}
