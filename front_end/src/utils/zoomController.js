// src/utils/zoomController.js
import * as d3 from 'd3';

export class ZoomController {
  /**
   * @param {HTMLElement} container the same container that holds your Deck canvas
   * @param {{x:[number,number], y:[number,number]}} initialDomain
   */
  constructor(container, initialDomain = { x: [-2, 2], y: [-2, 2] }) {
    this.container = container;
    this.dom = initialDomain;

    // base linear scales (data -> pixel)
    this.x0 = d3.scaleLinear().domain(this.dom.x);
    this.y0 = d3.scaleLinear().domain(this.dom.y);

    this.transform = d3.zoomIdentity;
    this.level = 0;
    this.levelCbs = [];
    this.zoomCbs = [];

    this.l0Data = []; // used for L1 visible clusters

    // Transparent overlay on top of Deck canvas to capture zoom/pan
    this.overlay = document.createElement('div');
    Object.assign(this.overlay.style, {
      position: 'absolute',
      inset: '0',
      zIndex: '999',
      pointerEvents: 'all',
      background: 'transparent',
      touchAction: 'none',
    });
    this.container.appendChild(this.overlay);

    this.zoom = d3.zoom()
      .scaleExtent([0.1, 50])
      .on('zoom', (ev) => this._onZoom(ev));

    d3.select(this.overlay).call(this.zoom);

    this._resize();
    window.addEventListener('resize', this._resizeBound = () => this._resize(), { passive: true });

    // this.overlay.addEventListener('pointermove', e => {
    //   const rect = this.overlay.getBoundingClientRect();
    //   const px = e.clientX - rect.left;
    //   const py = e.clientY - rect.top;
    
    //   // Convert to data-space with current transform
    //   const rx = this.zoomController.rescaledX();  // transform.rescaleX(x0)
    //   const ry = this.zoomController.rescaledY();
    //   const dataX = rx.invert(px);
    //   const dataY = ry.invert(py);
    
    //   // store or emit
    //   this.pointer = { px, py, dataX, dataY };
    // });
  }

  _resize() {
    const w = Math.max(1, this.container.clientWidth);
    const h = Math.max(1, this.container.clientHeight);
    this.x0.range([0, w]);
    this.y0.range([h, 0]);

    // data -> pixel ranges
    this.x0.range([0, w]);
    this.y0.range([h, 0]);

    // Tell d3-zoom what region represents the interactive viewport
    // so pointer-centered zoom/pan math uses the overlay rect.
    // Also allow generous panning outside the edges (big buffer).
    const B = Math.max(w, h) * 50; // large but finite buffer
    d3.select(this.overlay).call(this.zoom
      .extent([[0, 0], [w, h]])
      .translateExtent([[-B, -B], [w + B, h + B]])
    );
  }

  _onZoom(event) {
    this.transform = event.transform;
    const k = this.transform.k;

    const newLevel = k < 1.5 ? 0 : (k < 2 ? 1 : 2);
    if (newLevel !== this.level) {
      this.level = newLevel;
      this._emitLevel();
    }
    this._emitZoom();
  }

  rescaledX() { return this.transform.rescaleX(this.x0); }
  rescaledY() { return this.transform.rescaleY(this.y0); }

  // [minX, minY, maxX, maxY] in data coordinates
  bboxData() {
    const w = this.container.clientWidth || 1;
    const h = this.container.clientHeight || 1;
    const rx = this.rescaledX();
    const ry = this.rescaledY();
    const minX = rx.invert(0);
    const maxX = rx.invert(w);
    const maxY = ry.invert(0);
    const minY = ry.invert(h);
    return [minX, minY, maxX, maxY];
  }

  // call this when you (re)load L0 so we can pick visible clusters for L1
  setL0Data(rows) {
    this.l0Data = Array.isArray(rows) ? rows : [];
  }

  visibleClusterIDs() {
    if (!this.l0Data.length) return [];
    const [minX, minY, maxX, maxY] = this.bboxData();
    const ids = [];
    for (const p of this.l0Data) {
      const x = p.XCoOrd ?? p.x ?? p.X ?? 0;
      const y = p.YCoOrd ?? p.y ?? p.Y ?? 0;
      const id = p.ClusterID ?? p.clusterId ?? p.Cluster ?? null;
      if (id != null && x >= minX && x <= maxX && y >= minY && y <= maxY) {
        ids.push(id);
      }
    }
    return [...new Set(ids)];
  }

  onLevelChange(cb) { this.levelCbs.push(cb); }
  onZoomChange(cb) { this.zoomCbs.push(cb); }
  // back-compat alias if some code calls onZoom(...)
  onZoom(cb) { this.onZoomChange(cb); }

  _emitLevel() {
    const bbox = this.bboxData();
    const clusters = this.visibleClusterIDs();
    for (const cb of this.levelCbs) cb(this.level, bbox, clusters);
  }

  _emitZoom() {
    const bbox = this.bboxData();
    for (const cb of this.zoomCbs) cb({ k: this.transform.k, bbox, transform: this.transform });
  }

  destroy() {
    window.removeEventListener('resize', this._resizeBound);
    d3.select(this.overlay).on('.zoom', null);
    if (this.overlay && this.overlay.parentNode) this.overlay.parentNode.removeChild(this.overlay);
  }

  deckViewState() {
    const w = this.container.clientWidth || 1;
    const h = this.container.clientHeight || 1;

    const rx = this.rescaledX();
    const ry = this.rescaledY();

    // data-space center of the current viewport (container center in pixels)
    const cx = rx.invert(w / 2);
    const cy = ry.invert(h / 2);

    // pixels per 1 data unit along X/Y
    const sx = rx(1) - rx(0);
    const sy = Math.abs(ry(1) - ry(0));
    const pixelsPerData = Math.max(1e-6, Math.min(sx, sy));

    // Deck orthographic scale = 2^zoom  â†’  zoom = log2(scale)
    const zoom = Math.log2(pixelsPerData);

    return { target: [cx, cy, 0], zoom };
  }

  // (Optional) programmatic re-center: center a data point (x,y) in view
  centerOn(x, y, duration = 250) {
      const sel = d3.select(this.overlay);
      sel.transition().duration(duration)
        .call(this.zoom.translateTo, this.x0(x), this.y0(y));
   }
}