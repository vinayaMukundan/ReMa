<template>
  <div ref="deckContainer" style="position: relative; width: 100%; height: 100%;">
    <div ref="deckRoot" id="deckgl-root" style="position: absolute; inset: 0;"></div>
  
    <!-- Sidebar kept as-is -->
    <div class="sidebar" :class="{ open: sidebarOpen }">
      <button class="close" @click="closeSidebar">✕</button>

      <template v-if="sidebarMode === 'cluster'">
        <!-- <h3 style="margin:0 0 10px 0;">Cluster details</h3> -->
        <div v-if="selectedCluster">
          <!-- <div><b>Cluster ID:</b> {{ selectedCluster.ClusterID }}</div> -->
          <div style="text-align: center;">
            <b>{{ selectedCluster.GeneratedName || '—' }}</b>
          </div>

          <hr style="margin: 16px 0; border-color: #1b2231" />

          <div>
            <b class="papers_style">Papers:</b> {{ selectedCluster.PAPER_COUNT ?? '—' }}
          </div>

          <!-- Cluster Summary (matches sb-kv style) -->
          <div class="sb-kv" style="margin-top: 10px;">
            <span style="font-weight: 600; color: #cbd5e1;">Cluster Analysis</span>

            <!-- Loading -->
            <span v-if="clusterSummaryLoading" style="color: #60a5fa; font-style: italic;">
              Loading…
            </span>

            <!-- Error -->
            <span v-else-if="clusterSummaryError" style="color: #f87171; font-style: italic;">
              {{ clusterSummaryError }}
            </span>

            <!-- Summary Text -->
            <span
              v-else
              style="
                white-space: pre-line;
                color: #e5e7eb;
                line-height: 1.3;
                text-align: left;
              "
            >
              {{ clusterSummary || '—' }}
            </span>
          </div>
        </div>

        <div style="margin-top: 12px;">
          <button class="primary" @click="fetchClusterPapers" :disabled="sidebarLoading">
            {{ sidebarLoading ? 'Loading…' : 'Isolate Cluster In Map' }}
          </button>

          <div v-if="sidebarError" style="color: #ff7b7b; margin-top: 8px;">
            {{ sidebarError }}
          </div>
        </div>

        <hr style="margin: 16px 0; border-color: #1b2231" />
        <button class="blue-btn" @click="backToL0">Back to Map</button>
        <hr style="margin: 16px 0; border-color: #1b2231" />
        <!-- <button class="blue-btn" @click="openTrendChart">View Publication Trend Chart</button> -->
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

          <hr style="margin: 16px 0; border-color: #1b2231" />
          <div class="sb-kv">
            <span>Author(s):</span>
            <strong>{{ paperView.authors || '—' }}</strong>
          </div>

          <div class="sb-kv">
            <span>Cluster</span>
            <strong>{{ paperView.GeneratedName || '—' }}</strong>
          </div>

          <div class="sb-kv">
            <span>Citations</span>
            <strong>{{ paperView.CitationCount || '—' }}</strong>
          </div>

          <div class="sb-kv">
            <span>Publication date</span>
            <strong>{{ paperView.DateOfPublication || '—' }}</strong>
          </div>

          <div class="sb-kv">
            <span>Venue</span>
            <strong>{{ paperView.Venue || '—' }}</strong>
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
              class="blue-btn"
              target="_blank"
              rel="noopener"
            >
              View Full Paper
            </a>

            <button v-else class="sb-btn disabled" disabled>
              Link not available
            </button>

            <button v-if="!isSearchActive" class="blue-btn" @click="backToL0">
              Back to Map
            </button>
          </div>
        </div>

        <div v-else class="sb-muted">
          Click a paper to see details.
        </div>
      </template>
    </div>
  </div>
</template>

<script>
import { Deck, COORDINATE_SYSTEM, OrthographicView } from '@deck.gl/core';
import { ScatterplotLayer } from '@deck.gl/layers';
import { ZoomController } from '@/utils/zoomController';
import { DataLoader } from '@/utils/dataLoader';
import { colorForClusterId } from '@/utils/clusterColors';
import { fetchClusterSummaryForCluster } from '@/utils/clusterSummary';
 
export default {
  name: 'DeckGlChart',
  props: {
    debug: { type: Boolean, default: false },
    isSearchActive: { type: Boolean, default: false }, 
    paperIds: { type: Array, default: () => [] }, 
    yearStart: { type: Number, default: 2015 },
    yearEnd: { type: Number, default: 2025 }, 
    selectedPaperId: { type: [String, Number], default: null }, 
    ringWidth: { type: Number, default: 4 }, 
    ringOffset: { type: Number, default: 8 } 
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
      l0data: null,
      tooltipEl: null,
      baseView: { target: [0, 0, 0], zoom: 0 },
      useL1WindowForL2: true,
      l1LockedBBox: null,
      hoveredKey: null, // which point/cluster is under the cursor
      lastRows: [], // cache the most recent rows we rendered
      clusterSummary: null,
      clusterSummaryLoading: false,
      clusterSummaryError: null
    };
  },
  methods: {
    //function used to fetch Cluster summary
    async fetchClusterSummary() {
      const clusterID = this.selectedCluster?.ClusterID;
      if (!clusterID) return;
      this.clusterSummaryLoading = true;
      this.clusterSummaryError = null;
      this.clusterSummary = null;
      const { summary, error } = await fetchClusterSummaryForCluster(clusterID);
      if (error) {
        this.clusterSummaryError = error;
        this.clusterSummary = '';
      } else {
        this.clusterSummary = summary;
      }
      this.clusterSummaryLoading = false;
    },

    //This function trigger the selected result card id and highlight that in the chart 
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
        this.deck.setProps({ viewState: { id: 'ortho', target: [x, y, 0], zoom } });
      }

      // ensure re-render with the new hoveredKey
      if (Array.isArray(rows) && rows.length) {
        this.renderLevel(this.level, rows);
      }
    },
    //This function used to fetch papers within the cluster - this is called when the user click on the Isolate Cluster papers button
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
        localStorage.setItem('Isolate-Cluster-Papers', String(true));
        this.$emit('isolate-mode-change', true); // notify parent


      } catch (err) {
        this.sidebarError = `Failed to load: ${err.message}`;
      } finally {
        this.sidebarLoading = false;
      }
    },
    //called when the user click on the "Back to map " button 
    async backToL0() {
      this.manualRenderActive = false;
      this.level = 0;
      this.sidebarMode = 'paper';
      this.selectedCluster = null;
      this.sidebarOpen = false;
      this.sidebarError = null;
      this.sidebarData = null;

      // NEW
      this.clusterSummary = null;
      this.clusterSummaryLoading = false;
      this.clusterSummaryError = null;
      try {
        const l0 = this.l0data || await this.dataLoader.load(0, { yearStart: this.yearStart, yearEnd: this.yearEnd });
        this.pointCount = l0.length;
        if (l0.length) {
          const xs = l0.map(r => r.XCoOrd ?? r.x ?? r.X ?? 0);
          const ys = l0.map(r => r.YCoOrd ?? r.y ?? r.Y ?? 0);
          const minX = Math.min(...xs), maxX = Math.max(...xs);
          const minY = Math.min(...ys), maxY = Math.max(...ys);
          this.fitViewToExtent([minX, minY, maxX, maxY]);
        }
        this.renderLevel(0, l0);

        localStorage.setItem('Isolate-Cluster-Papers', String(false));
        this.$emit('isolate-mode-change', false); // notify parent

      } catch (e) {
        console.error('Failed to restore L0:', e);
        this.renderLevel(0, []);
      }
    },
    //show ToolTip at the Result Map 
    showTooltipAt(paperObject, level = this.level) {
      if (!paperObject) return;
      // You can position tooltip roughly in center of viewport or from paper coordinates
      const rect = this.$refs.deckContainer.getBoundingClientRect();
      const px = rect.width / 2;  // or compute from paperObject if you have coordinates
      const py = rect.height / 2;
      const html = this.renderTooltipContent(paperObject, level);
      this.showTooltip(px, py, html);
    },
    //this is to show ToolTip
    showTooltip(px, py, html) {
      this.ensureTooltipEl();

      // set content first so the box measures correctly
      this.tooltipEl.innerHTML = html;
      this.tooltipEl.style.opacity = '1';

      // default offset away from cursor
      const OFFSET_X = 12;
      const OFFSET_Y = 12;

      // initial placement near given point (viewport coords expected)
      let left = px + OFFSET_X;
      let top  = py + OFFSET_Y;

      // measure and clamp to viewport
      const { innerWidth: vw, innerHeight: vh } = window;
      const rect = this.tooltipEl.getBoundingClientRect();

      // if it overflows right, flip to left side of the cursor
      if (left + rect.width + 8 > vw) {
        left = Math.max(8, px - rect.width - OFFSET_X);
      }
      // if it overflows bottom, flip above the cursor
      if (top + rect.height + 8 > vh) {
        top = Math.max(8, py - rect.height - OFFSET_Y);
      }

      // final clamp
      left = Math.min(Math.max(8, left), vw - rect.width - 8);
      top  = Math.min(Math.max(8, top),  vh - rect.height - 8);

      this.tooltipEl.style.left = `${left}px`;
      this.tooltipEl.style.top  = `${top}px`;
    },
    renderTooltipContent(row, level) {
      const esc = s =>
        String(s ?? '').replace(
          /[&<>"']/g,
          m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m])
        );
      const v = (r, ...keys) => { for (const k of keys) if (r[k] != null) return r[k]; return ''; };
      if (level === 0) {
        return `
          <div><b></b> ${esc(v(row,'GeneratedName'))}</div>
        `;
      }
      return `
        <div><b></b> ${esc(v(row,'Title','title'))}</div>
      `;
    },
    //Tooltip styling 
    ensureTooltipEl() {
      if (this.tooltipEl) return;

      const tip = document.createElement('div');
      Object.assign(tip.style, {
        // outside local stacking contexts; always above sidebar
        position: 'fixed',
        pointerEvents: 'none',
        zIndex: '5000', // > sidebar's 1500

        // visual
        background: 'rgba(20,20,25,0.95)',
        color: '#fff',
        padding: '10px 12px',
        borderRadius: '10px',
        font: '12px/1.45 system-ui, -apple-system, Segoe UI, Roboto, sans-serif',
        boxShadow: '0 6px 16px rgba(0,0,0,0.35)',
        opacity: '0',
        transition: 'opacity 120ms ease',

        // content sizing: grow to fit text
        display: 'inline-block',
        width: 'max-content',
        maxWidth: 'min(70vw, 640px)', // responsive cap
        whiteSpace: 'normal',          // allow wrapping
        wordWrap: 'break-word',        // wrap long tokens
        overflow: 'visible',           // no clipping
      });

      document.body.appendChild(tip);
      this.tooltipEl = tip;
    },
    hideTooltip() {
      if (this.tooltipEl) this.tooltipEl.style.opacity = '0';
    },
    onOverlayMove(ev) {
      if (!this.deck) return;

      const canvasRect = this.deck.canvas.getBoundingClientRect();

      // x,y for picking are canvas-relative
      const x = ev.clientX - canvasRect.left;
      const y = ev.clientY - canvasRect.top;

      const info = this.deck.pickObject({ x, y, radius: 0, layerIds: ['papers'] });
      if (info && info.object) {
        // Use the pick's x,y (canvas pixels) not the mouse (viewport) pixels.
        // Convert to viewport (client) pixels by adding the canvas' offset:
        const px = canvasRect.left + info.x; // info.x == x you passed, but use from info for safety
        const py = canvasRect.top  + info.y;

        this.showTooltip(px, py, this.renderTooltipContent(info.object, this.level));

        // your hover highlight code
        const key = this.hoverKeyFor(info.object);
        if (key !== this.hoveredKey) {
          this.hoveredKey = key;
          if (Array.isArray(this.lastRows) && this.lastRows.length) {
            this.renderLevel(this.level, this.lastRows);
          }
        }
      } else {
        this.hideTooltip?.();
        if (this.hoveredKey != null) {
          this.hoveredKey = null;
          if (Array.isArray(this.lastRows) && this.lastRows.length) {
            this.renderLevel(this.level, this.lastRows);
          }
        }
      }
    },
    onOverlayLeave() {
      this.hideTooltip();
      if (this.hoveredKey != null) {
        this.hoveredKey = null;
        if (Array.isArray(this.lastRows) && this.lastRows.length) {
          this.renderLevel(this.level, this.lastRows);
        }
      }
    },
    //This helps to load Paper-side bar , fetch data from the paper-details api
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
    },
    //Used to take the PaperId 
    getPaperId(row) {
      return row.PaperID ?? row.paperId ?? row.ID ?? row.id ?? null;
    },
    //Load data points for scatterplot chart 
    async loadForLevel(lvl, bbox, clusterIDs) {

      //loading data from filtered papers API - Chart data loading when the search is active
      if (this.isSearchActive && Array.isArray(this.paperIds) && this.paperIds.length >= 0) { 

        try { 

          const rows2 = await this.dataLoader.loadFilteredPapersByIds( 
            this.paperIds,
            { yearStart: this.yearStart, yearEnd: this.yearEnd }
          );
          this.manualRenderActive = true; 
          this.level = 2;
          this.pointCount = rows2.length;
          this.renderLevel(2, rows2);

          if (rows2.length) { // fit view to filtered set
            const xs = rows2.map(r => r.XCoOrd ?? r.x ?? r.X ?? 0);
            const ys = rows2.map(r => r.YCoOrd ?? r.y ?? r.Y ?? 0);
            const minX = Math.min(...xs), maxX = Math.max(...xs);
            const minY = Math.min(...ys), maxY = Math.max(...ys);
            this.fitViewToExtent([minX, minY, maxX, maxY], 1.08);
          }

          return; 
        } catch (e) { 
          console.error('Filtered load failed, falling back to normal flow:', e); 
        }
      }

      // ---- Normal LOD flow (unchanged) ----
      let rows = [];
      try {
        if (lvl === 0) {
          rows = await this.dataLoader.load(0, { yearStart: this.yearStart, yearEnd: this.yearEnd });
          this.l0data = rows; 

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

          // normalize first
          const normalizeBBox = (bb) => {
            if (!bb || bb.length !== 4) return null;
            let [x0, y0, x1, y1] = bb.map(Number);
            if (![x0, y0, x1, y1].every(Number.isFinite)) return null;
            if (x0 > x1) [x0, x1] = [x1, x0];
            if (y0 > y1) [y0, y1] = [y1, y0];
            return [x0, y0, x1, y1];
          };
        
          // tiny padding to avoid edge clipping
          const padBBox = (bb, padFrac = 0.01) => {
            if (!bb) return bb;
            const [x0, y0, x1, y1] = bb.map(Number);
            const w = x1 - x0, h = y1 - y0;
            return [x0 - w * padFrac, y0 - h * padFrac, x1 + w * padFrac, y1 + h * padFrac];
          };

          useBBox = normalizeBBox(useBBox);
          if (!useBBox) {
            // no valid bbox → skip L2 fetch safely
            this.renderLevel(2, []);
            return;
          }
          useBBox = padBBox(useBBox, 0.01);

          const rows2 = await this.dataLoader.load(2, { bbox: useBBox, yearStart: this.yearStart, yearEnd: this.yearEnd });
          this.pointCount = rows2.length;
          this.renderLevel(2, rows2); //used to Render level 2 
          return;
        }
      } catch (err) {
        console.error('Error loading data for L', lvl, err);
        rows = [];
      }

      this.pointCount = rows.length;
      this.renderLevel(lvl, rows); // used to render level 1 
    },
    // call this when the year range changes
    onYearRangeChanged() {
      const bbox = this.zoomController?.bboxData?.() || null;
      this.loadForLevel(this.level, bbox, null);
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
    //function for render level 
    renderLevel(lvl, rows) {
      // cache the last rendered rows so hover re-renders can use them
      this.lastRows = Array.isArray(rows) ? rows : [];

      // --- compute highlight target (if any) ---
      const hoveredKey = this.hoveredKey;
      const isHovered = d => hoveredKey && this.hoverKeyFor(d) === hoveredKey;

      const layer = new ScatterplotLayer({
        id: 'papers',
        data: rows,
        pickable: true,
        autoHighlight: false,
        radiusUnits: 'pixels',
        parameters: { depthTest: false },
        coordinateSystem: COORDINATE_SYSTEM.CARTESIAN,
        coordinateOrigin: [0, 0, 0],
        getPosition: d => [d.XCoOrd ?? d.x ?? d.X ?? 0, d.YCoOrd ?? d.y ?? d.Y ?? 0, 0],
        getRadius: d => {
          if (lvl === 0) {
            const c = d.PAPER_COUNT ?? d.count ?? 1;
            const r = Math.max(3, Math.min(26, 4 + 3.2 * Math.log10(Math.max(1, c))));
            return isHovered(d) ? r + 1.2 : r; // subtle bump on hover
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
        getLineWidth: 10,
        lineWidthUnits: 'pixels',
        updateTriggers: {
          getRadius: [lvl, hoveredKey],
          getFillColor: [hoveredKey],
          getLineColor: [hoveredKey],
          getLineWidth: [hoveredKey]
        }
      });

      const ringData =
        hoveredKey && Array.isArray(rows)
          ? rows.filter(r => this.hoverKeyFor(r) === hoveredKey)
          : [];

      const ringLayer = new ScatterplotLayer({
        id: 'papers-hover-ring',
        data: ringData,
        pickable: false,
        parameters: { depthTest: false },
        coordinateSystem: COORDINATE_SYSTEM.CARTESIAN,
        coordinateOrigin: [0, 0, 0],
        getPosition: d => [d.XCoOrd ?? d.x ?? d.X ?? 0, d.YCoOrd ?? d.y ?? d.Y ?? 0, 0],

        // ring radius = base radius + extra pixels
        getRadius: d => {
          const baseR = (lvl === 0)
            ? Math.min(10, Math.max(1.5, Math.sqrt((d.PAPER_COUNT ?? d.count ?? 1)) * 0.35))
            : 1.8;
          return baseR + (this.ringOffset || 8); // the ring sits outside the point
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
          getRadius: [lvl, hoveredKey, this.ringOffset],
          getLineWidth: [this.ringWidth]
        }
      });

      this.deck.setProps({ layers: [layer, ringLayer] });
    },
    //close bar
    closeSidebar() {
      this.sidebarOpen = false;
      this.sidebarLoading = false;
      this.sidebarError = null;
      this.sidebarData = null;
      this.highlightedPaperId = null;
      this.sidebarMode = 'paper';
      this.selectedCluster = null;
      this.clusterSummary = null;
      this.clusterSummaryLoading = false;
      this.clusterSummaryError = null;
    },
    //click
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
      this.baseView = { target: [cx, cy, 0],zoom };
      this.deck.setProps({ viewState: { ...this.baseView, id: 'ortho' } });
    }, 
    formatDateOfPublication(dateStr){
      return dateStr.split(' ').slice(0, 4).join(' ');
    }

  },
  computed: {
    //side bar data rendering
    paperView() {
      const raw = Array.isArray(this.sidebarData) ? this.sidebarData[0] : this.sidebarData;
      if (!raw || typeof raw !== 'object') return null;
      const url = raw.Url || raw.URL || raw.url || null;
      const formatedDateOfPublication = this.formatDateOfPublication(raw.DateOfPublication)
      return {
        title: raw.Title || raw.title || null,
        CitationCount: raw.CitationCount,
        DateOfPublication: formatedDateOfPublication,
        GeneratedName : raw.GeneratedName,
        Venue: raw.Venue,
        authors: raw.Authors || raw.authors || raw.Author || raw.author || null,
        abstract: raw.Abstract || raw.abstract || null,
        url
      };
    }
  },
  watch: {
    //this is used when the user select a Cluster at L0 level and this function returns Cluster-summary
    selectedCluster(newVal, oldVal) {
      const newId = newVal?.ClusterID ?? null;
      const oldId = oldVal?.ClusterID ?? null;
      if (newId && newId !== oldId) {
        this.fetchClusterSummary();
      }
    },
    //this is called when the user click on the Result cards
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
    yearStart() {
      this.onYearRangeChanged();
    },
    yearEnd() {
      this.onYearRangeChanged();
    },
    ringWidth() {
      if (this.lastRows?.length) this.renderLevel(this.level, this.lastRows);
    },
    ringOffset() {
      if (this.lastRows?.length) this.renderLevel(this.level, this.lastRows);
    },
    isSearchActive() {
      const bbox = this.zoomController?.bboxData?.() || null;
      this.loadForLevel(this.level, bbox, null);
    },
    paperIds() {
      const bbox = this.zoomController?.bboxData?.() || null;
      this.loadForLevel(this.level, bbox, null);
    }
  },
  async mounted() {
    const start = performance.now();   // start timing
    this.deck = new Deck({
      parent: this.$refs.deckRoot,
      views: [new OrthographicView({ id: 'ortho' })],
      controller: false,
      viewState: { id: 'ortho', target: [0, 0, 0], zoom: 0 },
      layers: []
    });

    this.dataLoader = new DataLoader('http://127.0.0.1:5000/api');

    this.zoomController = new ZoomController(this.$refs.deckContainer, { x: [-2, 2], y: [-2, 2] });

    const ov = this.zoomController?.overlay;
    if (ov) {
      ov.classList?.add('zoom-overlay'); // give it a class so we can style it
      Object.assign(ov.style, {
        border: 'none',
        outline: 'none',
        boxShadow: 'none',
        background: 'transparent'
      });
    }

    this.zoomController.overlay.addEventListener('mousemove', this.onOverlayMove);
    this.zoomController.overlay.addEventListener('mouseleave', this.onOverlayLeave);

    this._onClickBound = (e) => this.onOverlayClick(e);
    // this._onDblClickBound = (e) => this.onOverlayClick(e);
    this.zoomController?.overlay?.addEventListener('click', this._onClickBound, { passive: false, capture: true });
    this.zoomController?.overlay?.addEventListener('dblclick',this._onClickBound, { passive: false, capture: true });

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
      this.l0data = l0;

      if (l0.length) {
        const xs = l0.map(r => r.XCoOrd ?? r.x ?? r.X ?? 0);
        const ys = l0.map(r => r.YCoOrd ?? r.y ?? r.Y ?? 0);
        const minX = Math.min(...xs), maxX = Math.max(...xs);
        const minY = Math.min(...ys), maxY = Math.max(...ys);
        this.fitViewToExtent([minX, minY, maxX, maxY]);
      }

      this.renderLevel(0, l0);
      // const elapsed = (performance.now() - start).toFixed(2);
      // console.log(`LoadTime_L${this.lvl}: ${elapsed} ms`);

      // If search already active on mount, trigger filtered load immediately
      if (this.isSearchActive && Array.isArray(this.paperIds) && this.paperIds.length >= 0) {
        this.loadForLevel(this.level, null, null);
      }
    } catch (e) {
      console.error('Failed to load L0:', e);
      this.renderLevel(0, []);
    }finally {
      const elapsed = (performance.now() - start).toFixed(2);
      console.log(`LoadTime_L${this.lvl}: ${elapsed} ms`);
    }
  },
  beforeUnmount() {
    if (this.zoomController?.overlay) {
      this.zoomController.overlay.removeEventListener('mousemove', this.onOverlayMove);
      this.zoomController.overlay.removeEventListener('mouseleave', this.onOverlayLeave);
    }
    this.zoomController?.destroy?.();
    this.deck?.finalize?.();

    if (this._onClickBound && this.zoomController?.overlay) {
      this.zoomController.overlay.removeEventListener('click', this._onClickBound);
      this._onClickBound = null;
    }
    if (this._onDblClickBound && this.zoomController?.overlay) {
      this.zoomController.overlay.removeEventListener('dblclick', this._onClickBound);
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

html, body, #app {
  background: radial-gradient(1000px 600px at 20% 0%, #0a162b 0%, #0a162b 40%, #0a162b 100%) fixed;
  color: #e6edf3;
}

#deckgl-root {
  filter: drop-shadow(0 10px 30px rgba(0,0,0,.35));
}

/* side bar stylinhg*/
.sidebar {
  position: fixed;
  top: 0;
  right: 0;
  height: 100dvh;
  width: 420px;
  max-width: 90vw;

  /* dark translucent glass */
  background: rgba(8, 20, 42, 0.868);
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

/* Close button - side bar */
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

/* ====== Buttons (neon primary, glass blue-btn) ====== */
.primary,
.blue-btn {
  text-decoration: none;          /* kill underline */
  display: inline-flex;           /* center text inside */
  align-items: center;
  justify-content: center;
  min-height: 42px;  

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

/* blue-btn — glass outline with hover fill */
.blue-btn {
  padding: 12px 14px;
  border: 1px solid rgba(0, 195, 255, 0.35);
  background: linear-gradient(90deg, #0b64ff 0%, #00b7ff 100%);
  color: #eaf4ff;
  box-shadow:
    0 10px 22px rgba(0, 153, 255, 0.22),
    inset 0 1px 0 rgba(255,255,255,0.25);
}
.blue-btn:hover:not(:disabled),
.blue-btn:focus-visible:not(:disabled) {
  text-decoration: none;

  transform: translateY(-1px);
  box-shadow:
    0 16px 32px rgba(0, 183, 255, 0.28),
    0 0 0 3px rgba(0, 183, 255, 0.18);
  outline: none;
}
.blue-btn:active:not(:disabled) {
  transform: translateY(0);
  box-shadow: 0 8px 18px rgba(0, 153, 255, 0.22);
}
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
  max-height: 260px;
  overflow: auto;
  line-height: 1.5;
  color: #dbe9ff;
}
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
.sb-btn.blue-btn { /* inherit .blue-btn look */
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
@media (prefers-reduced-motion: reduce) {
  .sidebar, .primary, .blue-btn, .sb-btn { transition: none; }
  .sb-skel .s-line { animation: none; }
}

.papers_style{
  padding-right: 60px;
}
</style>