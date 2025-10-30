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

    //d3.js zoom function called here
    this.zoom = d3.zoom()
      .scaleExtent([0.1, 50])
      .on('zoom', (ev) => this._onZoom(ev));

    d3.select(this.overlay).call(this.zoom);

    this._resize();
    window.addEventListener('resize', this._resizeBound = () => this._resize(), { 
      passive: true 
    });
  }

  // call this when you (re)load L0 so we can pick visible clusters for L1
  setL0Data(rows) {
    this.l0Data = Array.isArray(rows) ? rows : [];
  }
  //select the visible cluster ID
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
    const sy = ry(1) - ry(0);
    const pixelsPerData = Math.max(1e-6, Math.min(sx, Math.abs(sy)));

    // Deck orthographic scale = 2^zoom  â†’  zoom = log2(scale)
    const zoom = Math.log2(pixelsPerData);

    return { target: [cx, cy, 0], zoom };
  }
  //used to resize the scales
  _resize() {
    const w = Math.max(1, this.container.clientWidth);
    const h = Math.max(1, this.container.clientHeight);
    this.x0.range([0, w]);
    this.y0.range([0, h]);

    const B = Math.max(w, h) * 50; 
    d3.select(this.overlay).call(this.zoom
      .extent([[0, 0], [w, h]])
      .translateExtent([[-B, -B], [w + B, h + B]])
    );
  }
  //used to call when the user zoomin /out
  _onZoom(event) {
    this.transform = event.transform;
    const k = this.transform.k;

    const newLevel = k < 2 ? 0 : (k < 6 ? 1 : 2);
    if (newLevel !== this.level) {
      this.level = newLevel;
      this.emitLevel();
    }
    this.emitZoom();
  }
  rescaledX() { return this.transform.rescaleX(this.x0); }
  rescaledY() { return this.transform.rescaleY(this.y0); }

  // [minX, minY, maxX, maxY] in data coordinates
  bboxData() {
    const w = this.container.clientWidth || 1;
    const h = this.container.clientHeight || 1;
    const rx = this.rescaledX();
    const ry = this.rescaledY();
  
    // With y0.range([0,h]), pixel 0 is TOP and pixel h is BOTTOM.
    // Convert to data coords, then normalize so min<=max.
    let x0 = rx.invert(0);
    let x1 = rx.invert(w);
    let yTop = ry.invert(0);  
    let yBot = ry.invert(h);   
  
    const minX = Math.min(x0, x1);
    const maxX = Math.max(x0, x1);
    const minY = Math.min(yBot, yTop);
    const maxY = Math.max(yBot, yTop);
  
    if (![minX, minY, maxX, maxY].every(Number.isFinite)) {
      return null; 
    }
    return [minX, minY, maxX, maxY];
  }
  emitLevel() {
    const bbox = this.bboxData();
    const clusters = this.visibleClusterIDs();
    for (const cb of this.levelCbs) cb(this.level, bbox || undefined , clusters);
  }
  emitZoom() {
    const bbox = this.bboxData();
    for (const cb of this.zoomCbs) cb({ k: this.transform.k, bbox: bbox || undefined, transform: this.transform });
  }
  destroy() {
    window.removeEventListener('resize', this._resizeBound);
    d3.select(this.overlay).on('.zoom', null);
    if (this.overlay && this.overlay.parentNode) this.overlay.parentNode.removeChild(this.overlay);
  }
}