/* OPO Omni v4 — Cinematic NASA/USGS Deep-Space Universe & Real 3D Planetary Engine
 * Zero external dependencies. Uses true 2:1 seamless NASA/USGS equirectangular maps:
 *   - Venus (Magellan global radar, USGS Astrogeology): retrograde -243.02d spin, zero seams
 *   - Earth (NASA Blue Marble Next Generation)
 *   - Jupiter (NASA Cassini PIA07782 cylindrical map)
 *   - Mars (USGS Viking MDIM2.1 colorized mosaic)
 *   - Saturn (banded oblate sphere + multi-band Cassini-Division translucent rings)
 * Deep-space backdrops: JWST Carina Cliffs, JWST SMACS 0723 Deep Field, Hubble M31, WISE Eagle Nebula.
 * Respects WCAG 2.2.2 Pause/Play control & prefers-reduced-motion.
 */
(function () {
  "use strict";

  window.OPO_COSMIC_ACTIVE = true;

  const BACKDROPS = [
    { name: "Carina Cosmic Cliffs · JWST NIRCam", src: "assets/nasa/carina_nebula.jpg" },
    { name: "SMACS 0723 Deep Field · JWST NIRCam", src: "assets/nasa/webb_deep_field.jpg" },
    { name: "Andromeda Galaxy (M31) · Hubble", src: "assets/nasa/andromeda_hubble.jpg" },
    { name: "Eagle Nebula · NASA WISE", src: "assets/nasa/eagle_nebula.jpg" },
  ];

  const STAGE_META = {
    idle:     { color: [56, 189, 248], speed: 1.0 },
    thinking: { color: [167, 139, 250], speed: 2.1 },
    planning: { color: [96, 165, 250], speed: 1.7 },
    swarm:    { color: [45, 212, 191], speed: 2.5 },
    executing:{ color: [251, 191, 36], speed: 1.9 },
    skynet:   { color: [248, 113, 113], speed: 2.3 },
    done:     { color: [52, 211, 153], speed: 1.05 },
  };

  let paused = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let globalWaypoint = BACKDROPS[0].name;

  function getStage() {
    const k = typeof window.getOmniNeuroStage === "function" ? window.getOmniNeuroStage() : "idle";
    return { key: k, ...(STAGE_META[k] || STAGE_META.idle) };
  }

  function loadImg(src) {
    return new Promise((resolve) => {
      const im = new Image();
      im.onload = () => resolve(im);
      im.onerror = () => resolve(null);
      im.src = src;
    });
  }

  function extractTex(img, w, h) {
    if (!img) return null;
    const oc = document.createElement("canvas");
    oc.width = w;
    oc.height = h;
    const ctx = oc.getContext("2d", { willReadFrequently: true });
    ctx.drawImage(img, 0, 0, w, h);
    try {
      return { data: ctx.getImageData(0, 0, w, h).data, w, h };
    } catch {
      return null;
    }
  }

  /* Create a reusable real-time 3D equirectangular sphere renderer */
  function createPlanetRenderer(tex, size, opts) {
    const oc = document.createElement("canvas");
    oc.width = size;
    oc.height = size;
    const ctx = oc.getContext("2d");
    const buf = ctx.createImageData(size, size);
    const out = buf.data;
    const cx = size * 0.5;
    const cy = size * 0.5;
    const R = size * (opts.radiusRatio || 0.40);
    const sunL = Math.hypot(opts.sunX ?? 0.68, opts.sunY ?? -0.26, opts.sunZ ?? 0.68);
    const lx = (opts.sunX ?? 0.68) / sunL;
    const ly = (opts.sunY ?? -0.26) / sunL;
    const lz = (opts.sunZ ?? 0.68) / sunL;
    const rim = opts.rim || [255, 198, 108];
    const rimStrength = opts.rimStrength ?? 0.62;
    const ambient = opts.ambient ?? 0.05;
    const tint = opts.tint || [1, 1, 1];
    const cloudLayer = opts.cloudLayer || false;
    const banded = opts.banded || false;
    const haloMax = opts.haloMax || 1.24;

    function sample(u, v) {
      if (!tex) {
        if (banded) {
          // Procedural banded golden-cream Saturn gas atmosphere
          const b1 = Math.sin(v * Math.PI * 11) * 0.5 + 0.5;
          const b2 = Math.sin(v * Math.PI * 23 + Math.sin(u * Math.PI * 2) * 0.15) * 0.5 + 0.5;
          return [
            195 + b1 * 38 - b2 * 18,
            174 + b1 * 30 - b2 * 22,
            130 + b1 * 24 - b2 * 20,
          ];
        }
        return [214, 152, 76];
      }
      const wu = ((u % 1) + 1) % 1;
      const cv = Math.max(0.01, Math.min(0.99, v));
      const tx = Math.floor(wu * (tex.w - 1));
      const ty = Math.floor(cv * (tex.h - 1));
      const i = (ty * tex.w + tx) * 4;
      return [tex.data[i], tex.data[i + 1], tex.data[i + 2]];
    }

    return function render(rot, tilt, cloudPhase) {
      const cosT = Math.cos(tilt), sinT = Math.sin(tilt);
      for (let py = 0; py < size; py++) {
        const dy = (py - cy) / R;
        for (let px = 0; px < size; px++) {
          const dx = (px - cx) / R;
          const r2 = dx * dx + dy * dy;
          const idx = (py * size + px) * 4;
          if (r2 > 1.0) {
            const dist = Math.sqrt(r2);
            if (dist < haloMax) {
              const norm = (dist - 1.0) / (haloMax - 1.0);
              const halo = Math.pow(1.0 - norm, 2.5);
              const sunSide = Math.max(0.14, (dx * lx + dy * ly + 0.55) / 1.45);
              out[idx] = rim[0];
              out[idx + 1] = rim[1];
              out[idx + 2] = rim[2];
              out[idx + 3] = Math.floor(halo * sunSide * 145);
            } else {
              out[idx + 3] = 0;
            }
            continue;
          }
          const dz = Math.sqrt(1.0 - r2);
          const ry = dy * cosT - dz * sinT;
          const rz = dy * sinT + dz * cosT;
          const lat = Math.asin(Math.max(-1, Math.min(1, ry)));
          const lon = Math.atan2(dx, rz);
          const u = (lon / (2 * Math.PI)) + 0.5 + rot / (2 * Math.PI);
          const v = (lat / Math.PI) + 0.5;
          let [rc, gc, bc] = sample(u, v);
          rc *= tint[0]; gc *= tint[1]; bc *= tint[2];

          // Super-rotating sulfuric golden haze wisps for Venus
          if (cloudLayer) {
            const cu = u + cloudPhase;
            const w1 = Math.sin(cu * Math.PI * 6 + Math.sin(v * Math.PI * 7) * 1.4);
            const w2 = Math.cos(cu * Math.PI * 10 - v * Math.PI * 9);
            const haze = Math.max(0, (w1 * 0.5 + w2 * 0.5) * 0.5 + 0.5) * 0.30;
            rc = rc * (1 - haze) + 252 * haze;
            gc = gc * (1 - haze) + 220 * haze;
            bc = bc * (1 - haze) + 150 * haze;
          }

          // Smooth anti-aliased sphere edge
          const edgeAlpha = r2 > 0.96 ? Math.max(0, Math.min(1, (1.0 - r2) / 0.04)) : 1.0;

          // Physical Lambert terminator + subtle warm limb scattering
          const ndotl = dx * lx + dy * ly + dz * lz;
          const diff = ambient + (1.0 - ambient) * Math.pow(Math.max(0, ndotl + 0.08) / 1.08, 0.88);
          const fres = Math.pow(1.0 - dz, 2.7) * Math.max(0.10, (ndotl + 0.55) / 1.4) * rimStrength;
          out[idx] = Math.min(255, Math.floor(rc * diff + rim[0] * fres));
          out[idx + 1] = Math.min(255, Math.floor(gc * diff + rim[1] * fres));
          out[idx + 2] = Math.min(255, Math.floor(bc * diff + rim[2] * fres));
          out[idx + 3] = Math.floor(255 * edgeAlpha);
        }
      }
      ctx.putImageData(buf, 0, 0);
      return oc;
    };
  }

  /* -------------------------------------------------------------------------
   * 1. Bare Glowing 3D Venus (Nav Orb + Clickable Popover Large Interactive Globe)
   * ---------------------------------------------------------------------- */
  async function initVenus() {
    const navCanvas = document.getElementById("venus-3d-nav");
    const bigCanvas = document.getElementById("venus-3d-canvas");
    if (!navCanvas && !bigCanvas) return;
    const raw = await loadImg("assets/nasa/venus_equirect.jpg");
    const tex = extractTex(raw, 512, 256);

    const navRender = navCanvas
      ? createPlanetRenderer(tex, 88, {
          radiusRatio: 0.40,
          haloMax: 1.25,
          rim: [255, 204, 118],
          rimStrength: 0.72,
          tint: [1.08, 0.98, 0.88],
          ambient: 0.08,
          cloudLayer: true,
        })
      : null;

    const bigRender = bigCanvas
      ? createPlanetRenderer(tex, 168, {
          radiusRatio: 0.40,
          haloMax: 1.24,
          rim: [255, 206, 118],
          rimStrength: 0.68,
          tint: [1.06, 0.98, 0.88],
          ambient: 0.06,
          cloudLayer: true,
        })
      : null;

    let rot = 0.4;
    let cloud = 0;
    let tilt = 0.05; // 177.4 deg axial tilt (nearly vertical, retrograde spin)
    let dragging = false, lx = 0, ly = 0;

    if (bigCanvas) {
      bigCanvas.addEventListener("pointerdown", (e) => {
        dragging = true; lx = e.clientX; ly = e.clientY;
        bigCanvas.setPointerCapture?.(e.pointerId);
      });
      bigCanvas.addEventListener("pointermove", (e) => {
        if (!dragging) return;
        rot -= (e.clientX - lx) * 0.018;
        tilt = Math.max(-0.85, Math.min(0.85, tilt + (e.clientY - ly) * 0.012));
        lx = e.clientX; ly = e.clientY;
      });
      const stop = () => { dragging = false; };
      bigCanvas.addEventListener("pointerup", stop);
      bigCanvas.addEventListener("pointercancel", stop);
    }

    const navCtx = navCanvas?.getContext("2d");
    const bigCtx = bigCanvas?.getContext("2d");
    const popover = document.getElementById("venus-popover");

    let last = performance.now();
    let frameCount = 0;
    function tick(ts) {
      const dt = Math.min(0.05, Math.max(0.001, (ts - last) * 0.001));
      last = ts;
      if (!paused && !dragging) {
        rot -= dt * 0.28;      // authentic retrograde east->west rotation
        cloud -= dt * 0.055;   // faster sulfuric cloud-top super-rotation
      }
      frameCount++;
      // Throttle software ray-map smoothly (~30fps) so UI stays silky 60fps
      if (navCtx && navRender && (frameCount % 2 === 0 || dragging)) {
        const frame = navRender(rot, 0.06, cloud);
        navCtx.clearRect(0, 0, navCanvas.width, navCanvas.height);
        navCtx.drawImage(frame, 0, 0, navCanvas.width, navCanvas.height);
      }
      const popOpen = popover && popover.matches(":popover-open");
      if (bigCtx && bigRender && (popOpen || dragging)) {
        const frame = bigRender(rot, tilt, cloud);
        bigCtx.clearRect(0, 0, bigCanvas.width, bigCanvas.height);
        bigCtx.drawImage(frame, 0, 0, bigCanvas.width, bigCanvas.height);
      }
      requestAnimationFrame(tick);
    }
    if (navCtx && navRender) {
      const first = navRender(rot, 0.06, cloud);
      navCtx.drawImage(first, 0, 0, navCanvas.width, navCanvas.height);
    }
    if (bigCtx && bigRender) {
      const first = bigRender(rot, tilt, cloud);
      bigCtx.drawImage(first, 0, 0, bigCanvas.width, bigCanvas.height);
    }
    requestAnimationFrame(tick);
  }

  /* -------------------------------------------------------------------------
   * 2. Cinematic Deep-Space Universe Travel Canvas
   *    - Full-bleed cross-fading NASA JWST / Hubble / WISE backdrops (zero ovals!)
   *    - Crisp O/B/A/F/G/K/M twinkling parallax starfield + hairline warp streaks
   *    - Real 3D rotating Earth, Jupiter, Mars & ringed Saturn flying past flanks!
   *    - Subtle living neuro-synaptic glow responding to Omni's active stage
   * ---------------------------------------------------------------------- */
  async function initCosmicSpace() {
    const canvas = document.getElementById("neural-field-canvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const statusEl = document.getElementById("cosmic-waypoint-label");

    const [bgImgs, earthRaw, jupRaw, marsRaw] = await Promise.all([
      Promise.all(BACKDROPS.map((b) => loadImg(b.src))),
      loadImg("assets/nasa/earth_equirect.jpg"),
      loadImg("assets/nasa/jupiter_equirect.jpg"),
      loadImg("assets/nasa/mars_equirect.jpg"),
    ]);

    const planetDefs = [
      {
        name: "Saturn Ring System · Cassini",
        render: createPlanetRenderer(null, 128, {
          radiusRatio: 0.34, haloMax: 1.18, banded: true,
          rim: [242, 214, 152], rimStrength: 0.50, ambient: 0.06,
        }),
        ringed: true, tilt: 0.36, side: 1, yBias: 0.34, spin: 0.34, z: 0.18, scale: 1.18, rot: 0,
      },
      {
        name: "Jupiter · Cassini PIA07782",
        render: createPlanetRenderer(extractTex(jupRaw, 256, 128), 128, {
          radiusRatio: 0.40, haloMax: 1.18,
          rim: [232, 194, 152], rimStrength: 0.42, ambient: 0.05,
        }),
        ringed: false, tilt: 0.05, side: -1, yBias: 0.56, spin: 0.48, z: 0.48, scale: 1.12, rot: 0.8,
      },
      {
        name: "Earth · NASA Blue Marble",
        render: createPlanetRenderer(extractTex(earthRaw, 256, 128), 128, {
          radiusRatio: 0.40, haloMax: 1.24,
          rim: [96, 182, 255], rimStrength: 0.82, ambient: 0.06,
        }),
        ringed: false, tilt: 0.39, side: 1, yBias: 0.64, spin: 0.32, z: 0.72, scale: 0.82, rot: 2.1,
      },
      {
        name: "Mars · USGS Viking MDIM2.1",
        render: createPlanetRenderer(extractTex(marsRaw, 256, 128), 128, {
          radiusRatio: 0.40, haloMax: 1.18,
          rim: [234, 134, 96], rimStrength: 0.48, ambient: 0.05,
        }),
        ringed: false, tilt: 0.42, side: -1, yBias: 0.28, spin: 0.28, z: 0.94, scale: 0.72, rot: 1.2,
      },
    ];

    const starPalette = ["#9BB8FF", "#CAD7FF", "#F8FAFC", "#FFFFFF", "#FFF4EA", "#FFD2A1"];
    const stars = Array.from({ length: 260 }, () => ({
      x: (Math.random() - 0.5) * 2.5,
      y: (Math.random() - 0.5) * 2.5,
      z: 0.06 + Math.random() * 0.94,
      r: 0.45 + Math.random() * 1.15,
      tw: Math.random() * Math.PI * 2,
      col: starPalette[Math.floor(Math.random() * starPalette.length)],
    }));

    function drawCover(img, alpha, zoom, panX, panY) {
      if (!img || alpha <= 0.01) return;
      const iw = img.width, ih = img.height;
      const scale = Math.max(W / iw, H / ih) * zoom;
      const dw = iw * scale, dh = ih * scale;
      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.drawImage(img, (W - dw) * 0.5 + panX, (H - dh) * 0.5 + panY, dw, dh);
      ctx.restore();
    }

    function drawSaturnRingHalf(cx, cy, r, isFront, alpha) {
      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate(-0.34);
      ctx.globalAlpha = alpha;
      ctx.beginPath();
      if (isFront) {
        ctx.rect(-r * 2.6, 0, r * 5.2, r * 1.8);
      } else {
        ctx.rect(-r * 2.6, -r * 1.8, r * 5.2, r * 1.8);
      }
      ctx.clip();
      const bands = [
        { rx: 2.25, ry: 0.60, w: r * 0.17, col: "rgba(218, 198, 158, 0.46)" },
        { rx: 1.98, ry: 0.53, w: r * 0.08, col: "rgba(20, 24, 38, 0.58)" }, // Cassini Division
        { rx: 1.72, ry: 0.46, w: r * 0.24, col: "rgba(235, 214, 172, 0.62)" },
        { rx: 1.40, ry: 0.37, w: r * 0.10, col: "rgba(182, 162, 128, 0.32)" },
      ];
      for (const b of bands) {
        ctx.beginPath();
        ctx.ellipse(0, 0, r * b.rx, r * b.ry, 0, 0, Math.PI * 2);
        ctx.strokeStyle = b.col;
        ctx.lineWidth = b.w;
        ctx.stroke();
      }
      ctx.restore();
    }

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

    let bgTime = 0;
    let lastTs = performance.now();
    let tickIdx = 0;
    // Pre-render each planet canvas once before first frame
    const cachedPlanets = planetDefs.map((p) => p.render(p.rot, p.tilt, 0));

    function frame(ts) {
      const dt = Math.min(0.05, Math.max(0.001, (ts - lastTs) * 0.001));
      lastTs = ts;
      const t = ts * 0.001;
      const st = getStage();
      const speed = paused ? 0 : st.speed;
      if (!paused) bgTime += dt * (0.042 * (0.65 + 0.35 * speed));
      tickIdx++;

      const scheme = document.querySelector('meta[name="color-scheme"]')?.content || "light dark";
      const isDark = scheme === "dark" || (scheme === "light dark" && window.matchMedia("(prefers-color-scheme: dark)").matches);

      ctx.fillStyle = isDark ? "#02050E" : "#F3F6FB";
      ctx.fillRect(0, 0, W, H);

      // 1. Full-bleed cross-fading real NASA deep-space photography (zero hard ovals!)
      const n = bgImgs.length;
      const curIdx = Math.floor(bgTime) % n;
      const nextIdx = (curIdx + 1) % n;
      const frac = bgTime - Math.floor(bgTime);
      const smooth = frac * frac * (3 - 2 * frac);
      const baseOp = isDark ? 0.44 : 0.14;
      drawCover(bgImgs[curIdx], baseOp * (1 - smooth), 1.05 + frac * 0.14, Math.sin(t * 0.06) * 18, Math.cos(t * 0.05) * 12);
      drawCover(bgImgs[nextIdx], baseOp * smooth, 1.02 + (1 - frac) * 0.1, Math.cos(t * 0.06) * 16, Math.sin(t * 0.04) * 10);

      // Subtle living nebula energy aura keyed to Omni's neural stage
      const [sr, sg, sb] = st.color;
      const aura = ctx.createRadialGradient(W * 0.5, H * 0.46, 30, W * 0.5, H * 0.46, Math.max(W, H) * 0.65);
      aura.addColorStop(0, `rgba(${sr}, ${sg}, ${sb}, ${isDark ? 0.10 : 0.05})`);
      aura.addColorStop(0.55, `rgba(14, 24, 54, ${isDark ? 0.18 : 0.0})`);
      aura.addColorStop(1, isDark ? "rgba(2, 4, 10, 0.72)" : "rgba(243, 246, 251, 0.5)");
      ctx.fillStyle = aura;
      ctx.fillRect(0, 0, W, H);

      // 2. Silky multi-layer O/B/A/F/G/K/M twinkling starfield
      const cx = W * 0.5, cy = H * 0.48;
      for (const s of stars) {
        const prevZ = s.z;
        if (!paused) {
          s.z -= dt * (0.045 + 0.055 * speed);
          if (s.z <= 0.04) {
            s.z = 1.0;
            s.x = (Math.random() - 0.5) * 2.5;
            s.y = (Math.random() - 0.5) * 2.5;
          }
        }
        const sx = cx + (s.x / s.z) * W * 0.48;
        const sy = cy + (s.y / s.z) * H * 0.48;
        if (sx < -16 || sx > W + 16 || sy < -16 || sy > H + 16) continue;
        const tw = 0.72 + 0.28 * Math.sin(t * 2.2 + s.tw);
        const depthAlpha = Math.max(0.12, Math.min(1, (1.06 - s.z) * 1.15)) * tw;
        ctx.globalAlpha = isDark ? depthAlpha * 0.92 : depthAlpha * 0.3;

        // Hair-thin warp trail when actively thinking/planning/swarming
        if (speed > 1.35 && s.z < 0.72) {
          const px = cx + (s.x / (prevZ + 0.012)) * W * 0.48;
          const py = cy + (s.y / (prevZ + 0.012)) * H * 0.48;
          ctx.strokeStyle = s.col;
          ctx.lineWidth = Math.max(0.55, s.r * 0.65);
          ctx.beginPath();
          ctx.moveTo(px, py);
          ctx.lineTo(sx, sy);
          ctx.stroke();
        }
        ctx.fillStyle = s.col;
        ctx.beginPath();
        ctx.arc(sx, sy, Math.max(0.45, s.r * (1.28 - s.z * 0.7)), 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalAlpha = 1;

      // 3. Real 3D Rotating Textured Planets gliding cleanly along screen flanks
      let labelText = BACKDROPS[curIdx].name;
      const ordered = planetDefs.map((p, i) => ({ p, i })).sort((a, b) => b.p.z - a.p.z);
      for (const { p, i } of ordered) {
        if (!paused) {
          p.z -= dt * 0.019 * speed;
          p.rot += dt * p.spin * 0.45;
          if (p.z <= 0.04) {
            p.z = 1.0;
            p.side *= -1;
          }
        }
        // Stagger 3D planet texture refresh cleanly (1 planet per frame -> silky 60fps!)
        if (!paused && (tickIdx % planetDefs.length === i)) {
          cachedPlanets[i] = p.render(p.rot, p.tilt, 0);
        }
        const depth = 1.0 - p.z; // 0 far -> 1 near
        const persp = 0.24 + Math.pow(depth, 1.85) * 1.45;
        const size = Math.min(W, H) * 0.34 * p.scale * persp;
        const laneOffset = W * (0.28 + depth * 0.34) * p.side;
        const px = cx + laneOffset;
        const py = H * p.yBias + (depth - 0.5) * H * 0.14;
        const fade = Math.max(0, Math.min(1, Math.sin(depth * Math.PI) * 1.25));
        const op = isDark ? fade * 0.90 : fade * 0.38;
        if (op <= 0.02) continue;

        const rPx = size * (p.ringed ? 0.34 : 0.40);
        if (p.ringed) drawSaturnRingHalf(px, py, rPx, false, op);
        ctx.save();
        ctx.globalAlpha = op;
        ctx.drawImage(cachedPlanets[i], px - size * 0.5, py - size * 0.5, size, size);
        ctx.restore();
        if (p.ringed) drawSaturnRingHalf(px, py, rPx, true, op);

        if (depth > 0.48) labelText = p.name;
      }

      if (statusEl && labelText !== globalWaypoint) {
        globalWaypoint = labelText;
        statusEl.textContent = labelText;
      }

      // 4. Soft center-reading veil so chat prose stays crystal sharp over deep space
      if (isDark) {
        const veil = ctx.createRadialGradient(W * 0.5, H * 0.5, Math.min(W, H) * 0.12, W * 0.5, H * 0.5, Math.max(W, H) * 0.65);
        veil.addColorStop(0, "rgba(4, 8, 18, 0.48)");
        veil.addColorStop(1, "rgba(4, 8, 18, 0.16)");
        ctx.fillStyle = veil;
        ctx.fillRect(0, 0, W, H);
      }

      requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }

  /* -------------------------------------------------------------------------
   * 3. Minimal Icon-Only Pause / Play Control (WCAG 2.2.2)
   * ---------------------------------------------------------------------- */
  function initMotionToggle() {
    const btn = document.getElementById("cosmic-motion-btn");
    if (!btn) return;
    function sync() {
      btn.setAttribute("aria-label", paused ? "Play space animation" : "Pause space animation");
      btn.title = paused ? "Resume space travel & Venus spin" : "Pause space travel & Venus spin";
      btn.innerHTML = paused
        ? '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><polygon points="6,4 20,12 6,20"/></svg>'
        : '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><rect x="6" y="4" width="4" height="16" rx="1"/><rect x="14" y="4" width="4" height="16" rx="1"/></svg>';
    }
    sync();
    btn.addEventListener("click", () => {
      paused = !paused;
      sync();
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initMotionToggle();
    initVenus();
    initCosmicSpace();
  });
})();
