// src/utils/tooltipManager.js
import { debounce } from './debounce';

export class TooltipManager {
  /**
   * @param {HTMLElement} container positioned parent of the canvas/overlay
   * @param {{getX?, getY?}} accessors  // optional; defaults read XCoOrd/YCoOrd
   */
  constructor(container, accessors = {}) {
    this.container = container;
    this.rows = [];
    this.level = 0;

    this.getX = accessors.getX || (r => r.XCoOrd ?? r.x ?? r.X ?? 0);
    this.getY = accessors.getY || (r => r.YCoOrd ?? r.y ?? r.Y ?? 0);

    // Either use our own projector computed from bbox, or caller-provided projector/scales
    this.projector = null; // function (x,y) => [px,py]
    this.xScale = null;    // data -> px
    this.yScale = null;

    // kept for bbox-based projector
    this._bbox = null;     // [minX, minY, maxX, maxY]

    // spatial index
    this.cellSize = 24;
    this.grid = new Map(); // "cx,cy" -> array of row indices

    this.width = 1;
    this.height = 1;

    this.pointer = { x: 0, y: 0 };
    this._onMove = this._onMove.bind(this);
    this._onLeave = this._onLeave.bind(this);

    // tooltip element
    this.tip = document.createElement('div');
    Object.assign(this.tip.style, {
      position: 'absolute',
      pointerEvents: 'none',
      zIndex: '1000',
      background: 'rgba(20,20,25,0.95)',
      color: '#fff',
      padding: '8px 10px',
      borderRadius: '8px',
      font: '12px/1.35 system-ui, -apple-system, Segoe UI, Roboto, sans-serif',
      boxShadow: '0 6px 16px rgba(0,0,0,0.35)',
      transform: 'translate(12px, 12px)',
      opacity: '0',
      transition: 'opacity 120ms ease',
      maxWidth: '360px',
      whiteSpace: 'nowrap',
      overflow: 'hidden',
      textOverflow: 'ellipsis',
    });
    this.container.appendChild(this.tip);

    // debounced to avoid thrashing during continuous zoom
    this.rebuildIndex = debounce(() => this._rebuildIndex(), 60);

    this._attachedEl = null;
  }

  // Optional: renderer's projector
  setProjector(fn /* (x,y) => [px, py] */) {
    this.projector = typeof fn === 'function' ? fn : null;
    this.rebuildIndex();
  }

  // Optional: D3 scales
  setScales(xScale, yScale) {
    this.xScale = xScale || null;
    this.yScale = yScale || null;
    this._updateSize();
    this.rebuildIndex();
  }

  // NEW: tell the tooltip the current bbox; it will build its own projector
  setBBox(bbox /* [minX,minY,maxX,maxY] */) {
    this._bbox = bbox && bbox.length === 4 ? bbox.slice() : null;
    this._updateSize();

    if (this._bbox) {
      const [minX, minY, maxX, maxY] = this._bbox;
      const W = this.width;
      const H = this.height;
      // flip Y for DOM pixels
      this.projector = (x, y) => {
        const nx = (x - minX) / Math.max(1e-12, (maxX - minX));
        const ny = (y - minY) / Math.max(1e-12, (maxY - minY));
        return [nx * W, (1 - ny) * H];
      };
      this.xScale = this.yScale = null;
    }
    this.rebuildIndex();
  }

  setLevel(level) { this.level = level ?? 0; }

  setData(rows) {
    this.rows = Array.isArray(rows) ? rows : [];
    this.rebuildIndex();
  }

  attachTo(el) {
    if (!el) return;
    if (this._attachedEl) this.detachFrom(this._attachedEl);
    this._attachedEl = el;
    el.addEventListener('mousemove', this._onMove);
    el.addEventListener('mouseleave', this._onLeave);
  }

  detachFrom(el) {
    if (!el) return;
    el.removeEventListener('mousemove', this._onMove);
    el.removeEventListener('mouseleave', this._onLeave);
    if (this._attachedEl === el) this._attachedEl = null;
  }

  _updateSize() {
    const r = this.container.getBoundingClientRect();
    this.width = Math.max(1, r.width);
    this.height = Math.max(1, r.height);
  }

  _project(x, y) {
    if (this.projector) return this.projector(x, y);
    if (this.xScale && this.yScale) return [this.xScale(x), this.yScale(y)];
    if (this._bbox) {
      const [minX, minY, maxX, maxY] = this._bbox;
      const nx = (x - minX) / Math.max(1e-12, (maxX - minX));
      const ny = (y - minY) / Math.max(1e-12, (maxY - minY));
      return [nx * this.width, (1 - ny) * this.height];
    }
    return [NaN, NaN];
  }

  _cellKey(cx, cy) { return `${cx},${cy}`; }

  _rebuildIndex() {
    this._updateSize();
    this.grid.clear();
    if (!this.rows.length) return;

    for (let i = 0; i < this.rows.length; i++) {
      const r = this.rows[i];
      const x = this.getX(r);
      const y = this.getY(r);
      const [px, py] = this._project(x, y);
      if (!isFinite(px) || !isFinite(py)) continue;

      if (px < -32 || py < -32 || px > this.width + 32 || py > this.height + 32) continue;

      const cx = Math.floor(px / this.cellSize);
      const cy = Math.floor(py / this.cellSize);
      const k = this._cellKey(cx, cy);
      let arr = this.grid.get(k);
      if (!arr) this.grid.set(k, (arr = []));
      arr.push(i);
    }
  }

  _neighbors(px, py) {
    const cx = Math.floor(px / this.cellSize);
    const cy = Math.floor(py / this.cellSize);
    const out = [];
    for (let dy = -1; dy <= 1; dy++) {
      for (let dx = -1; dx <= 1; dx++) {
        const arr = this.grid.get(this._cellKey(cx + dx, cy + dy));
        if (arr) out.push(...arr);
      }
    }
    return out;
  }

  _findHit(px, py, radiusPx = 16) {
    if (!this.rows.length) return null;

    let best = -1;
    let bestD2 = radiusPx * radiusPx;

    const cand = this._neighbors(px, py);
    for (const i of cand) {
      const r = this.rows[i];
      const [x, y] = this._project(this.getX(r), this.getY(r));
      const dx = x - px;
      const dy = y - py;
      const d2 = dx*dx + dy*dy;
      if (d2 <= bestD2) {
        bestD2 = d2;
        best = i;
      }
    }
    return best >= 0 ? this.rows[best] : null;
  }

  _onMove(ev) {
    const rect = this.container.getBoundingClientRect();
    const px = ev.clientX - rect.left;
    const py = ev.clientY - rect.top;

    const hit = this._findHit(px, py, this.level === 0 ? 28 : 18);
    if (!hit) {
      this.tip.style.opacity = '0';
      return;
    }

    this.tip.innerHTML = this._renderContent(hit, this.level);
    this.tip.style.left = `${px}px`;
    this.tip.style.top = `${py}px`;
    this.tip.style.opacity = '1';
  }

  _onLeave() { this.tip.style.opacity = '0'; }

  // ---------- programmatic picking helpers ----------
  /** From clientX/clientY (dblclick event), return row or null */
  pickAtClient(clientX, clientY) {
    const rect = this.container.getBoundingClientRect();
    const px = clientX - rect.left;
    const py = clientY - rect.top;
    return this._findHit(px, py, this.level === 0 ? 28 : 18);
  }

  // ---------- ONLY the requested fields per level ----------
  _renderContent(row, level) {
    const esc = s => String(s ?? '').replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
    const val = (r, ...keys) => {
      for (const k of keys) {
        if (r[k] !== undefined && r[k] !== null) return r[k];
      }
      return '';
    };

    if (level === 0) {
      const GeneratedName = val(row, 'GeneratedName');
      const PAPER_COUNT  = val(row, 'PAPER_COUNT', 'count');
      const ClusterID    = val(row, 'ClusterID', 'clusterId');
      return `
        <div><b>GeneratedName:</b> ${esc(GeneratedName)}</div>
        <div><b>PAPER_COUNT:</b> ${esc(PAPER_COUNT)}</div>
        <div><b>ClusterID:</b> ${esc(ClusterID)}</div>
      `;
    }

    // level 1 & 2
    const ClusterID     = val(row, 'ClusterID', 'clusterId');
    const GeneratedName = val(row, 'GeneratedName');
    const PaperID       = val(row, 'PaperID', 'paperId', 'ID', 'id');
    const Title         = val(row, 'Title', 'title');
    const distanceRaw   = val(row, 'distance', 'Distance', 'dist');
    const distance = typeof distanceRaw === 'number'
      ? distanceRaw.toFixed(3)
      : esc(distanceRaw);

    return `
      <div><b>ClusterID:</b> ${esc(ClusterID)}</div>
      <div><b>GeneratedName:</b> ${esc(GeneratedName)}</div>
      <div><b>PaperID:</b> ${esc(PaperID)}</div>
      <div><b>Title:</b> ${esc(Title)}</div>
      <div><b>distance:</b> ${distance}</div>
      <div><b>Level:</b> L${level}</div>
    `;
  }
}