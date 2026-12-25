/* OPO Omni v4 — Real NASA Deep-Space Universe Travel & Spinning 3D Venus Engine
 * Zero external dependencies. Uses real public-domain NASA imagery in ./assets/nasa/
 * Credits: NASA / JPL-Caltech / STScI / ESA (Magellan, Mariner 10, Cassini, Juno, Hubble, JWST, WISE)
 * Respects WCAG 2.2.2 Pause/Play control & prefers-reduced-motion.
 */
(function () {
  "use strict";

  window.OPO_COSMIC_ACTIVE = true;

  const NASA_WAYPOINTS = [
    { name: "SMACS 0723 Deep Field", mission: "JWST NIRCam", src: "assets/nasa/webb_deep_field.jpg", kind: "galaxy", x: 0.24, y: 0.34, scale: 0.55 },
    { name: "Andromeda Galaxy (M31)", mission: "Hubble Space Telescope", src: "assets/nasa/andromeda_hubble.jpg", kind: "galaxy", x: 0.72, y: 0.28, scale: 0.58 },
    { name: "Carina Cosmic Cliffs", mission: "JWST NIRCam", src: "assets/nasa/carina_nebula.jpg", kind: "nebula", x: 0.28, y: 0.62, scale: 0.62 },
    { name: "Saturn Ring System", mission: "Cassini-Huygens", src: "assets/nasa/saturn_cassini.jpg", kind: "planet", x: 0.74, y: 0.52, scale: 0.44 },
    { name: "Jupiter Cloud Bands", mission: "Hubble OPAL", src: "assets/nasa/jupiter_hubble.jpg", kind: "planet", x: 0.3, y: 0.4, scale: 0.42 },
    { name: "Earth", mission: "NASA DSCOVR / EPIC", src: "assets/nasa/earth_nasa.jpg", kind: "planet", x: 0.68, y: 0.64, scale: 0.34 },
    { name: "Eagle Nebula", mission: "NASA WISE", src: "assets/nasa/eagle_nebula.jpg", kind: "nebula", x: 0.5, y: 0.3, scale: 0.58 },
  ];

  const STAGE_COLORS = {
    idle: ["#38BDF8", 1.0],
    thinking: ["#9B72CB", 2.3],
    planning: ["#60A5FA", 1.8],
    swarm: ["#2DD4BF", 2.8],
    executing: ["#FBBF24", 2.1],
    skynet: ["#F87171", 2.5],
    done: ["#34D399", 1.1],
  };

  let paused = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let lastWaypoint = "SMACS 0723 Deep Field";

  function getStageMeta() {
    const fn = window.getOmniNeuroStage;
    const key = typeof fn === "function" ? fn() : "idle";
    return { key, ...(STAGE_COLORS[key] ? { color: STAGE_COLORS[key][0], speed: STAGE_COLORS[key][1] } : { color: "#38BDF8", speed: 1.0 }) };
  }

  function loadImg(src) {
    return new Promise((resolve) => {
      const im = new Image();
      im.onload = () => resolve(im);
      im.onerror = () => resolve(null);
      im.src = src;
    });
  }

  /* -------------------------------------------------------------------------
   * 1. Deep-Space Universe Travel Canvas (#neural-field-canvas)
   * ---------------------------------------------------------------------- */
  async function initCosmicBackground() {
    const canvas = document.getElementById("neural-field-canvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const statusEl = document.getElementById("cosmic-waypoint-label");

    const loaded = await Promise.all(NASA_WAYPOINTS.map((w) => loadImg(w.src)));
    const objects = NASA_WAYPOINTS.map((w, i) => ({
      ...w,
      img: loaded[i],
      z: (i + 0.35) / NASA_WAYPOINTS.length, // 0 = near camera, 1 = far deep space
    }));

    const stars = Array.from({ length: 240 }, (_, i) => ({
      x: (Math.random() - 0.5) * 2.4,
      y: (Math.random() - 0.5) * 2.4,
      z: Math.random(),
      hue: i % 5 === 0 ? "#BAE6FD" : i % 7 === 0 ? "#DDD6FE" : "#FFFFFF",
      size: 0.7 + Math.random() * 1.6,
    }));

    const synapses = Array.from({ length: 22 }, (_, i) => ({
      x: Math.random(),
      y: Math.random(),
      vx: (Math.random() - 0.5) * 0.00038,
      vy: (Math.random() - 0.5) * 0.00038,
      phase: (i / 22) * Math.PI * 2,
    }));

    let W = 1, H = 1;
    function resize() {
      const rect = canvas.parentElement.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      W = Math.max(1, rect.width);
      H = Math.max(1, rect.height);
      canvas.width = Math.floor(W * dpr);
      canvas.height = Math.floor(H * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    window.addEventListener("resize", resize);
    resize();

    function drawFeatheredImage(img, cx, cy, drawW, drawH, alpha, isPlanet) {
      if (!img || alpha <= 0.01) return;
      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.beginPath();
      if (isPlanet) {
        ctx.ellipse(cx, cy, drawW * 0.44, drawH * 0.44, 0, 0, Math.PI * 2);
      } else {
        ctx.ellipse(cx, cy, drawW * 0.5, drawH * 0.5, 0, 0, Math.PI * 2);
      }
      ctx.clip();
      ctx.drawImage(img, cx - drawW / 2, cy - drawH / 2, drawW, drawH);
      ctx.restore();

      // Soft cosmic radial edge vignette so planets/galaxies melt into space
      ctx.save();
      const r = Math.max(drawW, drawH) * 0.52;
      const g = ctx.createRadialGradient(cx, cy, r * 0.34, cx, cy, r);
      g.addColorStop(0, "rgba(4,8,20,0)");
      g.addColorStop(0.7, "rgba(4,8,20,0.28)");
      g.addColorStop(1, "rgba(4,8,20,0.88)");
      ctx.fillStyle = g;
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }

    let lastTs = performance.now();
    function frame(ts) {
      const dt = Math.min(0.05, Math.max(0.001, (ts - lastTs) * 0.001));
      lastTs = ts;
      const t = ts * 0.001;
      const stage = getStageMeta();
      const warpMul = paused ? 0.0 : stage.speed;
      const isDark = !document.documentElement.querySelector('meta[name="color-scheme"]')?.content?.includes("light")
        || document.querySelector('meta[name="color-scheme"]').content === "dark"
        || (document.querySelector('meta[name="color-scheme"]').content === "light dark" && window.matchMedia("(prefers-color-scheme: dark)").matches);

      // Deep space backdrop wash
      if (isDark) {
        const bg = ctx.createRadialGradient(W * 0.5, H * 0.42, 40, W * 0.5, H * 0.5, Math.max(W, H) * 0.85);
        bg.addColorStop(0, "#0A1428");
        bg.addColorStop(0.55, "#050914");
        bg.addColorStop(1, "#02040A");
        ctx.fillStyle = bg;
        ctx.fillRect(0, 0, W, H);
      } else {
        ctx.clearRect(0, 0, W, H);
      }

      // Draw far-to-near NASA galaxies, nebulae & planets flying past camera
      const sorted = objects.slice().sort((a, b) => b.z - a.z);
      let nearest = null;
      for (const obj of sorted) {
        if (!paused) {
          obj.z -= dt * 0.022 * warpMul;
          if (obj.z <= 0.02) obj.z = 1.0;
        }
        const depth = 1.0 - obj.z; // 0 far -> 1 near
        const persp = 0.28 + Math.pow(depth, 1.8) * 1.45;
        const px = W * 0.5 + (obj.x - 0.5) * W * (0.55 + depth * 1.25);
        const py = H * 0.5 + (obj.y - 0.5) * H * (0.55 + depth * 1.1);
        const baseSize = Math.min(W, H) * obj.scale * persp;
        const aspect = obj.img ? obj.img.width / Math.max(1, obj.img.height) : 1.3;
        const dw = aspect >= 1 ? baseSize * Math.min(aspect, 1.8) : baseSize;
        const dh = aspect >= 1 ? baseSize : baseSize / Math.max(aspect, 0.55);

        let fade = Math.sin(depth * Math.PI);
        fade = Math.max(0, Math.min(1, fade));
        const maxAlpha = isDark ? (obj.kind === "planet" ? 0.55 : 0.42) : 0.22;
        drawFeatheredImage(obj.img, px, py, dw, dh, fade * maxAlpha, obj.kind === "planet");

        if (depth > 0.42 && (!nearest || depth > nearest.depth)) {
          nearest = { depth, name: obj.name, mission: obj.mission };
        }
      }
      if (nearest && statusEl && nearest.name !== lastWaypoint) {
        lastWaypoint = nearest.name;
        statusEl.textContent = `${nearest.name} · ${nearest.mission}`;
      }

      // 3D Starfield Warp Streaks
      const cx = W * 0.5, cy = H * 0.48;
      for (const s of stars) {
        const prevZ = s.z;
        if (!paused) {
          s.z -= dt * (0.14 + 0.08 * warpMul);
          if (s.z <= 0.03) {
            s.z = 1.0;
            s.x = (Math.random() - 0.5) * 2.4;
            s.y = (Math.random() - 0.5) * 2.4;
          }
        }
        const sx = cx + (s.x / s.z) * W * 0.45;
        const sy = cy + (s.y / s.z) * H * 0.45;
        const px = cx + (s.x / Math.min(1.05, prevZ + 0.02)) * W * 0.45;
        const py = cy + (s.y / Math.min(1.05, prevZ + 0.02)) * H * 0.45;
        if (sx < -20 || sx > W + 20 || sy < -20 || sy > H + 20) continue;
        const alpha = Math.max(0.15, Math.min(0.95, 1.05 - s.z));
        ctx.strokeStyle = s.hue;
        ctx.globalAlpha = isDark ? alpha * 0.85 : alpha * 0.35;
        ctx.lineWidth = s.size * (1.2 - s.z * 0.6);
        ctx.beginPath();
        ctx.moveTo(px, py);
        ctx.lineTo(sx, sy);
        ctx.stroke();
      }
      ctx.globalAlpha = 1;

      // Living Neuro-Expression Synaptic Overlay (responds to Omni stage!)
      for (const n of synapses) {
        if (!paused) {
          n.x += n.vx * stage.speed;
          n.y += n.vy * stage.speed;
          if (n.x < 0.04 || n.x > 0.96) n.vx *= -1;
          if (n.y < 0.04 || n.y > 0.96) n.vy *= -1;
        }
      }
      ctx.lineWidth = 1;
      for (let i = 0; i < synapses.length; i++) {
        const ax = synapses[i].x * W, ay = synapses[i].y * H;
        for (let j = i + 1; j < synapses.length; j++) {
          const bx = synapses[j].x * W, by = synapses[j].y * H;
          const d = Math.hypot(ax - bx, ay - by);
          if (d < 165) {
            const a = (1 - d / 165) * (stage.key === "idle" ? 0.1 : 0.28);
            ctx.strokeStyle = stage.color;
            ctx.globalAlpha = a;
            ctx.beginPath();
            ctx.moveTo(ax, ay);
            ctx.quadraticCurveTo((ax + bx) * 0.5 + Math.sin(t + i) * 10, (ay + by) * 0.5 + Math.cos(t + j) * 10, bx, by);
            ctx.stroke();
          }
        }
      }
      for (const n of synapses) {
        const pulse = 0.5 + 0.5 * Math.sin(t * 2.4 * stage.speed + n.phase);
        ctx.globalAlpha = 0.22 + pulse * 0.45;
        ctx.fillStyle = stage.color;
        ctx.beginPath();
        ctx.arc(n.x * W, n.y * H, 1.5 + pulse * 1.9, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalAlpha = 1;

      requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }

  /* -------------------------------------------------------------------------
   * 2. Spinning 3D Planet Venus (Real NASA Magellan + Mariner 10 Sphere)
   *    Pure zero-dep Canvas 3D sphere ray-mapped texture with retrograde spin,
   *    solar terminator shading, atmospheric Fresnel glow & drag-to-orbit!
   * ---------------------------------------------------------------------- */
  async function initVenus3D() {
    const canvas = document.getElementById("venus-3d-canvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const [magellan, mariner] = await Promise.all([
      loadImg("assets/nasa/venus_magellan.jpg"),
      loadImg("assets/nasa/venus_mariner10.jpg"),
    ]);

    // Extract pixel arrays from offscreen source canvases for true spherical UV mapping
    function extractPixels(img, size) {
      if (!img) return null;
      const oc = document.createElement("canvas");
      oc.width = size;
      oc.height = size;
      const octx = oc.getContext("2d");
      octx.drawImage(img, 0, 0, size, size);
      try {
        return { data: octx.getImageData(0, 0, size, size).data, w: size, h: size };
      } catch {
        return null;
      }
    }

    const tex = extractPixels(magellan, 256);
    const cloudTex = extractPixels(mariner, 256);
    const outSize = 180;
    canvas.width = outSize;
    canvas.height = outSize;
    const imgBuf = ctx.createImageData(outSize, outSize);
    const out = imgBuf.data;
    const R = outSize * 0.42;
    const cx = outSize * 0.5;
    const cy = outSize * 0.5;
    const sunX = 0.68, sunY = -0.22, sunZ = 0.7;
    const sunLen = Math.hypot(sunX, sunY, sunZ);
    const lx = sunX / sunLen, ly = sunY / sunLen, lz = sunZ / sunLen;

    let rot = 0.0; // Retrograde spin (east->west, matching Venus -243.02d sidereal!)
    let cloudRot = 0.0;
    let tilt = 0.06; // ~3 deg off 180 deg (177.4 deg axial tilt)
    let dragging = false, lastX = 0, lastY = 0;

    canvas.addEventListener("pointerdown", (e) => {
      dragging = true;
      lastX = e.clientX;
      lastY = e.clientY;
      canvas.setPointerCapture?.(e.pointerId);
    });
    canvas.addEventListener("pointermove", (e) => {
      if (!dragging) return;
      rot -= (e.clientX - lastX) * 0.015;
      tilt = Math.max(-0.85, Math.min(0.85, tilt + (e.clientY - lastY) * 0.01));
      lastX = e.clientX;
      lastY = e.clientY;
    });
    canvas.addEventListener("pointerup", () => { dragging = false; });
    canvas.addEventListener("pointercancel", () => { dragging = false; });

    function sample(tObj, u, v) {
      if (!tObj) return [218, 174, 96];
      const wrappedU = ((u % 1) + 1) % 1;
      const clampedV = Math.max(0.02, Math.min(0.98, v));
      const x = Math.floor(wrappedU * (tObj.w - 1));
      const y = Math.floor(clampedV * (tObj.h - 1));
      const idx = (y * tObj.w + x) * 4;
      return [tObj.data[idx], tObj.data[idx + 1], tObj.data[idx + 2]];
    }

    let lastTs = performance.now();
    function render(ts) {
      const dt = Math.min(0.05, Math.max(0.001, (ts - lastTs) * 0.001));
      lastTs = ts;
      if (!paused && !dragging) {
        rot -= dt * 0.24; // retrograde east-to-west rotation
        cloudRot -= dt * 0.42; // super-rotating sulfuric cloud layer
      }

      const cosT = Math.cos(tilt), sinT = Math.sin(tilt);
      for (let py = 0; py < outSize; py++) {
        const dy = (py - cy) / R;
        for (let px = 0; px < outSize; px++) {
          const dx = (px - cx) / R;
          const r2 = dx * dx + dy * dy;
          const idx = (py * outSize + px) * 4;
          if (r2 > 1.0) {
            // Soft outer atmospheric golden limb halo
            const dist = Math.sqrt(r2);
            if (dist < 1.18) {
              const halo = Math.pow(1.0 - (dist - 1.0) / 0.18, 2.2);
              const lit = Math.max(0.18, dx * lx + dy * ly + 0.35);
              out[idx] = 250;
              out[idx + 1] = 198;
              out[idx + 2] = 112;
              out[idx + 3] = Math.floor(halo * lit * 115);
            } else {
              out[idx + 3] = 0;
            }
            continue;
          }
          const dz = Math.sqrt(1.0 - r2);
          // Apply axial tilt
          const ry = dy * cosT - dz * sinT;
          const rz = dy * sinT + dz * cosT;
          const lat = Math.asin(Math.max(-1, Math.min(1, ry)));
          const lon = Math.atan2(dx, rz);
          const u = (lon / (2 * Math.PI)) + 0.5 + rot / (2 * Math.PI);
          const v = (lat / Math.PI) + 0.5;

          const base = sample(tex, u, v);
          const cld = sample(cloudTex, u + (cloudRot - rot) / (2 * Math.PI), v);
          // Blend authentic Magellan radar amber/gold surface + Mariner 10 cloud haze
          const rCol = base[0] * 0.72 + cld[0] * 0.28 * 1.05;
          const gCol = base[1] * 0.7 + cld[1] * 0.25 * 0.96;
          const bCol = base[2] * 0.58 + cld[2] * 0.22 * 0.8;

          // Solar Lambert + subtle warm twilight terminator + Fresnel rim
          const ndotl = dx * lx + dy * ly + dz * lz;
          const diffuse = Math.max(0.06, Math.pow(Math.max(0, ndotl + 0.12) / 1.12, 0.85));
          const fresnel = Math.pow(1.0 - dz, 2.8) * Math.max(0.15, ndotl + 0.45);
          out[idx] = Math.min(255, Math.floor(rCol * diffuse + 255 * fresnel * 0.48));
          out[idx + 1] = Math.min(255, Math.floor(gCol * diffuse + 206 * fresnel * 0.36));
          out[idx + 2] = Math.min(255, Math.floor(bCol * diffuse + 128 * fresnel * 0.22));
          out[idx + 3] = 255;
        }
      }
      ctx.putImageData(imgBuf, 0, 0);
      requestAnimationFrame(render);
    }
    requestAnimationFrame(render);
  }

  /* -------------------------------------------------------------------------
   * 3. WCAG 2.2.2 Pause / Play Motion Button
   * ---------------------------------------------------------------------- */
  function initMotionToggle() {
    const btn = document.getElementById("cosmic-motion-btn");
    if (!btn) return;
    function syncLabel() {
      btn.textContent = paused ? "Play Space" : "Pause Space";
      btn.title = paused ? "Resume live NASA deep-space travel & spinning Venus" : "Pause space travel and Venus rotation";
    }
    syncLabel();
    btn.addEventListener("click", () => {
      paused = !paused;
      syncLabel();
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initMotionToggle();
    initCosmicBackground();
    initVenus3D();
  });
})();
