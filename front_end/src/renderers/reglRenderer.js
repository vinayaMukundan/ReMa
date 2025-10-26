// src/renderers/reglRenderer.js
import createREGL from 'regl';

// ---- shared color helpers (match DeckGL) ----
function fnv1a(str) {
  let h = 2166136261 >>> 0;
  for (let i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619); }
  return h >>> 0;
}
function hslToRgb(h, s, l) {
  s = Math.max(0, Math.min(1, s));
  l = Math.max(0, Math.min(1, l));
  const c = (1 - Math.abs(2 * l - 1)) * s;
  const hh = (h % 360) / 60;
  const x = c * (1 - Math.abs((hh % 2) - 1));
  let r = 0, g = 0, b = 0;
  if (0 <= hh && hh < 1) [r, g, b] = [c, x, 0];
  else if (1 <= hh && hh < 2) [r, g, b] = [x, c, 0];
  else if (2 <= hh && hh < 3) [r, g, b] = [0, c, x];
  else if (3 <= hh && hh < 4) [r, g, b] = [0, x, c];
  else if (4 <= hh && hh < 5) [r, g, b] = [x, 0, c];
  else [r, g, b] = [c, 0, x];
  const m = l - c / 2;
  r = r + m; g = g + m; b = b + m;
  return [r, g, b];
}
function colorForClusterId(clusterId, alpha = 0.95) {
  const id = String(clusterId ?? '');
  const h = fnv1a(id) % 360;
  const s = 0.65;
  const l = 0.52;
  const [r, g, b] = hslToRgb(h, s, l);
  return [r, g, b, alpha];
}

export class ReglRenderer {
  constructor(canvas) {
    this.canvas = canvas;
    this.dpr = window.devicePixelRatio || 1;
    this.regl = createREGL({ canvas: this.canvas, attributes: { antialias: true, preserveDrawingBuffer: false } });
    this.buffers = { position: null, size: null, color: null };
    this.count = 0;

    this.level = 0;
    this.currentUniforms = {
      xDomain: [-2, 2],
      yDomain: [-2, 2],
      viewport: [this.canvas.width, this.canvas.height],
      pointScale: 1.0,
    };

    // NEW: keep last rows + highlight state
    this.rows = [];
    this.highlightPaperId = null;

    this.drawCmd = this._createDrawCmd();
    this._resize();
    window.addEventListener('resize', () => this._resize(), { passive: true });
  }

  _resize() {
    const w = Math.max(1, this.canvas.clientWidth);
    const h = Math.max(1, this.canvas.clientHeight);
    this.canvas.width = Math.round(w * this.dpr);
    this.canvas.height = Math.round(h * this.dpr);
    this.currentUniforms.viewport = [this.canvas.width, this.canvas.height];
  }

  setLevel(level) { this.level = level; this._applyHighlight(); }
  setDomains(xDomain, yDomain) {
    this.currentUniforms.xDomain = xDomain.slice(0, 2);
    this.currentUniforms.yDomain = yDomain.slice(0, 2);
  }

  getProjector() {
    return (x, y) => {
      const [x0, x1] = this.currentUniforms.xDomain;
      const [y0, y1] = this.currentUniforms.yDomain;
      const nx = (x - x0) / (x1 - x0);
      const ny = (y - y0) / (y1 - y0);
      const vpCssW = this.currentUniforms.viewport[0] / this.dpr;
      const vpCssH = this.currentUniforms.viewport[1] / this.dpr;
      const px = nx * vpCssW;
      const py = (1 - ny) * vpCssH;
      return [px, py];
    };
  }

  getCssViewport() {
    return [
      this.currentUniforms.viewport[0] / this.dpr,
      this.currentUniforms.viewport[1] / this.dpr
    ];
  }

  setData(rows) {
    const n = rows?.length || 0;
    this.rows = Array.isArray(rows) ? rows : [];
    this.count = n;
    if (!n) {
      this._allocBuffers(1);
      this.regl.clear({ color: [0,0,0,0], depth: 1 });
      return;
    }

    const pos = new Float32Array(2 * n);
    const size = new Float32Array(n);

    // color is applied in _applyHighlight (so we can toggle without recomputing pos/size)
    this._allocBuffers(n);

    for (let i = 0; i < n; i++) {
      const r = rows[i];
      const x = r.XCoOrd ?? r.x ?? r.X ?? 0;
      const y = r.YCoOrd ?? r.y ?? r.Y ?? 0;

      pos[2*i]   = x;
      pos[2*i+1] = y;

      size[i] = (this.level === 0)
        ? Math.max(2, Math.sqrt(r.PAPER_COUNT ?? r.count ?? 1) * 0.1)
        : 2.5;
    }

    this.buffers.position.subdata(pos);
    this.buffers.size.subdata(size);

    // compute colors (with possible highlight)
    this._applyHighlight();
  }

  // NEW: recolor buffer with highlight fade logic
  _applyHighlight() {
    const n = this.rows.length;
    if (!n) return;

    const color = new Float32Array(4 * n);
    const isL0 = this.level === 0;
    const hasHighlight = !isL0 && !!this.highlightPaperId;

    for (let i = 0; i < n; i++) {
      const r = this.rows[i];
      const colBase = colorForClusterId(r.ClusterID ?? r.clusterId ?? r.Cluster ?? 'x', 0.95);
      let a = colBase[3];

      if (hasHighlight) {
        const pid = r.PaperID ?? r.paperId ?? r.ID ?? r.id ?? null;
        const isHit = pid != null && String(pid) === String(this.highlightPaperId);
        a = isHit ? 1.0 : 0.12; // highlight ONE, fade others
      }

      color[4*i+0] = colBase[0];
      color[4*i+1] = colBase[1];
      color[4*i+2] = colBase[2];
      color[4*i+3] = a;
    }
    this.buffers.color.subdata(color);
  }

  // NEW: external API
  setHighlightByPaperId(paperId) {
    this.highlightPaperId = paperId ?? null;
    this._applyHighlight();
    this.draw();
  }
  clearHighlight() {
    this.highlightPaperId = null;
    this._applyHighlight();
    this.draw();
  }

  _allocBuffers(n) {
    const regl = this.regl;
    const needAlloc = (buf, req) => !buf || buf._length < req;

    if (needAlloc(this.buffers.position, n * 2)) {
      this.buffers.position = regl.buffer({ usage: 'dynamic', type: 'float', length: n * 2 * 4 });
      this.buffers.position._length = n * 2;
    }
    if (needAlloc(this.buffers.size, n)) {
      this.buffers.size = regl.buffer({ usage: 'dynamic', type: 'float', length: n * 4 });
      this.buffers.size._length = n;
    }
    if (needAlloc(this.buffers.color, n * 4)) {
      this.buffers.color = regl.buffer({ usage: 'dynamic', type: 'float', length: n * 4 * 4 });
      this.buffers.color._length = n * 4;
    }
  }

  _createDrawCmd() {
    return this.regl({
      depth: { enable: false },
      blend: {
        enable: true,
        func: { srcRGB: 'src alpha', srcAlpha: 'one', dstRGB: 'one minus src alpha', dstAlpha: 'one minus src alpha' },
      },
      attributes: {
        a_position: () => this.buffers.position,
        a_size: () => this.buffers.size,
        a_color: () => this.buffers.color,
      },
      count: () => this.count,
      primitive: 'points',
      vert: `
        precision mediump float;
        attribute vec2 a_position;
        attribute float a_size;
        attribute vec4 a_color;
        uniform vec2 u_xDomain;
        uniform vec2 u_yDomain;
        uniform vec2 u_viewport;
        uniform float u_pointScale;
        varying vec4 v_color;

        void main() {
          float x = (a_position.x - u_xDomain.x) / (u_xDomain.y - u_xDomain.x);
          float y = (a_position.y - u_yDomain.x) / (u_yDomain.y - u_yDomain.x);
          float ndcX = x * 2.0 - 1.0;
          float ndcY = 1.0 - y * 2.0;

          gl_Position = vec4(ndcX, ndcY, 0.0, 1.0);
          gl_PointSize = max(1.0, a_size * u_pointScale);
          v_color = a_color;
        }
      `,
      frag: `
        precision mediump float;
        varying vec4 v_color;
        void main() {
          vec2 c = gl_PointCoord - 0.5;
          float d = dot(c, c);
          if (d > 0.25) discard;
          gl_FragColor = v_color;
        }
      `,
      uniforms: {
        u_xDomain: () => this.currentUniforms.xDomain,
        u_yDomain: () => this.currentUniforms.yDomain,
        u_viewport: () => this.currentUniforms.viewport,
        u_pointScale: () => (this.level === 0 ? 2.0 : 1.0),
      }
    });
  }

  draw() {
    this.regl.poll();
    this.regl.clear({ color: [0,0,0,0], depth: 1 });
    if (this.count > 0) this.drawCmd();
  }

  destroy() { this.regl.destroy(); }
}
