/** A single burst of gold sparks and a ring of light, then a few sparks that keep floating. */
import { AdditiveBlending, BufferAttribute, BufferGeometry, Camera, Mesh, PlaneGeometry, Points, Scene, ShaderMaterial, Vector2 } from "three";

export function lightBurst(_data, host) {
  const scene = new Scene();
  const uniforms = { uTime: { value: 0 }, uPx: { value: 1 }, uSize: { value: new Vector2(1, 1) }, uFrom: { value: new Vector2() } };
  const base = { uniforms, transparent: true, depthTest: false, depthWrite: false, blending: AdditiveBlending };
  const glow = new Mesh(new PlaneGeometry(2, 2), new ShaderMaterial({
    ...base,
    vertexShader: "varying vec2 vP; void main() { vP = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }",
    fragmentShader: `varying vec2 vP; uniform float uTime; uniform vec2 uSize, uFrom;
      void main() {
        float d = length(vP * uSize - uFrom);
        float ring = smoothstep(26.0, 0.0, abs(d - uTime * 260.0)) * exp(-uTime * 2.6) * 0.55;
        float core = exp(-d / 70.0) * (0.20 + 0.65 * exp(-uTime * 2.0));
        gl_FragColor = vec4(1.0, 0.86, 0.52, ring + core);
      }`,
  }));
  glow.frustumCulled = false;

  const n = window.matchMedia("(max-width: 767px)").matches ? 150 : 260;
  const geometry = new BufferGeometry();
  geometry.setAttribute("position", new BufferAttribute(Float32Array.from({ length: n * 3 }, Math.random), 3));
  const sparks = new Points(geometry, new ShaderMaterial({
    ...base,
    vertexShader: `uniform float uTime, uPx; uniform vec2 uSize, uFrom; varying float vA; varying float vS;
      void main() {
        float s = position.z; vS = s;
        float a = position.x * 6.28318;
        float reach = mix(0.25, 1.0, position.y) * max(uSize.x * 0.5, uSize.y);
        float out_ = 1.0 - exp(-uTime * mix(1.6, 3.4, s));
        vec2 p = uFrom + vec2(cos(a), sin(a)) * reach * out_;
        p.y -= 16.0 * (1.0 - exp(-uTime * 0.5)) * uTime * step(s, 0.7) ;
        p += vec2(sin(uTime * 0.5 + s * 40.0), cos(uTime * 0.4 + s * 60.0)) * 6.0;
        float twinkle = 0.65 + 0.35 * sin(uTime * (1.5 + s * 2.0) + s * 90.0);
        vA = (s > 0.7 ? mix(1.0, 0.55, smoothstep(1.0, 3.0, uTime)) : exp(-uTime * 0.9)) * twinkle;
        gl_Position = vec4(p / uSize * 2.0 - 1.0, 0.0, 1.0);
        gl_PointSize = uPx * mix(2.0, 7.0, fract(s * 17.0));
      }`,
    fragmentShader: `varying float vA; varying float vS;
      void main() { gl_FragColor = vec4(mix(vec3(1.0, 0.78, 0.32), vec3(1.0, 0.96, 0.84), fract(vS * 7.0)), smoothstep(0.5, 0.06, length(gl_PointCoord - 0.5)) * vA); }`,
  }));
  sparks.frustumCulled = false;
  scene.add(glow, sparks);
  return {
    scene,
    camera: new Camera(),
    resize(w, h, dpr) {
      uniforms.uSize.value.set(w, h);
      uniforms.uPx.value = dpr;
      const box = host.getBoundingClientRect();
      const t = host.parentElement.parentElement.querySelector("[data-burst]")?.getBoundingClientRect();
      if (t) uniforms.uFrom.value.set(t.left + t.width / 2 - box.left, h - (t.top + t.height / 2 - box.top));
      else uniforms.uFrom.value.set(w / 2, h / 2);
    },
    frame(t) { uniforms.uTime.value = t; },
  };
}
