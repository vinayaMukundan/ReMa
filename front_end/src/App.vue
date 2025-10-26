<template>

  <div id="app">

<!-- Intro / Floating screen -->
<!-- <transition name="intro-slide">
    <div v-if="showIntro" class="intro-overlay" aria-modal="true" role="dialog">
      <div class="intro-card">
        <div class="intro-eyebrow">reaserch Maps</div>
        <h1 class="intro-h1">Vinaya Mukundan</h1>

        <button class="intro-btn" type="button" @click="onIntroStart">
          Get started
        </button>
      </div>
    </div>
  </transition> -->




    <!-- Main Search View (HOME) -->
    <div v-if="!showResultsOnly" class="main-view">
      <h1 class="app-title">---Research Maps---</h1>

      <div class="search-section">
        <div class="search-container search-elev">
          <input
            v-model="searchQuery"
            @input="triggerLiveSearch"
            @keyup.enter.prevent.stop="onSearch"
            @focus="showLiveResults = true"
            @blur="hideLiveResults"
            placeholder="Search research papers..."
            class="search-bar modern"
            ref="searchInput"
          />
          <button
            class="search-button modern"
            type="button"
            :disabled="isLoading"
            @click.prevent.stop="onSearch"
          >
            🔍
          </button>
        </div>

        <!-- Live top-10 recommendations -->
        <div
          v-if="showLiveResults && liveSearchResults.length > 0"
          class="live-results panel-elev"
        >
          <div
            v-for="result in liveSearchResults.slice(0, 10)"
            :key="result.id || result.PaperID || result.paperId"
            class="live-result-item"
            @mousedown="selectLiveResult(result)"
          >
            <div class="lri-title">{{ result.title || result.Title }}</div>
            <div v-if="result.authors" class="lri-meta">
              {{ result.authors.join(', ') }}
            </div>
          </div>
        </div>
      </div>

      <aside class="left-rail">
        <div class="year-card">
        <div class="year-row">
            <span>Years</span>
            <strong>{{ yearStart }}–{{ yearEnd }}</strong>
        </div>
          <!-- Dual handle (two inputs on same track) -->
          <div class="range-wrap">
            <input type="range" min="2000" max="2025" v-model.number="yearStart" @input="onYearInput" />
            <input type="range" min="2000" max="2025" v-model.number="yearEnd"   @input="onYearInput" />
          </div>
        </div>
      </aside>

      <!-- Chart visible on first load (HOME CHART) -->
      <section class="home-chart">
        <DeckGlChart
          ref="chartRef"
          :isSearchActive="false"
          :data="chartData"
          :loading="loading"
          :year-start="yearStart"
          :year-end="yearEnd"
          @zoom-change="handleZoomChange"
          @level-change="handleLevelChange"
        />
      </section>
    </div>

    <!-- Results View -->
    <div v-else class="results-view">
      <div class="results-header">
        <button class="back-button" @click="returnToSearch">
          ← Back to Search
        </button>
        <h2>Results for "{{ searchQuery }}"</h2>
        <h2>Number of papers for this search :"{{ searchPaperIds.length }}" </h2>
      </div>

      <!-- Split layout: 30% list / 70% chart -->
      <div class="results-layout"> 




  <aside class="results-list">
  <!-- slider header -->
  <div class="list-toolbar">
    <!-- <label class="toolbar-label">
      Highlight size
      <input
        type="range"
        min="2"
        max="12"
        step="1"
        v-model.number="ringWidth"
        class="toolbar-range"
      />
    </label> -->
  </div>

  <ul class="search-results">
    <li
      v-for="result in searchResults"
      :key="result.id || result.PaperID || result.paperId"
      class="result-item card-elev"
      @click="highlightResult(result)"  
      :class="{ selected: (selectedPaperId && (selectedPaperId === (result.id || result.PaperID || result.paperId))) }"
    >
      <h3 class="result-title">{{ result.title || result.Title }}</h3>
      <div class="result-row">
        <span v-if="result.authors" class="result-meta">
          Authors: {{ result.authors.join(', ') }}
        </span>
        <span v-if="result.year" class="result-meta">Year: {{ result.year }}</span>
      </div>
      <p v-if="result.abstract" class="result-abstract">
        {{ result.abstract.substring(0, 220) }}<span v-if="result.abstract.length > 220">…</span>
      </p>
    </li>
  </ul>
</aside>



        <section class="results-chart">
          <DeckGlChart
            ref="chartRef"
            :isSearchActive="true"
            :paperIds="searchPaperIds"
            :data="chartData"
            :loading="loading"
            :year-start="yearStart"
            :year-end="yearEnd"

            :selectedPaperId="selectedPaperId"    
            :ring-width="ringWidth"                
            :ring-offset="ringOffset" 

            @zoom-change="handleZoomChange"
            @level-change="handleLevelChange"

          />
        </section>
      </div>
    </div>

    <div v-if="isLoading" class="loading-overlay">
      <div class="loading-spinner"></div>
      <p>Searching...</p>
    </div>
    <div v-if="error" class="error-message">{{ error }}</div>
  </div>
</template>

<script>
import { ref, onMounted } from 'vue';
import DeckGlChart from './components/DeckGlChart.vue';

export default {
  name: 'App',
  components: { DeckGlChart },

  data() {
    return {
      searchQuery: "",
      searchResults: [],
      liveSearchResults: [],
      showResultsOnly: false,
      showLiveResults: false,
      isLoading: false,
      error: null,
      liveSearchTimeout: null,
      lastLiveQuery: '',
      lastLiveAt: 0,

      // Guards + abort controllers
      liveAbortController: null,
      searchAbortController: null,
      searchInFlight: false,

      // IDs for search-activated chart
      searchPaperIds: [],

      // allow existing props bindings
      // chartData: [],
      loading: false,
      yearStart: 2000,
      yearEnd: 2025,
      showIntro: true,   // ← start with the floating screen visible

      selectedPaperId: null,   // <— clicked result to highlight on chart
      ringWidth: 4,            // <— ring stroke thickness (px)
      ringOffset: 8            // <— ring radius offset from point (px)
    }
  },

  methods: {
    highlightResult(result) {
    const id =
      result.id ??
      result.paperId ??
      result.PAPER_ID ??
      result.PaperID ??
      null;

    if (!id) return;

    this.selectedPaperId = id;

    // Ask the chart to gently center on that paper if it’s rendered
    this.$refs.chartRef?.focusPaperById?.(id); // non-breaking; chart method added below
  },


    onIntroStart() {
      // Slide the intro up (transition handles the animation)
      this.showIntro = false;
    },
    triggerLiveSearch() {
      if (this.isLoading || this.searchInFlight || this.showResultsOnly) {
        clearTimeout(this.liveSearchTimeout);
        return;
      }
      const q = this.searchQuery.trim();
      if (q.length < 3) {
        clearTimeout(this.liveSearchTimeout);
        this.liveAbortController?.abort?.();
        this.liveAbortController = null;
        this.liveSearchResults = [];
        return;
      }
      clearTimeout(this.liveSearchTimeout);
      this.liveSearchTimeout = setTimeout(this.fetchLiveResults, 300);
    },

    async fetchLiveResults() {
      const q = this.searchQuery.trim();
      if (this.isLoading || this.searchInFlight || this.showResultsOnly || q.length < 3) return;

      const now = Date.now();
      if (this.lastLiveQuery === q && now - this.lastLiveAt < 500) return;
      this.lastLiveQuery = q;
      this.lastLiveAt = now;

      try {
        this.liveAbortController?.abort?.();
        this.liveAbortController = new AbortController();

        const response = await fetch('http://127.0.0.1:5000/api/search', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          signal: this.liveAbortController.signal,
          body: JSON.stringify({
            searchMode: 'K',
            keyword: q,
            submit: true,
            limit: 10
          })
        });

        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        this.liveSearchResults = (data.results || data).slice(0, 10);
      } catch (error) {
        if (error.name !== 'AbortError') {
          console.error('Live search error:', error);
          this.liveSearchResults = [];
        }
      }
    },

    selectLiveResult(result) {
      this.searchQuery = result.title || result.Title;
      this.$refs.searchInput?.focus?.();
      this.onSearch();
    },

    hideLiveResults() {
      setTimeout(() => { this.showLiveResults = false; }, 200);
    },

    async onSearch() {
      const query = this.searchQuery.trim();
      if (!query) {
        this.searchResults = [];
        return;
      }

      clearTimeout(this.liveSearchTimeout);
      this.liveSearchTimeout = null;
      this.liveAbortController?.abort?.();
      this.liveAbortController = null;

      if (this.searchInFlight) return;
      this.searchInFlight = true;

      this.searchAbortController?.abort?.();
      this.searchAbortController = new AbortController();

      this.isLoading = true;
      this.error = null;

      try {
        const response = await fetch('http://127.0.0.1:5000/api/search', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          signal: this.searchAbortController.signal,
          body: JSON.stringify({
            searchMode: "K",
            keyword: query,
            submit: true
          })
        });

        if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);

        const data = await response.json();
        this.searchResults = data.results || data;

        // Extract IDs for the search-activated chart
        this.searchPaperIds = (this.searchResults || [])
          .map(r => r.id ?? r.paperId ?? r.PAPER_ID ?? r.PaperID)
          .filter(Boolean);

        this.showResultsOnly = true;
      } catch (error) {
        if (error.name !== 'AbortError') {
          console.error('Search error:', error);
          this.error = "Failed to fetch results. Please try again later.";
          this.searchResults = [];
        }
      } finally {
        this.isLoading = false;
        this.searchInFlight = false;
      }
    },

    returnToSearch() {
      this.showResultsOnly = false;
      this.searchResults = [];
      this.searchQuery = "";
      this.showLiveResults = false;
      this.searchPaperIds = [];
    },

    // placeholders to match bindings
    handleZoomChange() {},
    handleLevelChange() {}
  },

  setup() {
    const chartRef = ref(null);
    const currentLevel = ref(0);
    const pointCount = ref(0);
    const zoomScale = ref(1);
    
    // keep signature; mark params used to satisfy ESLint if called elsewhere
    const loadDataForLevel = async (level, bbox = null, clusterIds = []) => {
      void bbox; void clusterIds;
      currentLevel.value = level;
    };

    onMounted(() => {
      loadDataForLevel(0);
    });

    return {
      chartRef,
      // chartData,
      // loading,
      currentLevel,
      pointCount,
      zoomScale,
      // DO NOT return handleZoomChange/handleLevelChange here to avoid dupe keys with methods
      loadDataForLevel
    };
  },

  beforeUnmount() {
    clearTimeout(this.liveSearchTimeout);
    this.liveAbortController?.abort?.();
    this.searchAbortController?.abort?.();
  },
};
</script>

<style>
/* 🌌 Deep navy gradient background */
html, body, #app {
  margin: 0;
  padding: 0;
  height: 100%;
  background: radial-gradient(1000px 600px at 20% 0%, #0b1220 0%, #0a1422 40%, #0a111a 100%) fixed;
  font-family: 'Inter', 'SF Pro Display', -apple-system, BlinkMacSystemFont, sans-serif;
  color: #e6edf3;
}
/* ===== Intro overlay ===== */
.intro-overlay{
  position: fixed;
  inset: 0;
  z-index: 9999;
  display: grid;
  place-items: center;
  /* dark, glossy backdrop that fits your theme */
  background: radial-gradient(1200px 800px at 20% 0%, #0b1220 0%, #0a1422 45%, #0a111a 100%);
  overflow: hidden;
}

.intro-card{
  text-align: center;
  padding: 32px 28px;
  border-radius: 18px;
  width: min(680px, 92vw);
  background: rgba(16, 22, 33, 0.72);
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
  border: 1px solid rgba(255,255,255,0.08);
  box-shadow: 0 20px 60px rgba(0,0,0,0.45), inset 0 1px 0 rgba(255,255,255,0.05);
}

.intro-eyebrow{
  letter-spacing: .2em;
  text-transform: uppercase;
  color: #9db4ff;
  font-weight: 700;
  margin-bottom: 10px;
}

.intro-h1{
  margin: 0 0 22px 0;
  font-size: clamp(28px, 5vw, 44px);
  line-height: 1.1;
  color: #eaf2ff;
  font-weight: 800;
}

.intro-btn{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 180px;
  height: 48px;
  padding: 0 20px;
  border-radius: 14px;
  border: 1px solid rgba(0, 195, 255, 0.35);
  background: linear-gradient(90deg, #0b64ff 0%, #00b7ff 100%);
  color: #fff;
  font-weight: 700;
  letter-spacing: .3px;
  cursor: pointer;
  transition: transform .12s ease, box-shadow .18s ease, border-color .2s ease;
}
.intro-btn:hover{
  transform: translateY(-1px);
  box-shadow: 0 14px 30px rgba(0, 183, 255, 0.28);
}

/* ===== Slide-up transition ===== */
.intro-slide-enter-active,
.intro-slide-leave-active{
  transition: transform .6s cubic-bezier(.2,.8,.2,1);
  will-change: transform;
}

.intro-slide-enter-from,
.intro-slide-leave-to{
  transform: translateY(0);
}

/* When leaving (after clicking), slide the whole overlay up */
.intro-slide-leave-to{
  transform: translateY(-100%);
}




.chart-wrap { position: relative; width:100%; height:100%; }
 .deck-host  { position:absolute; inset:0 0 0 280px; } /* leave room for left rail */
 .left-rail  { position:absolute; left:0; top:0; bottom:0; width:280px; padding:16px; }
 .year-card  { background:#111826; border:1px solid #243146; border-radius:14px; padding:12px; }
 .year-row   { display:flex; justify-content:space-between; color:#cbd5e1; margin-bottom:8px; }
 .range-wrap { position:relative; display:flex; gap:8px; }
 .range-wrap input[type="range"] { width:100%; }
* { margin: 0; padding: 0; box-sizing: border-box; }

:root{
  --bg-dark:#0c1321;
  --panel:rgba(10, 15, 27, 0.85);
  --panel-border:rgba(255,255,255,.08);
  --panel-soft:rgba(255,255,255,.04);
  --text:#e6ebff;
  --muted:#a9b7d9;
  --brand:#3b82f6;
  --brand-600:#2f6ee9;
  --ring:rgba(59,130,246,.5);
}

#app {
  font-family: Avenir, Helvetica, Arial, sans-serif;
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background: var(--bg-dark);
  color: var(--text);
}

/* keep the search header on top of everything (including the chart sidebar) */
.search-section{
  position: sticky;         /* stays pinned under the title */
  top: 0;
  z-index: 4000;            /* higher than the sidebar's 1500 */
}

/* live suggestions panel sits above the sticky section too */
.live-results{
  z-index: 4500;            /* ensure it always overlays the sidebar */
  max-width: min(500px, calc(100% - 2rem));
}

/* optional: on very small widths, let it use the full width */
@media (max-width: 900px){
  .live-results{
    left: 1rem;             /* stop centering when screen is tiny */
    right: 1rem;
    transform: none;
    width: auto;
  }
}

/* ===== Home / search ===== */
.main-view { display:flex; flex-direction:column; min-height:100vh; }
.app-title { text-align:center; margin: 28px 0 10px; font-weight:700; letter-spacing:2px; color:#dce6ff; }

.search-section { position:relative; padding: 8px 16px 0; z-index: 10; }
.search-container { display:flex; max-width:500px; margin:0 auto; gap:20px; }

/* modern search styles */
.search-elev{ background:#fff; border-radius:16px; padding:2px; box-shadow:0 4px 12px rgba(0,0,0,.15); }
.search-bar.modern{
  flex:1; padding:2px 2px; font-size:16px; border-radius:14px; border:2px solid transparent; outline:none;
  transition: box-shadow .2s ease, border-color .2s ease;
}
.search-bar.modern:focus{ border-color:var(--brand); box-shadow:0 0 0 4px var(--ring); }
.search-button.modern{
  min-width:56px; height:52px; padding:0 16px; border-radius:14px; border:0; background:var(--brand); color:#fff; font-size:20px;
  transition: transform .06s ease;
}
.search-button.modern:hover{ background:var(--brand-600); }
.search-button.modern:active{ transform: translateY(1px) scale(.99); }
.search-button.modern:disabled{ opacity:.7; cursor:not-allowed; }

/* live suggestions dropdown */
.live-results{
  position:absolute; left:50%; transform:translateX(-50%);
  width:min(900px, calc(100% - 2rem)); margin-top:10px;
  backdrop-filter: blur(8px);
  background: rgba(255,255,255,.96);
  border-radius:14px; border:1px solid rgba(0,0,0,.06);
  box-shadow: 0 18px 40px rgba(0,0,0,.18);
  overflow:hidden; max-height:360px; overflow-y:auto;
}
.live-result-item{ padding:14px 16px; cursor:pointer; display:grid; gap:4px; transition: background .15s ease; }
.live-result-item:hover{ background: rgba(0,0,0,.04); }
.lri-title{ font-weight:700; color:#202635; letter-spacing:.2px; line-height:1.3; }
.lri-meta{ font-size:12px; color:#5a6a86; }

/* chart block on home — give it REAL height */
.home-chart{
  height: 72vh;           /* ensures DeckGL gets space */
  min-height: 420px;
  margin: 14px 16px 18px;
  position: relative;
  z-index: 1;
}
.home-chart > *{
  position: absolute;
  inset: 0;
}

/* ===== Results view ===== */
.results-view{ display:flex; flex-direction:column; height:100vh; overflow:hidden; }
.results-header{
  padding:14px 18px; display:flex; align-items:center; gap:16px;
  background: linear-gradient(180deg, rgba(37,45,69,.25), rgba(17,21,33,.35));
  border-bottom:1px solid rgba(255,255,255,.06);
}
.results-header h2{ margin:0; font-weight:800; letter-spacing:.3px; color:var(--text); }

/* split layout */
.results-layout{
  flex:1; display:flex; min-height:0;
}
.results-list{
  width: 30%; min-width: 280px; max-width: 520px;
  border-right:1px solid rgba(255,255,255,.08);
  padding: 12px 14px;
  overflow-y:auto;
}
.results-chart{
  flex:1; position: relative; min-height: 0;
}
.results-chart > *{
  position:absolute; inset:0;
}

/* results list items */
.search-results{ list-style:none; padding:0; margin:0; }
.card-elev{ box-shadow: 0 10px 24px rgba(0,0,0,.14); }
.result-item{
  background: rgba(255,255,255,.06);
  border: 1px solid rgba(255,255,255,.10);
  border-radius:14px; padding:16px; margin-bottom:14px;
  transition: transform .12s ease;
}
.result-item:hover{ transform: translateY(-2px); }
.result-title{ margin:0 0 6px 0; color:var(--text); letter-spacing:.2px; }
.result-row{ display:flex; flex-wrap:wrap; gap:10px 16px; margin-bottom:6px; }
.result-meta{ font-size:13px; color:var(--muted); }
.result-abstract{ color:#d9e1ff; opacity:.9; line-height:1.55; font-size:14px; }

/* back button */
.back-button{
  background:none; border:1px solid rgba(255,255,255,.12); color:#9ab5ff;
  font-size:14px; cursor:pointer; padding:8px 12px; border-radius:10px;
  transition: background-color .2s, border-color .2s;
}
.back-button:hover{ background-color: rgba(255,255,255,.06); border-color: rgba(255,255,255,.18); }

/* Loading and Error States */
.loading-overlay {
  position: fixed; top: 0; left: 0; right: 0; bottom: 0;
  background: rgba(255, 255, 255, 0.8);
  display: flex; flex-direction: column; align-items: center; justify-content: center; z-index: 1000;
}
.loading-spinner {
  padding: 20px; background: white; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1);
}
.error-message {
  position: fixed; bottom: 20px; left: 50%; transform: translateX(-50%);
  background: #ffebee; color: #c62828; padding: 15px 25px; border-radius: 8px;
  box-shadow: 0 2px 10px rgba(0,0,0,0.1); z-index: 1000;
}
</style>
