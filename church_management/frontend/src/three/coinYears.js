/**
 * Two stacks of coins for every year: collected in gold, spent in blue. One
 * coin is a fixed amount, so the heights are the figures. They drop in one by
 * one, then the whole row sways a little. Decoration for figures the page also
 * writes out.
 */
import {
  AmbientLight, CanvasTexture, Color, CylinderGeometry, DirectionalLight, InstancedMesh, Matrix4, MeshStandardMaterial,
  PerspectiveCamera, Quaternion, Scene, Sprite, SpriteMaterial, SRGBColorSpace, Vector3,
} from "three";

export const COIN = 50000;
const THICK = 0.13, R = 0.62, GAP = 1.38, STEP = 3.7;

function label(text, size) {
  const c = document.createElement("canvas");
  c.width = 256; c.height = 96;
  const g = c.getContext("2d");
  g.font = "700 66px 'Outfit Variable', Outfit, system-ui, sans-serif";
  g.textAlign = "center"; g.textBaseline = "middle"; g.fillStyle = "#fff";
  g.fillText(text, 128, 50);
  const map = new CanvasTexture(c);
  map.colorSpace = SRGBColorSpace;
  const s = new Sprite(new SpriteMaterial({ map, transparent: true, depthTest: false }));
  s.scale.set(2.5 * size, 0.94 * size, 1);
  return s;
}

/** data: { rows: [{ year, collected, spent }], year, narrow } — narrow: short, larger year names */
export function coinYears(data) {
  const scene = new Scene();
  const camera = new PerspectiveCamera(24, 1, 0.1, 200);
  const sun = new DirectionalLight(0xffffff, 2.6);
  sun.position.set(-6, 14, 12);
  const side = new DirectionalLight(0xbcd8ff, 0.9);
  side.position.set(12, 4, 6);
  scene.add(new AmbientLight(0xffffff, 1.15), sun, side);

  const rows = data.rows, mid = ((rows.length - 1) * STEP) / 2;
  const coins = [];
  rows.forEach((r, i) => ["collected", "spent"].forEach((what, k) => {
    const n = Math.max(1, Math.round(r[what] / COIN));
    for (let j = 0; j < n; j++) coins.push({ i, k, j, x: i * STEP - mid + (k ? GAP / 2 : -GAP / 2), y: (j + 0.5) * THICK, wait: i * 0.14 + k * 0.05 + j * 0.011, turn: (j * 37 + i * 11) % 7, year: r.year });
  }));
  const tall = Math.max(...coins.map((c) => c.y)) + THICK;
  const mesh = new InstancedMesh(new CylinderGeometry(R, R, THICK * 0.86, 30), new MeshStandardMaterial({ metalness: 0.15, roughness: 0.42 }), coins.length);
  mesh.frustumCulled = false;
  const gold = new Color("#ffd21a"), blue = new Color("#7fb2ea"), tint = new Color();
  const paint = (year) => coins.forEach((c, n) => {
    tint.copy(c.k ? blue : gold).multiplyScalar((c.j % 2 ? 0.9 : 1) * (year && c.year !== year ? 0.52 : 1));
    mesh.setColorAt(n, tint);
  });
  const names = rows.map((r, i) => {
    const s = label(data.narrow ? "’" + String(r.year).slice(2) : String(r.year), data.narrow ? 1.75 : 1);
    s.position.set(i * STEP - mid, data.narrow ? -1.1 : -0.75, R + 0.4);
    s.userData.year = r.year;
    scene.add(s);
    return s;
  });
  const mark = (year) => {
    paint(year);
    mesh.instanceColor.needsUpdate = true;
    names.forEach((s) => (s.material.opacity = !year || s.userData.year === year ? 1 : 0.62));
  };
  paint(data.year);
  mark(data.year);
  scene.add(mesh);

  const m = new Matrix4(), q = new Quaternion(), pos = new Vector3(), one = new Vector3(1, 1, 1), up = new Vector3(0, 1, 0), v = new Vector3();
  let settled = false, far = 40;
  const aim = new Vector3(0, tall * 0.42, 0);
  return {
    scene, camera,
    update: (d) => mark(d.year),
    /** The year nearest to a point given as a share of the width. */
    yearAt(share) {
      let best = null, near = 9;
      names.forEach((s) => {
        const d = Math.abs((v.copy(s.position).project(camera).x + 1) / 2 - share);
        if (d < near) { near = d; best = s.userData.year; }
      });
      return best;
    },
    dispose: () => names.forEach((s) => s.material.map.dispose()),
    resize(w, h) {
      camera.aspect = w / h;
      const half = Math.tan((camera.fov * Math.PI) / 360);
      // Wide enough for every year, high enough for the tallest stack and the names
      far = Math.max((mid + STEP * (data.narrow ? 0.45 : 0.62)) / (half * camera.aspect), (tall * 0.5 + 1.5) / half) + 2;
      camera.updateProjectionMatrix();
    },
    frame(t) {
      const a = Math.sin(t * 0.28) * 0.1;
      camera.position.set(Math.sin(a) * far, aim.y + far * 0.17, Math.cos(a) * far);
      camera.lookAt(aim);
      if (settled) return;
      settled = true;
      coins.forEach((c, n) => {
        const p = Math.min(1, Math.max(0, (t - c.wait) / 0.55));
        if (p < 1) settled = false;
        const fall = (1 - p) ** 2 * 9;
        pos.set(c.x + Math.sin(c.turn) * 0.035, p ? c.y + fall : 99, Math.cos(c.turn * 2) * 0.035);
        q.setFromAxisAngle(up, c.turn);
        mesh.setMatrixAt(n, m.compose(pos, q, one));
      });
      mesh.instanceMatrix.needsUpdate = true;
    },
  };
}
