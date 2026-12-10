import { useEffect, useRef } from "react";

/**
 * Animated backdrop for the auth screens (canvas, 30fps, pauses when hidden):
 *  - a dot grid that falls off radially from just above the card's centre,
 *  - a slow ripple ring travelling outward that lights the dots it crosses,
 *  - occasional "pings": one far-away dot sends out a small expanding ring,
 *  - a purple glow that breathes.
 * Reduced motion renders one still frame.
 */
const STEP = 26; // grid pitch in px
const PALETTE = {
  dark: { glow: "168,85,247", dot: "148,163,184", ring: "192,132,252", ping: "233,213,255", pingLine: "168,85,247", k: 1 },
  light: { glow: "88,28,135", dot: "107,104,99", ring: "88,28,135", ping: "88,28,135", pingLine: "88,28,135", k: 0.8 },
};

interface Ping { x: number; y: number; t0: number }

export default function AuthField() {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current!;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let w = 0, h = 0, cols = 0, rows = 0, cx = 0, cy = 0, reach = 1;
    let raf = 0, lastFrame = 0, nextPing = 0;
    const pings: Ping[] = [];

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = canvas.clientWidth; h = canvas.clientHeight;
      canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      cols = Math.ceil(w / STEP) + 1; rows = Math.ceil(h / STEP) + 1;
      cx = w / 2; cy = h * 0.46;                                   // focal point: slightly above centre
      reach = Math.hypot(Math.max(cx, w - cx), Math.max(cy, h - cy)); // distance to the farthest corner
    };

    const draw = (now: number) => {
      const t = now / 1000;
      const pal = PALETTE[document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark"];
      ctx.clearRect(0, 0, w, h);

      // breathing glow
      const gr = Math.min(Math.max(w, h) * 0.55, 520) * (1 + 0.04 * Math.sin(t * 0.5));
      const glow = ctx.createRadialGradient(cx, cy, 0, cx, cy, gr);
      glow.addColorStop(0, `rgba(${pal.glow},${0.16 * pal.k})`);
      glow.addColorStop(0.55, `rgba(${pal.glow},${0.05 * pal.k})`);
      glow.addColorStop(1, `rgba(${pal.glow},0)`);
      ctx.fillStyle = glow;
      ctx.fillRect(0, 0, w, h);

      // dot grid + travelling ripple
      const x0 = (w - (cols - 1) * STEP) / 2, y0 = (h - (rows - 1) * STEP) / 2;
      const front = (t * 90) % (reach + 260);
      for (let i = 0; i < cols; i++) {
        for (let j = 0; j < rows; j++) {
          const x = x0 + i * STEP, y = y0 + j * STEP;
          const d = Math.hypot(x - cx, y - cy);
          const falloff = Math.pow(Math.max(0, 1 - d / reach), 1.6);
          const ring = Math.exp(-((d - front) ** 2) / 2600);
          const shimmer = (0.5 + 0.5 * Math.sin(x * 0.012 + t * 0.6) * Math.cos(y * 0.014 - t * 0.45)) * 0.07;
          const alpha = (0.07 + shimmer + ring * 0.55) * falloff * pal.k;
          if (alpha < 0.004) continue;
          ctx.fillStyle = `rgba(${ring > 0.08 ? pal.ring : pal.dot},${alpha})`;
          ctx.beginPath(); ctx.arc(x, y, 0.9 + ring * 0.9, 0, Math.PI * 2); ctx.fill();
        }
      }

      // pings
      for (let n = pings.length - 1; n >= 0; n--) {
        const p = pings[n], life = (now - p.t0) / 1800;
        if (life >= 1) { pings.splice(n, 1); continue; }
        const e = 1 - Math.pow(1 - life, 3); // ease-out cubic
        ctx.strokeStyle = `rgba(${pal.pingLine},${0.55 * (1 - life) * pal.k})`; ctx.lineWidth = 1;
        ctx.beginPath(); ctx.arc(p.x, p.y, 2 + e * 20, 0, Math.PI * 2); ctx.stroke();
        ctx.fillStyle = `rgba(${pal.ping},${0.9 * (1 - life) * pal.k})`;
        ctx.beginPath(); ctx.arc(p.x, p.y, 1.8, 0, Math.PI * 2); ctx.fill();
      }
    };

    const frame = (now: number) => {
      raf = requestAnimationFrame(frame);
      if (now - lastFrame < 33) return; // ~30fps is plenty for ambient motion
      lastFrame = now;
      if (now > nextPing) {
        const x0 = (w - (cols - 1) * STEP) / 2, y0 = (h - (rows - 1) * STEP) / 2;
        const x = x0 + Math.floor(Math.random() * cols) * STEP, y = y0 + Math.floor(Math.random() * rows) * STEP;
        if (Math.abs(x - cx) > 240 || Math.abs(y - cy) > 260) pings.push({ x, y, t0: now }); // keep clear of the card
        nextPing = now + 900 + Math.random() * 1400;
      }
      draw(now);
    };

    const onVisibility = () => {
      cancelAnimationFrame(raf);
      if (!document.hidden && !reduced) raf = requestAnimationFrame(frame);
    };

    resize();
    if (reduced) draw(2600); else raf = requestAnimationFrame(frame);
    const ro = new ResizeObserver(() => { resize(); if (reduced) draw(2600); });
    ro.observe(canvas);
    document.addEventListener("visibilitychange", onVisibility);
    return () => { cancelAnimationFrame(raf); ro.disconnect(); document.removeEventListener("visibilitychange", onVisibility); };
  }, []);

  return <canvas ref={ref} className="auth-field" aria-hidden="true" />;
}
