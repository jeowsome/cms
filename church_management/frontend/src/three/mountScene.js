/**
 * Runs a three.js scene as a backdrop inside `host`, without getting in the way:
 * about 30 frames a second, never while off screen or in a hidden tab, and it
 * steps aside (onGone) when the browser can't draw it well. `still` draws one
 * finished picture and never moves, for people who asked for less motion.
 *
 * `make()` returns { scene, camera, resize(w, h, dpr), frame(seconds), ...rest }.
 * Load this file with import(), so three.js never holds up a page.
 */
import { WebGLRenderer } from "three";

const FRAME_MS = 31;

export function mountScene(host, make, { onReady, onGone, antialias = false, still = false } = {}) {
  // Throws without WebGL, or when it would be drawn by the processor alone.
  const renderer = new WebGLRenderer({ alpha: true, antialias, powerPreference: "low-power", failIfMajorPerformanceCaveat: true });
  renderer.setClearColor(0x000000, 0);
  const canvas = renderer.domElement;
  canvas.style.cssText = "position:absolute;inset:0;width:100%;height:100%";
  const view = make();
  const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
  let raf = 0;
  let visible = false;
  let gone = false;
  let clock = 0;
  let last = 0;

  const fit = () => {
    const { width, height } = host.getBoundingClientRect();
    if (!width || !height) return;
    renderer.setPixelRatio(dpr);
    renderer.setSize(width, height, false);
    view.resize(width, height, dpr);
    if (still) view.frame(1e3);
    renderer.render(view.scene, view.camera); // resizing clears the canvas
  };
  const draw = (now) => {
    raf = requestAnimationFrame(draw);
    if (now - last < FRAME_MS) return;
    clock += Math.min(0.1, (now - last) / 1000); // no jump after a pause
    last = now;
    view.frame(clock);
    renderer.render(view.scene, view.camera);
  };
  const update = () => {
    const run = !still && !gone && visible && !document.hidden;
    if (run && !raf) {
      last = performance.now();
      raf = requestAnimationFrame(draw);
    } else if (!run && raf) {
      cancelAnimationFrame(raf);
      raf = 0;
    }
  };
  const sizes = new ResizeObserver(fit);
  const seen = new IntersectionObserver(([e]) => { visible = e.isIntersecting; update(); });
  const destroy = () => {
    if (gone) return;
    gone = true;
    update();
    sizes.disconnect();
    seen.disconnect();
    document.removeEventListener("visibilitychange", update);
    canvas.removeEventListener("webglcontextlost", lost);
    view.scene.traverse((o) => { o.geometry?.dispose(); o.material?.dispose(); });
    renderer.dispose();
    renderer.forceContextLoss(); // browsers allow only a few at a time
    canvas.remove();
  };
  const lost = () => { destroy(); onGone?.(); };
  canvas.addEventListener("webglcontextlost", lost);
  document.addEventListener("visibilitychange", update);

  host.append(canvas);
  fit();
  sizes.observe(host);
  seen.observe(host);
  onReady?.();
  return { view, destroy };
}
