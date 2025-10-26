<template>
  <div ref="deckContainer" style="position: relative; width: 100%; height: 100%;">
    <div ref="deckRoot" id="deckgl-root" style="position:absolute; inset:0;"></div>

    <!-- Sidebar kept as-is -->
    <div class="sidebar" :class="{ open: sidebarOpen }">
      <button class="close" @click="closeSidebar">✕</button>

      <template v-if="sidebarMode==='cluster'">
        <h3 style="margin:0 0 10px 0;">Cluster details</h3>
        <div v-if="selectedCluster">
          <div><b>Cluster ID:</b> {{ selectedCluster.ClusterID }}</div>
          <div><b>Name:</b> {{ selectedCluster.GeneratedName || '—' }}</div>
          <div><b>Papers:</b> {{ selectedCluster.PAPER_COUNT ?? '—' }}</div>
        </div>

        <div style="margin-top:12px;">
          <button class="primary" @click="fetchClusterPapers" :disabled="sidebarLoading">
            {{ sidebarLoading ? 'Loading…' : 'Full papers in this cluster' }}
          </button>
          <div v-if="sidebarError" style="color:#ff7b7b;margin-top:8px">{{ sidebarError }}</div>
        </div>

        <hr style="margin:16px 0;border-color:#1b2231" />
        <button class="ghost" @click="backToL0">Back to L0</button>
      </template>

      <template v-else>
        <div v-if="sidebarLoading" class="sb-skel">
          <div class="s-line w60"></div>
          <div class="s-line w90"></div>
          <div class="s-line w80"></div>
        </div>

        <div v-else-if="sidebarError" class="sb-error">
          {{ sidebarError }}
        </div>

        <div v-else-if="paperView" class="sb-card">
          <h4 class="sb-title">{{ paperView.title || 'Untitled paper' }}</h4>

          <div class="sb-kv">
            <span>Author name</span>
            <strong>{{ paperView.authors || '—' }}</strong>
          </div>

          <div class="sb-kv">
            <span>Abstract</span>
            <strong class="sb-abstract-inline">
              {{ paperView.abstract || 'No abstract available.' }}
            </strong>
          </div>

          <div class="sb-actions">
            <a
              v-if="paperView.url"
              :href="paperView.url"
              class="sb-btn primary"
              target="_blank"
              rel="noopener"
            >
              View Full Paper
            </a>
            <button v-else class="sb-btn disabled" disabled>Link not available</button>
            <button v-if="!isSearchActive" class="sb-btn ghost" @click="backToL0">Back to L0</button>
          </div>
        </div>

        <div v-else class="sb-muted">Click a paper to see details.</div>
      </template>
    </div>
  </div>
</template>

<script>
import { Deck, COORDINATE_SYSTEM, OrthographicView } from '@deck.gl/core';
import { ScatterplotLayer } from '@deck.gl/layers';
import { ZoomController } from '@/utils/zoomController';
import { DataLoader } from '@/utils/dataLoader';

// ---- color helpers (unchanged) ----
function fnv1a(str) { let h = 2166136261 >>> 0; for (let i=0;i<str.length;i++){ h^=str.charCodeAt(i); h=Math.imul(h,16777619);} return h>>>0; }
function hslToRgb(h,s,l){ s=Math.max(0,Math.min(1,s)); l=Math.max(0,Math.min(1,l)); const c=(1-Math.abs(2*l-1))*s; const hh=(h%360)/60; const x=c*(1-Math.abs((hh%2)-1)); let r=0,g=0,b=0;
  if(0<=hh&&hh<1)[r,g,b]=[c,x,0]; else if(1<=hh&&hh<2)[r,g,b]=[x,c,0]; else if(2<=hh&&hh<3)[r,g,b]=[0,c,x]; else if(3<=hh&&hh<4)[r,g,b]=[0,x,c]; else if(4<=hh&&hh<5)[r,g,b]=[x,0,c]; else [r,g,b]=[c,0,x];
  const m=l-c/2; r=Math.round((r+m)*255); g=Math.round((g+m)*255); b=Math.round((b+m)*255); return [r,g,b]; }
function colorForClusterId(clusterId, alpha = 230) { const h = fnv1a(String(clusterId ?? '')) % 360; const [r,g,b] = hslToRgb(h,0.65,0.52); return [r,g,b,alpha]; }

export default {
  name: 'DeckGlChart',
  props: {
    debug: { type: Boolean, default: false },

    /* ⬅️ added: these match what you pass from App.vue */
    isSearchActive: { type: Boolean, default: false },        // ⬅️ added
    paperIds: { type: Array, default: () => [] },             // ⬅️ added
    yearStart: { type: Number, default: 2000 },               // ⬅️ added
    yearEnd: { type: Number, default: 2025 },                  // ⬅️ added

    selectedPaperId: { type: [String, Number], default: null },  // clicked result id
    ringWidth: { type: Number, default: 4 },                     // thickness (px)
    ringOffset: { type: Number, default: 8 },                    // radius offset (px)

  },
  data() {
    return {
      level: 0,
      zoomK: 1,
      pointCount: 0,
      deck: null,
      zoomController: null,
      dataLoader: null,

      sidebarOpen: false,
      sidebarLoading: false,
      sidebarError: null,
      sidebarData: null,
      highlightedPaperId: null,

      sidebarMode: 'paper',
      selectedCluster: null,
      manualRenderActive: false,
      l0Cache: null,

      tooltipEl: null,
      baseView: { target: [0, 0, 0], zoom: 0 },

      // (used in your L2 windowing logic)
      useL1WindowForL2: false,
      l1LockedBBox: null,
      hoveredKey: null,      // which point/cluster is under the cursor
      lastRows: [],          // cache the most recent rows we rendered
    };
  },
  methods: {
    // call this when the year range changes
_onYearRangeChanged() {
  // if you were showing filtered papers from a search,
  // keep that behavior; just re-run loadForLevel,
  // which already branches based on isSearchActive/paperIds.
  const bbox = this.zoomController?.bboxData?.() || null;
  this.loadForLevel(this.level, bbox, null);
},

    focusPaperById(paperId) {
  // turn it into our hover key so renderLevel highlights
  const key = `p:${paperId}`;
  this.hoveredKey = key;

  // if the point is in current rows, gently recenter
  const rows = this.lastRows || [];
  const row = rows.find(r => {
    const pid = r.PaperID ?? r.paperId ?? r.ID ?? r.id;
    return String(pid) === String(paperId);
  });
  if (row) {
    const x = row.XCoOrd ?? row.x ?? row.X ?? 0;
    const y = row.YCoOrd ?? row.y ?? row.Y ?? 0;
    // keep current zoom, move target
    const vs = this.zoomController?.deckViewState?.();
    const zoom = (vs && typeof vs.zoom === 'number') ? vs.zoom : this.baseView.zoom;
    this.deck.setProps({ viewState: { id:'ortho', target:[x,y,0], zoom } });
  }

  // ensure re-render with the new hoveredKey
  if (Array.isArray(rows) && rows.length) {
    this.renderLevel(this.level, rows);
  }
},


    hoverKeyFor(row) {
      // Prefer PaperID when present (L1/L2), otherwise fall back to ClusterID (L0).
      const pid = row.PaperID ?? row.paperId ?? row.ID ?? row.id;
      if (pid != null) return `p:${pid}`;
      const cid = row.ClusterID ?? row.clusterId ?? row.Cluster;
      if (cid != null) return `c:${cid}`;
      // fallback to coordinates (rare)
      const x = row.XCoOrd ?? row.x ?? row.X ?? 0;
      const y = row.YCoOrd ?? row.y ?? row.Y ?? 0;
      return `xy:${x},${y}`;
    },


    getPaperId(row) {
      return row.PaperID ?? row.paperId ?? row.ID ?? row.id ?? null;
    },

    // ---------- Deck view helpers ----------
    fitViewToExtent(extent, pad = 1.1) {
      const el = this.$refs.deckContainer;
      const W = el.clientWidth || 1;
      const H = el.clientHeight || 1;
      const [minX, minY, maxX, maxY] = extent;
      const cx = (minX + maxX) / 2;
      const cy = (minY + maxY) / 2;
      const rangeX = Math.max(1e-6, (maxX - minX) * pad);
      const rangeY = Math.max(1e-6, (maxY - minY) * pad);
      const scale = Math.min(W / rangeX, H / rangeY);
      const zoom = Math.log2(Math.max(1e-6, scale));
      this.baseView = { target: [cx, cy, 0], zoom };
      this.deck.setProps({ viewState: { ...this.baseView, id: 'ortho' } });
    },

    // ---------- Tooltip helpers (unchanged) ----------
    _renderTooltipContent(row, level) {
      const esc = s => String(s ?? '').replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
      const v = (r, ...keys) => { for (const k of keys) if (r[k] != null) return r[k]; return ''; };
      if (level === 0) {
        return `
          <div><b>GeneratedName:</b> ${esc(v(row,'GeneratedName'))}</div>
          <div><b>PAPER_COUNT:</b> ${esc(v(row,'PAPER_COUNT','count'))}</div>
          <div><b>ClusterID:</b> ${esc(v(row,'ClusterID','clusterId'))}</div>
        `;
      }
      const distRaw = v(row, 'distance', 'Distance', 'dist');
      const distance = typeof distRaw === 'number' ? distRaw.toFixed(3) : esc(distRaw);
      return `
        <div><b>ClusterID:</b> ${esc(v(row,'ClusterID','clusterId'))}</div>
        <div><b>GeneratedName:</b> ${esc(v(row,'GeneratedName'))}</div>
        <div><b>PaperID:</b> ${esc(v(row,'PaperID','paperId','ID','id'))}</div>
        <div><b>Title:</b> ${esc(v(row,'Title','title'))}</div>
        <div><b>distance:</b> ${distance}</div>
        <div><b>Level:</b> L${level}</div>
      `;
    },
    _ensureTooltipEl() {
      if (this.tooltipEl) return;
      const tip = document.createElement('div');
      Object.assign(tip.style, {
        position: 'absolute', pointerEvents: 'none', zIndex: '1000',
        background: 'rgba(20,20,25,0.95)', color: '#fff', padding: '8px 10px',
        borderRadius: '8px', font: '12px/1.35 system-ui, -apple-system, Segoe UI, Roboto, sans-serif',
        boxShadow: '0 6px 16px rgba(0,0,0,0.35)', transform: 'translate(12px, 12px)',
        opacity: '0', transition: 'opacity 120ms ease', maxWidth: '360px',
        whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis'
      });
      this.$refs.deckContainer.appendChild(tip);
      this.tooltipEl = tip;
    },
    _showTooltip(px, py, html) { this._ensureTooltipEl(); this.tooltipEl.innerHTML = html; this.tooltipEl.style.left = `${px}px`; this.tooltipEl.style.top = `${py}px`; this.tooltipEl.style.opacity = '1'; },
    _hideTooltip() { if (this.tooltipEl) this.tooltipEl.style.opacity = '0'; },
    _onOverlayMove(ev) {
      if (!this.deck) return;
      const containerRect = this.$refs.deckContainer.getBoundingClientRect();
      const canvasRect = this.deck.canvas.getBoundingClientRect();
      const x = ev.clientX - canvasRect.left;
      const y = ev.clientY - canvasRect.top;
      const info = this.deck.pickObject({ x, y, radius: 0, layerIds: ['papers'] });
      if (info && info.object) {
        const px = ev.clientX - containerRect.left;
        const py = ev.clientY - containerRect.top;
        this._showTooltip(px, py, this._renderTooltipContent(info.object, this.level));
      
        // --- NEW: set hovered key + re-render with ring ---
        const key = this.hoverKeyFor(info.object);
        if (key !== this.hoveredKey) {
          this.hoveredKey = key;
          if (Array.isArray(this.lastRows) && this.lastRows.length) {
            this.renderLevel(this.level, this.lastRows);
          }
        } 
      } else {
        this._hideTooltip();
        if (this.hoveredKey != null) {
          this.hoveredKey = null;
          if (Array.isArray(this.lastRows) && this.lastRows.length) {
            this.renderLevel(this.level, this.lastRows);
          }
        }
      }
    },
    _onOverlayLeave() { 
      this._hideTooltip(); 
      if (this.hoveredKey != null) {
        this.hoveredKey = null;
        if (Array.isArray(this.lastRows) && this.lastRows.length) {
          this.renderLevel(this.level, this.lastRows);
        }
      }
    },

    

  //   // ---------- Rendering ----------
    renderLevel(lvl, rows) {

      // cache the last rendered rows so hover re-renders can use them
      this.lastRows = Array.isArray(rows) ? rows : [];

      // --- compute highlight target (if any) ---
      const hoveredKey = this.hoveredKey;
      const isHovered = (d) => hoveredKey && this.hoverKeyFor(d) === hoveredKey;

      
      const layer = new ScatterplotLayer({
        id: 'papers',
        data: rows,
        pickable: true,
        autoHighlight: false,
        radiusUnits: 'pixels',
        parameters: { depthTest: false },
        coordinateSystem: COORDINATE_SYSTEM.CARTESIAN,
        coordinateOrigin: [0, 0, 0],
        getPosition: d => [ d.XCoOrd ?? d.x ?? d.X ?? 0, d.YCoOrd ?? d.y ?? d.Y ?? 0, 0 ],
        getRadius: d => {
          if (lvl === 0) {
            const c = d.PAPER_COUNT ?? d.count ?? 1;
            const r = Math.min(10, Math.max(1.5, Math.sqrt(c) * 0.35));
            return isHovered(d) ? r + 0.6 : r; // subtle bump on hover
            // return Math.min(10, Math.max(1.5, Math.sqrt(c) * 0.35));
          }
          return isHovered(d) ? 2.4 : 1.8;
        },
        onHover: info => this.handlePointHover?.(info),
        onClick: info => {
          if (!info.object) return;
          const paperId = this.getPaperId(info.object);
          if (paperId) {
            this.sidebarMode = 'paper';
            this.openPaperSidebar(paperId);
          } else {
            this.selectedClusterId = info.object.ClusterID ?? info.object.clusterId ?? info.object.Cluster;
          }
        },
        // brighten the hovered point
        getFillColor: d => {
          if (isHovered(d)) {
            // brighten / fully opaque on hover
            return [255, 255, 255, 255];
          }
          return colorForClusterId(d.ClusterID ?? d.clusterId ?? d.Cluster ?? 'x');
        },

        stroked: false,
    getLineColor: [255, 255, 255, 180],
    getLineWidth:10,
    lineWidthUnits: 'pixels',

    // onHover: info => this.handlePointHover?.(info), // keep your hook
    // onClick: info => {
    //   if (!info.object) return;
    //   const paperId = this.getPaperId(info.object);
    //   if (paperId) {
    //     this.sidebarMode = 'paper';
    //     this.openPaperSidebar(paperId);
    //   } else {
    //     this.selectedClusterId = info.object.ClusterID ?? info.object.clusterId ?? info.object.Cluster;
    //   }
    // },
    updateTriggers: {
      getRadius: [lvl, hoveredKey],
      getFillColor: [hoveredKey],
      getLineColor: [hoveredKey],
      getLineWidth: [hoveredKey],
    }
        

    });

    // --- HOVER RING LAYER (drawn on top; no fill, just a glow ring) ---
  const ringData =
    hoveredKey && Array.isArray(rows) ? rows.filter(r => this.hoverKeyFor(r) === hoveredKey) : [];

  const ringLayer = new ScatterplotLayer({
    id: 'papers-hover-ring',
    data: ringData,
    pickable: false,
    parameters: { depthTest: false },
    coordinateSystem: COORDINATE_SYSTEM.CARTESIAN,
    coordinateOrigin: [0, 0, 0],
    getPosition: d => [ d.XCoOrd ?? d.x ?? d.X ?? 0, d.YCoOrd ?? d.y ?? d.Y ?? 0, 0 ],

    // ring radius = base radius + extra pixels
    getRadius: d => {
      const baseR = (lvl === 0)
        ? Math.min(10, Math.max(1.5, Math.sqrt((d.PAPER_COUNT ?? d.count ?? 1)) * 0.35))
        : 1.8;
      return baseR + (this.ringOffset || 8 ); // the ring sits outside the point
    },

    filled: false,
    stroked: false,
    lineWidthUnits: 'pixels',
    getLineWidth: this.ringWidth || 10,
    // white→cyan-ish ring looks nice on dark bg
    getLineColor: [255, 255, 255, 180],
    // soft opacity via composite
    opacity: 0.95,

        updateTriggers: {
          getRadius: [lvl, hoveredKey , this.ringOffset],
          getLineWidth:[this.ringWidth]
        }
      });


      this.deck.setProps({ layers: [layer ,ringLayer] });
    },

    // ---------- Data ----------
    async loadForLevel(lvl, bbox, clusterIDs) {
      if (this.manualRenderActive) {
        // When in manual cluster-papers mode, ignore auto LOD reloads.
        return;
      }

      /* ⬅️ EARLY BRANCH: if search is active and paperIds are provided,
            fetch via /paper/filtered-papers instead of /coordinates. */
      if (this.isSearchActive && Array.isArray(this.paperIds) && this.paperIds.length > 0) { // ⬅️ added
        try {                                                                                 // ⬅️ added
          const rows2 = await this.dataLoader.loadFilteredPapersByIds(                        // ⬅️ added
            this.paperIds,
            { yearStart: this.yearStart, yearEnd: this.yearEnd }
          );
          this.manualRenderActive = true;   // freeze LOD while showing filtered results   // ⬅️ added
          this.level = 2;                   // render as papers (L2 style)                  // ⬅️ added
          this.pointCount = rows2.length;
          this.renderLevel(2, rows2);

          if (rows2.length) { // fit view to filtered set
            const xs = rows2.map(r => r.XCoOrd ?? r.x ?? r.X ?? 0);
            const ys = rows2.map(r => r.YCoOrd ?? r.y ?? r.Y ?? 0);
            const minX = Math.min(...xs), maxX = Math.max(...xs);
            const minY = Math.min(...ys), maxY = Math.max(...ys);
            this.fitViewToExtent([minX, minY, maxX, maxY], 1.08);
          }
          return; // ⬅️ added (stop normal L0/L1/L2 flow)
        } catch (e) {                                                                         // ⬅️ added
          console.error('Filtered load failed, falling back to normal flow:', e);             // ⬅️ added
          // fall through to normal logic                                                     // ⬅️ added
        }                                                                                     // ⬅️ added
      }

      // ---- Normal LOD flow (unchanged) ----
      let rows = [];
      try {
        if (lvl === 0) {
          rows = await this.dataLoader.load(0, { yearStart: this.yearStart, yearEnd: this.yearEnd });
          this.l0Cache = rows; // keep a copy for restoring

          if (rows.length && this.pointCount === 0) {
            const xs = rows.map(r => r.XCoOrd ?? r.x ?? r.X ?? 0);
            const ys = rows.map(r => r.YCoOrd ?? r.y ?? r.Y ?? 0);
            const minX = Math.min(...xs), maxX = Math.max(...xs);
            const minY = Math.min(...ys), maxY = Math.max(...ys);
            this.fitViewToExtent([minX, minY, maxX, maxY]);
          }
          this.zoomController.setL0Data(rows);
        } else if (lvl === 1) {
          let ids = Array.isArray(clusterIDs) ? clusterIDs : this.zoomController.visibleClusterIDs();
          ids = (ids || []).slice(0, 200);
          rows = ids.length
            ? await this.dataLoader.load(1, { clusterIDs: ids, yearStart: this.yearStart, yearEnd: this.yearEnd })
            : [];
        } else {
          // prefer the L1 window if enabled and available
          let useBBox = (this.useL1WindowForL2 && Array.isArray(this.l1LockedBBox))
            ? this.l1LockedBBox
            : bbox;

          // tiny padding to avoid edge clipping
          const padBBox = (bb, padFrac = 0.01) => {
            if (!bb) return bb;
            const [x0,y0,x1,y1] = bb.map(Number);
            const w = x1 - x0, h = y1 - y0;
            return [x0 - w*padFrac, y0 - h*padFrac, x1 + w*padFrac, y1 + h*padFrac];
          };

          useBBox = padBBox(useBBox, 0.01);

          const rows2 = await this.dataLoader.load(2, { bbox: useBBox, yearStart: this.yearStart, yearEnd: this.yearEnd });
          this.pointCount = rows2.length;
          this.renderLevel(2, rows2);
          return;
        }
      } catch (err) {
        console.error('Error loading data for L', lvl, err);
        rows = [];
      }

      this.pointCount = rows.length;
      this.renderLevel(lvl, rows);
    },

    // === Click → paper sidebar (unchanged from your post) ===
    async onOverlayClick(ev) {
      try {
        if (!this.deck || !this.deck.canvas) return;

        const rect = this.deck.canvas.getBoundingClientRect();
        const x = ev.clientX - rect.left;
        const y = ev.clientY - rect.top;

        const info = this.deck.pickObject({ x, y, radius: 4, layerIds: ['papers'] });
        if (!info || !info.object) return;

        const row = info.object.original || info.object;

        if (this.manualRenderActive) {
          const paperId = this.getPaperId(row);
          if (paperId != null) {
            this.sidebarMode = 'paper';
            this.openPaperSidebar(paperId);
          }
          return;
        }

        if (this.level === 0) {
          this.selectedCluster = {
            ClusterID: row.ClusterID ?? row.clusterId ?? row.Cluster ?? null,
            GeneratedName: row.GeneratedName ?? null,
            PAPER_COUNT: row.PAPER_COUNT ?? row.count ?? null
          };
          this.sidebarMode = 'cluster';
          this.sidebarError = null;
          this.sidebarOpen = true;
          this.sidebarLoading = false;
          return;
        }

        const paperId = this.getPaperId(row);
        if (paperId != null) {
          this.sidebarMode = 'paper';
          this.openPaperSidebar(paperId);
        }
      } catch (err) {
        this.sidebarLoading = false;
        this.sidebarError = `Failed to load: ${err.message}`;
      }
    },

    async onOverlayDblClick(ev) {
      ev.preventDefault?.();
      ev.stopPropagation?.();
      if (ev.stopImmediatePropagation) ev.stopImmediatePropagation();

      if (this.level !== 0 || !this.deck || !this.deck.canvas) return;

      const rect = this.deck.canvas.getBoundingClientRect();
      const x = ev.clientX - rect.left;
      const y = ev.clientY - rect.top;

      const info = this.deck.pickObject({ x, y, radius: 4, layerIds: ['papers'] });
      if (!info || !info.object) return;

      const obj = info.object;
      const isCluster = (obj.PAPER_COUNT ?? obj.count) != null && this.getPaperId(obj) == null;
      if (!isCluster) return;

      this.selectedCluster = {
        ClusterID: obj.ClusterID ?? obj.clusterId ?? obj.Cluster ?? null,
        GeneratedName: obj.GeneratedName ?? null,
        PAPER_COUNT: obj.PAPER_COUNT ?? obj.count ?? null
      };

      this.sidebarMode = 'cluster';
      this.sidebarError = null;
      this.sidebarOpen = true;
      this.sidebarLoading = false;
    },

    async openPaperSidebar(paperId) {
      this.sidebarOpen = true;
      this.sidebarLoading = true;
      this.sidebarError = null;
      this.sidebarData = null;

      try {
        const url = `http://127.0.0.1:5000/api/paper-details?paperID=${encodeURIComponent(paperId)}`;
        const res = await fetch(url, { method: 'GET' });
        if (!res.ok) {
          const text = await res.text().catch(() => '');
          throw new Error(`HTTP ${res.status} ${text}`);
        }
        this.sidebarData = await res.json();
      } catch (err) {
        this.sidebarError = `Failed to load: ${err.message}`;
      } finally {
        this.sidebarLoading = false;
      }

      this.highlightedPaperId = paperId;
      this.reglRenderer?.setHighlightByPaperId?.(paperId);
    },

    async fetchClusterPapers() {
      if (!this.selectedCluster?.ClusterID) return;
      this.sidebarLoading = true;
      this.sidebarError = null;

      try {
        const url = `http://127.0.0.1:5000/api/papers-bycluster?clusterID=${encodeURIComponent(this.selectedCluster.ClusterID)}`;
        const res = await fetch(url, { method: 'GET' });
        if (!res.ok) {
          const text = await res.text().catch(() => '');
          throw new Error(`HTTP ${res.status} ${text}`);
        }
        const papers = await res.json();

        this.manualRenderActive = true;
        this.level = 2;
        this.pointCount = Array.isArray(papers) ? papers.length : 0;

        this.renderLevel(2, papers);

        if (Array.isArray(papers) && papers.length) {
          const xs = papers.map(r => r.XCoOrd ?? r.x ?? r.X ?? 0);
          const ys = papers.map(r => r.YCoOrd ?? r.y ?? r.Y ?? 0);
          const minX = Math.min(...xs), maxX = Math.max(...xs);
          const minY = Math.min(...ys), maxY = Math.max(...ys);
          this.fitViewToExtent([minX, minY, maxX, maxY], 1.08);
        }
      } catch (err) {
        this.sidebarError = `Failed to load: ${err.message}`;
      } finally {
        this.sidebarLoading = false;
      }
    },

    async backToL0() {
      this.manualRenderActive = false;
      this.level = 0;
      this.sidebarMode = 'paper';
      this.selectedCluster = null;
      this.sidebarOpen = false;
      this.sidebarError = null;
      this.sidebarData = null;

      try {
        const l0 = this.l0Cache || await this.dataLoader.load(0, { yearStart: this.yearStart, yearEnd: this.yearEnd });
        this.pointCount = l0.length;
        if (l0.length) {
          const xs = l0.map(r => r.XCoOrd ?? r.x ?? r.X ?? 0);
          const ys = l0.map(r => r.YCoOrd ?? r.y ?? r.Y ?? 0);
          const minX = Math.min(...xs), maxX = Math.max(...xs);
          const minY = Math.min(...ys), maxY = Math.max(...ys);
          this.fitViewToExtent([minX, minY, maxX, maxY]);
        }
        this.renderLevel(0, l0);
      } catch (e) {
        console.error('Failed to restore L0:', e);
        this.renderLevel(0, []);
      }
    },

    closeSidebar() {
      this.sidebarOpen = false;
      this.sidebarLoading = false;
      this.sidebarError = null;
      this.sidebarData = null;
      this.highlightedPaperId = null;
      this.sidebarMode = 'paper';
      this.reglRenderer?.clearHighlight?.();
    }
  },

  computed: {
    paperView() {
      const raw = Array.isArray(this.sidebarData) ? this.sidebarData[0] : this.sidebarData;
      if (!raw || typeof raw !== 'object') return null;
      const url = raw.Url || raw.URL || raw.url || null;
      return {
        title:   raw.Title   || raw.title   || null,
        authors: raw.Authors || raw.authors || raw.Author || raw.author || null,
        abstract: raw.Abstract || raw.abstract || null,
        url
      };
    }
  },

  /* ⬅️ Optional: re-trigger a load when search toggles after mount */
  watch: {

    yearStart() {
    this._onYearRangeChanged();
  },
  yearEnd() {
    this._onYearRangeChanged();
  },
    selectedPaperId(newVal) {
      if (newVal == null) {
        if (this.hoveredKey) {
          this.hoveredKey = null;
          if (this.lastRows?.length) this.renderLevel(this.level, this.lastRows);
        }
        return;
      }
      // trigger highlight
      this.focusPaperById(newVal);
    },
    ringWidth() {
      if (this.lastRows?.length) this.renderLevel(this.level, this.lastRows);
    },
    ringOffset() {
      if (this.lastRows?.length) this.renderLevel(this.level, this.lastRows);
    },

    isSearchActive() {
      // trigger a reload using current level/bbox so the branch executes
      // const vs = this.zoomController?.deckViewState?.() || { target: [0,0,0], zoom: 0 };
      const bbox = this.zoomController?.currentBBox?.() || null;
      this.loadForLevel(this.level, bbox, null);
    },
    paperIds() {
      // const vs = this.zoomController?.deckViewState?.() || { target: [0,0,0], zoom: 0 };
      const bbox = this.zoomController?.currentBBox?.() || null;
      this.loadForLevel(this.level, bbox, null);
    }
  },

  async mounted() {
    this.deck = new Deck({
      parent: this.$refs.deckRoot,
      views: [new OrthographicView({ id: 'ortho' })],
      controller: false,
      viewState: { id: 'ortho', target: [0, 0, 0], zoom: 0 },
      layers: []
    });

    this.dataLoader = new DataLoader('http://127.0.0.1:5000/api');

    this.zoomController = new ZoomController(this.$refs.deckContainer, { x: [-2, 2], y: [-2, 2] });
    
    // 🔇 hide the HUD ring drawn by the overlay
    const ov = this.zoomController?.overlay;
    if (ov) {
      ov.classList?.add('zoom-overlay');         // give it a class so we can style it
      Object.assign(ov.style, {
        border: 'none',
        outline: 'none',
        boxShadow: 'none',
        background: 'transparent'
      });
    }



    this.zoomController.overlay.addEventListener('mousemove', this._onOverlayMove);
    this.zoomController.overlay.addEventListener('mouseleave', this._onOverlayLeave);

    this._onClickBound = (e) => this.onOverlayClick(e);
    this._onDblClickBound = (e) => this.onOverlayDblClick(e);
    this.zoomController?.overlay?.addEventListener('click', this._onClickBound, { passive: false , capture: true });
    this.zoomController?.overlay?.addEventListener('dblclick', this._onDblClickBound, { passive: false });

    this.zoomController.onLevelChange(async (lvl, bbox, clusterIDs) => {
      if (lvl === 1) this.l1LockedBBox = bbox ? [...bbox] : null;
      if (lvl === 0) this.l1LockedBBox = null;
      this.level = lvl;
      await this.loadForLevel(lvl, bbox, clusterIDs);
    });

    this.zoomController.onZoomChange(({ k }) => {
      this.zoomK = k;
      const viewState = this.zoomController.deckViewState();
      this.deck.setProps({ viewState: { id: 'ortho', ...viewState } });
      this.deck.redraw(true);
    });

    // Initial L0 (will be overridden automatically if search is active)
    try {
      const l0 = await this.dataLoader.load(0, { yearStart: this.yearStart, yearEnd: this.yearEnd });
      this.zoomController.setL0Data(l0);
      this.pointCount = l0.length;
      this.l0Cache = l0;

      if (l0.length) {
        const xs = l0.map(r => r.XCoOrd ?? r.x ?? r.X ?? 0);
        const ys = l0.map(r => r.YCoOrd ?? r.y ?? r.Y ?? 0);
        const minX = Math.min(...xs), maxX = Math.max(...xs);
        const minY = Math.min(...ys), maxY = Math.max(...ys);
        this.fitViewToExtent([minX, minY, maxX, maxY]);
      }

      this.renderLevel(0, l0);

      // If search already active on mount, trigger filtered load immediately
      if (this.isSearchActive && Array.isArray(this.paperIds) && this.paperIds.length > 0) {
        this.loadForLevel(this.level, null, null);
      }
    } catch (e) {
      console.error('Failed to load L0:', e);
      this.renderLevel(0, []);
    }
  },

  beforeUnmount() {
    if (this.zoomController?.overlay) {
      this.zoomController.overlay.removeEventListener('mousemove', this._onOverlayMove);
      this.zoomController.overlay.removeEventListener('mouseleave', this._onOverlayLeave);
    }
    this.zoomController?.destroy?.();
    this.deck?.finalize?.();

    if (this._onClickBound && this.zoomController?.overlay) {
      this.zoomController.overlay.removeEventListener('click', this._onClickBound);
      this._onClickBound = null;
    }
    if (this._onDblClickBound && this.zoomController?.overlay) {
      this.zoomController.overlay.removeEventListener('dblclick', this._onDblClickBound, { capture: true });
      this._onDblClickBound = null;
    }
  }
};
</script>

<style scoped>
:host {
  display: block;
  width: 100%;
  height: 100%;
}
</style>

<style>

/* kill any pseudo-element ring from the zoom overlay */
.zoom-overlay::before,
.zoom-overlay::after {
  content: none !important;
  display: none !important;
}

/* ====== Global dark background (soft vignette) ====== */
html, body, #app {
  background: radial-gradient(1000px 600px at 20% 0%, #0b1220 0%, #0a1422 40%, #0a111a 100%) fixed;
  color: #e6edf3;
}

/* ====== Deck container helpers (optional, subtle inset padding look) ====== */
#deckgl-root {
  /* gives a faint inner glow to the plot area */
  filter: drop-shadow(0 10px 30px rgba(0,0,0,.35));
}

/* ====== Sidebar (curved, dark glass, full-height) ====== */
.sidebar {
  position: fixed;
  top: 0;
  right: 0;
  height: 100dvh;
  width: 420px;
  max-width: 90vw;

  /* dark translucent glass */
  background: rgba(16, 22, 33, 0.75);
  backdrop-filter: blur(18px);
  -webkit-backdrop-filter: blur(18px);

  color: #e6edf3;
  border-left: 1px solid rgba(255,255,255,0.06);
  box-shadow: -14px 0 36px rgba(2, 8, 23, 0.6), inset 0 1px 0 rgba(255,255,255,0.04);

  transform: translateX(100%);
  transition: transform 220ms ease;
  border-radius: 16px 0 0 16px;

  overflow: auto;
  padding: 18px 16px 20px;
  z-index: 1500;
}
.sidebar.open { transform: translateX(0); }

/* Close button */
.sidebar .close {
  position: absolute;
  top: 10px;
  right: 10px;
  width: 32px;
  height: 32px;
  border-radius: 10px;
  border: 1px solid rgba(255,255,255,0.08);
  background: rgba(255,255,255,0.03);
  color: #cbd5e1;
  cursor: pointer;
  transition: transform .12s ease, box-shadow .16s ease, background .16s ease, border-color .16s ease;
}
.sidebar .close:hover {
  transform: translateY(-1px);
  background: rgba(255,255,255,0.06);
  border-color: rgba(255,255,255,0.18);
  box-shadow: 0 6px 16px rgba(0,0,0,0.35);
}

/* headings inside sidebar */
.sidebar h3, .sidebar h4 {
  color: #e8f0ff;
  letter-spacing: .2px;
}

/* Subtle horizontal rule */
.sidebar hr {
  border: 0;
  height: 1px;
  background: linear-gradient(to right, rgba(255,255,255,0.06), rgba(255,255,255,0.02));
}

/* ====== Buttons (neon primary, glass ghost) ====== */
.primary,
.ghost {
  width: 100%;
  border-radius: 12px;
  cursor: pointer;
  will-change: transform;
  transition:
    transform 120ms ease,
    box-shadow 160ms ease,
    background 160ms ease,
    border-color 160ms ease,
    color 160ms ease;
}

/* Primary — blue→cyan neon gradient */
.primary {
  padding: 12px 14px;
  border: 1px solid rgba(0, 195, 255, 0.35);
  background: linear-gradient(90deg, #0b64ff 0%, #00b7ff 100%);
  color: #eaf4ff;
  box-shadow:
    0 10px 22px rgba(0, 153, 255, 0.22),
    inset 0 1px 0 rgba(255,255,255,0.25);
}
.primary:hover:not(:disabled),
.primary:focus-visible:not(:disabled) {
  transform: translateY(-1px);
  box-shadow:
    0 16px 32px rgba(0, 183, 255, 0.28),
    0 0 0 3px rgba(0, 183, 255, 0.18);
  outline: none;
}
.primary:active:not(:disabled) {
  transform: translateY(0);
  box-shadow: 0 8px 18px rgba(0, 153, 255, 0.22);
}
.primary:disabled { opacity: 0.6; cursor: default; }

/* Ghost — glass outline with hover fill */
.ghost {
  padding: 12px 14px;
  border: 1px solid rgba(0, 195, 255, 0.35);
  background: linear-gradient(90deg, #0b64ff 0%, #00b7ff 100%);
  color: #eaf4ff;
  box-shadow:
    0 10px 22px rgba(0, 153, 255, 0.22),
    inset 0 1px 0 rgba(255,255,255,0.25);
}
.ghost:hover:not(:disabled),
.ghost:focus-visible:not(:disabled) {
  transform: translateY(-1px);
  box-shadow:
    0 16px 32px rgba(0, 183, 255, 0.28),
    0 0 0 3px rgba(0, 183, 255, 0.18);
  outline: none;
}
.ghost:active:not(:disabled) {
  transform: translateY(0);
  box-shadow: 0 8px 18px rgba(0, 153, 255, 0.22);
}

/* ====== Paper details view (sb-*) ====== */
.sb-card {
  background: rgba(255,255,255,0.03);
  border: 1px solid rgba(255,255,255,0.08);
  backdrop-filter: blur(8px);
  border-radius: 14px;
  padding: 14px;
  box-shadow: inset 0 1px 0 rgba(255,255,255,0.04);
}
.sb-title {
  font-size: 1rem;
  font-weight: 700;
  margin: 0 0 10px 0;
  color: #f0f7ff;
}
.sb-kv {
  display: grid;
  grid-template-columns: 110px 1fr;
  gap: 8px 12px;
  align-items: start;
  margin: 10px 0;
}
.sb-kv span { color: #9fb1c9; font-size: .9rem; }
.sb-kv strong { color: #e6edf3; font-weight: 600; }
.sb-abstract-inline {
  display: block;
  max-height: 160px;
  overflow: auto;
  line-height: 1.5;
  color: #dbe9ff;
}

/* Action row inside paper view */
.sb-actions {
  margin-top: 14px;
  display: grid;
  grid-template-columns: 1fr;
  gap: 10px;
}
.sb-btn {
  display: inline-flex;
  justify-content: center;
  align-items: center;
  min-height: 42px;
  border-radius: 12px;
  text-decoration: none;
}
.sb-btn.primary { /* inherit .primary look */
  border: 1px solid rgba(0, 195, 255, 0.35);
  background: linear-gradient(90deg, #0b64ff 0%, #00b7ff 100%);
  color: #eaf4ff;
}
.sb-btn.ghost { /* inherit .ghost look */
  border: 1px solid rgba(255,255,255,0.14);
  background: rgba(255,255,255,0.02);
  color: #cfe6ff;
}
.sb-btn.disabled {
  opacity: .55;
  cursor: not-allowed;
  border: 1px solid rgba(255,255,255,0.1);
  background: rgba(255,255,255,0.04);
  color: #a7b4c7;
}

.sb-muted {
  color: #9fb1c9;
  background: rgba(255,255,255,0.03);
  border: 1px solid rgba(255,255,255,0.06);
  padding: 12px;
  border-radius: 12px;
}
.sb-error {
  color: #ff8a8a;
  background: rgba(255, 60, 60, 0.08);
  border: 1px solid rgba(255, 60, 60, 0.2);
  padding: 10px 12px;
  border-radius: 10px;
}

/* Skeleton while loading */
.sb-skel .s-line {
  height: 12px;
  margin: 8px 0;
  border-radius: 6px;
  background: linear-gradient(90deg, rgba(255,255,255,0.06) 0%, rgba(255,255,255,0.12) 50%, rgba(255,255,255,0.06) 100%);
  background-size: 200% 100%;
  animation: sbShimmer 1.2s linear infinite;
}
.sb-skel .w60 { width: 60%; }
.sb-skel .w80 { width: 80%; }
.sb-skel .w90 { width: 90%; }
@keyframes sbShimmer {
  0% { background-position: 200% 0; }
  100% { background-position: -200% 0; }
}

/* ====== Custom Scrollbars (WebKit) for the sidebar & abstract ====== */
.sidebar::-webkit-scrollbar,
.sb-abstract-inline::-webkit-scrollbar {
  width: 10px;
}
.sidebar::-webkit-scrollbar-track,
.sb-abstract-inline::-webkit-scrollbar-track {
  background: transparent;
}
.sidebar::-webkit-scrollbar-thumb,
.sb-abstract-inline::-webkit-scrollbar-thumb {
  background: linear-gradient(180deg, #0b64ff, #00b7ff);
  border-radius: 10px;
  border: 2px solid rgba(16,22,33,0.8);
}

/* ====== Reduce motion ====== */
@media (prefers-reduced-motion: reduce) {
  .sidebar, .primary, .ghost, .sb-btn { transition: none; }
  .sb-skel .s-line { animation: none; }
}
</style>

