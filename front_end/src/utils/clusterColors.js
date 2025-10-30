// ---------- Stable 32-bit FNV-1a hash ----------
function fnv1a(str) {
    let h = 2166136261 >>> 0;
    for (let i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return h >>> 0;
  }
  
  // ---------- OKLCH/OKLab helpers ----------
  // OKLCH -> sRGB 0..255 (clamped)
  function oklchToSRGB255(L, C, hDeg) {
    const h = (hDeg % 360) * Math.PI / 180;
    const a = C * Math.cos(h);
    const b = C * Math.sin(h);
  
    // OKLab -> non-linear LMS
    const l_ = L + 0.3963377774 * a + 0.2158037573 * b;
    const m_ = L - 0.1055613458 * a - 0.0638541728 * b;
    const s_ = L - 0.0894841775 * a - 1.2914855480 * b;
  
    // Non-linear -> linear
    const l = l_ * l_ * l_;
    const m = m_ * m_ * m_;
    const s = s_ * s_ * s_;
  
    // Linear LMS -> linear sRGB
    let r =  4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s;
    let g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s;
    let b2= -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s;
  
    // Clamp [0,1]
    r = r < 0 ? 0 : r > 1 ? 1 : r;
    g = g < 0 ? 0 : g > 1 ? 1 : g;
    b2= b2< 0 ? 0 : b2> 1 ? 1 : b2;
  
    // Gamma encode sRGB
    const enc = x => (x <= 0.0031308) ? 12.92 * x : 1.055 * Math.pow(x, 1/2.4) - 0.055;
  
    return [
      Math.round(enc(r) * 255),
      Math.round(enc(g) * 255),
      Math.round(enc(b2) * 255)
    ];
  }
  
  function oklchToOKLab(L, C, hDeg) {
    const h = (hDeg % 360) * Math.PI / 180;
    return [L, C * Math.cos(h), C * Math.sin(h)];
  }
  
  function srgbToLinear(c) { c /= 255; return c <= 0.04045 ? c/12.92 : Math.pow((c+0.055)/1.055, 2.4); }
  function rgb255ToOKLab(r, g, b) {
    const R = srgbToLinear(r), G = srgbToLinear(g), B = srgbToLinear(b);
    const l = Math.cbrt(0.4122214708*R + 0.5363325363*G + 0.0514459929*B);
    const m = Math.cbrt(0.2119034982*R + 0.6806995451*G + 0.1073969566*B);
    const s = Math.cbrt(0.0883024619*R + 0.2817188376*G + 0.6299787005*B);
    const L = 0.2104542553*l + 0.7936177850*m - 0.0040720468*s;
    const A = 1.9779984951*l - 2.4285922050*m + 0.4505937099*s;
    const B2= 0.0259040371*l + 0.7827717662*m - 0.8086757660*s;
    return [L, A, B2];
  }
  
  function labDist(p, q) {
    const dl = p[0]-q[0], da = p[1]-q[1], db = p[2]-q[2];
    return Math.sqrt(dl*dl + da*da + db*db);
  }
  
  // ---------- Palette state ----------
  const COLOR_STATE = {
    rgb: [],            // [[r,g,b], ...]
    lab: [],            // [[L,a,b], ...]
    assigned: new Map(),// clusterId -> palette index
    used: new Set(),    // indices in use
    minDist: 0.09,      // OKLab distance threshold for human distinction
    Lbands: [0.72, 0.64], // good for dark UI
    Cbands: [0.16, 0.14],
    nextHue: 0,         // generator cursor (degrees)
    anchorsInjected: false
  };
  
  // ---------- Anchor exact RGB/CMY ----------
  function injectPrimarySecondaryAnchors() {
    if (COLOR_STATE.anchorsInjected) return;
    COLOR_STATE.anchorsInjected = true;
  
    const ANCHORS = [
      [255,   0,   0], // Red
      [  0, 255,   0], // Green
      [  0,   0, 255], // Blue
      [255, 255,   0], // Yellow
      [  0, 255, 255], // Cyan
      [255,   0, 255], // Magenta
    ];
    for (const [r,g,b] of ANCHORS) {
      COLOR_STATE.rgb.push([r,g,b]);
      COLOR_STATE.lab.push(rgb255ToOKLab(r,g,b));
    }
  }
  
  // ---------- Append K new OKLCH colors ----------
  function appendColors(k) {
    const { Lbands, Cbands } = COLOR_STATE;
    const golden = 137.508; // golden-angle increment
    let added = 0;
    let bandToggle = 0;
  
    while (added < k) {
      const L = Lbands[bandToggle % Lbands.length];
      const C = Cbands[bandToggle % Cbands.length];
      const h = COLOR_STATE.nextHue;
  
      const rgb = oklchToSRGB255(L, C, h);
      const sat = Math.max(...rgb) - Math.min(...rgb);
      if (sat >= 18) {
        const lab = oklchToOKLab(L, C, h);
        COLOR_STATE.rgb.push(rgb);
        COLOR_STATE.lab.push(lab);
        added++;
      }
  
      COLOR_STATE.nextHue = (COLOR_STATE.nextHue + golden) % 360;
      bandToggle++;
      if (bandToggle > 6000) break; // safety
    }
  }
  
  function ensurePaletteSize(n) {
    if (!COLOR_STATE.anchorsInjected) injectPrimarySecondaryAnchors();
    if (COLOR_STATE.rgb.length >= n) return;
    const need = n - COLOR_STATE.rgb.length;
    appendColors(Math.max(need, 64)); // grow in chunks
  }
  
  function findDistinctUnused(startIdx) {
    const n = COLOR_STATE.rgb.length;
    if (n === 0) return -1;
    if (COLOR_STATE.used.size === 0) return startIdx % n;
  
    for (let relaxStep = 0; relaxStep <= 4; relaxStep++) {
      const thr = COLOR_STATE.minDist - relaxStep * 0.015;
      for (let i = 0; i < n; i++) {
        const idx = (startIdx + i) % n;
        if (COLOR_STATE.used.has(idx)) continue;
  
        const p = COLOR_STATE.lab[idx];
        let ok = true;
        for (const j of COLOR_STATE.used) {
          const q = COLOR_STATE.lab[j];
          if (labDist(p, q) < thr) { ok = false; break; }
        }
        if (ok) return idx;
      }
    }
    return -1;
  }
  
  // ======================================================
  // Public API
  // ======================================================
  export function colorForClusterId(clusterId, alpha = 230) {
    if (COLOR_STATE.assigned.has(clusterId)) {
      const idx = COLOR_STATE.assigned.get(clusterId);
      const [r,g,b] = COLOR_STATE.rgb[idx];
      return [r, g, b, alpha];
    }
  
    const needed = Math.max(96, COLOR_STATE.assigned.size + 32);
    ensurePaletteSize(needed);
  
    const hash = fnv1a(String(clusterId));
    let idx = hash % COLOR_STATE.rgb.length;
    let chosen = findDistinctUnused(idx);
  
    if (chosen === -1) {
      appendColors(64);
      idx = hash % COLOR_STATE.rgb.length;
      chosen = findDistinctUnused(idx);
    }
  
    if (chosen === -1) {
      let best = -1, bestD = -1;
      for (let i = 0; i < COLOR_STATE.rgb.length; i++) {
        if (COLOR_STATE.used.has(i)) continue;
        const p = COLOR_STATE.lab[i];
        let dmin = Infinity;
        for (const j of COLOR_STATE.used) {
          const q = COLOR_STATE.lab[j];
          const d = labDist(p, q);
          if (d < dmin) dmin = d;
        }
        if (dmin > bestD) { bestD = dmin; best = i; }
      }
      chosen = (best !== -1) ? best : (hash % COLOR_STATE.rgb.length);
    }
  
    COLOR_STATE.assigned.set(clusterId, chosen);
    COLOR_STATE.used.add(chosen);
  
    const [r,g,b] = COLOR_STATE.rgb[chosen];
    return [r, g, b, alpha];
  }
  
  // Optional helpers if you ever need to clear/tune the palette at runtime
  export function resetClusterColorState() {
    COLOR_STATE.rgb = [];
    COLOR_STATE.lab = [];
    COLOR_STATE.assigned.clear();
    COLOR_STATE.used.clear();
    COLOR_STATE.minDist = 0.09;
    COLOR_STATE.Lbands = [0.72, 0.64];
    COLOR_STATE.Cbands = [0.16, 0.14];
    COLOR_STATE.nextHue = 0;
    COLOR_STATE.anchorsInjected = false;
  }
  
  export function setPaletteOptions({ minDist, Lbands, Cbands } = {}) {
    if (typeof minDist === 'number') COLOR_STATE.minDist = minDist;
    if (Array.isArray(Lbands) && Lbands.length) COLOR_STATE.Lbands = Lbands.slice();
    if (Array.isArray(Cbands) && Cbands.length) COLOR_STATE.Cbands = Cbands.slice();
  }
  