<template>
  <!-- App Root -->
  <div id="app">

    <!-- <RemaLogo v-if="!showResultsOnly && !showAboutPage" /> -->



    <!-- Splash (moved to component) -->
    <SplashCard
      :visible="showSplash"
      @update:visible="val => (showSplash = val)"
      :dontShowAgain="dontShowAgain"
      @update:dontShowAgain="val => (dontShowAgain = val)"
      :splash="splash"
      :loading="splashLoading"
      :error="splashError"
      @retry="fetchSplash"
      @close="closeSplash"
    />

    <!-- About Overlay (kept here; uses same fade/lift names if you have global CSS elsewhere) -->
    <transition name="fade">
      <div v-if="showAbout" class="splash-overlay" aria-modal="true" role="dialog">
        <div class="splash-backdrop"></div>

        <transition name="lift">
          <div v-show="showAbout" class="splash-card">
            <button class="splash-close" @click="closeAbout" aria-label="Close">✕</button>

            <header class="splash-header">
              <div class="splash-eyebrow">ReMa</div>
              <h1 class="splash-title">About</h1>
              <p class="splash-subtitle">
                This is a website to showcase research papers. It is created by
                <strong>Vinaya Mukundan</strong>, <strong>Rohan Cheriyan</strong>, and <strong>Vinayak Biju</strong>.
              </p>
            </header>

            <footer class="splash-footer">
              <span></span>
              <button class="btn big primary" @click="closeAbout">Close</button>
            </footer>
          </div>
        </transition>
      </div>
    </transition>

    <!-- Main Search View (HOME) -->
    <div v-if="!showResultsOnly && !showAboutPage" class="main-view">

      <!-- Search bar + live suggestions -->
      <div class="search-section">

        <RemaLogo/>

        <div class="search-container search-elev">
          <input
            v-model="searchQuery"
            @input="triggerLiveSearch"
            @keyup.enter.prevent.stop="onSearch"
            @focus="showLiveResults = true"
            @blur="hideLiveResults"
            placeholder="Search"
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

      <!-- Chart visible on first load (HOME CHART) -->
      <section class="home-chart">
        <DeckGlChart
          ref="chartRef"
          @isolate-mode-change="handleIsolateChange"
          :isSearchActive="false"
          :loading="loading"
          :year-start="yearStart"
          :year-end="yearEnd"
        />
      </section>

      <!-- Floating Action Buttons (bottom-left) -->
      <div
        class="fab-stack"
        style="
          position: fixed;
          left: 20px;
          bottom: 20px;
          display: grid;
          gap: 12px;
          z-index: 1800;
        "
        aria-label="Quick actions"
      >
        <!-- 1) Years slider -->
        <button
          v-if="!isIsolateMode"
          class="fab"
          title="Years filter"
          @click="toggleYearPanel"
          style="
            width: 56px; height: 56px; border-radius: 50%;
            display: grid; place-items: center;
            background: linear-gradient(rgb(14 165 233 / 0%), rgb(37 99 235 / 52%));
            color: #fff; border: 1px solid rgba(255,255,255,0.18);
            box-shadow: 0 10px 24px rgba(2,8,23,.45), inset 0 1px 0 rgba(255,255,255,.25);
            cursor: pointer;
          "
          aria-label="Open years slider"
        >
          🎚️
        </button>

        <!-- 2) Trend chart -->
        <button
          class="fab"
          title="Publication trend chart"
          @click="openTrendChart"
          style="
            width: 56px; height: 56px; border-radius: 50%;
            display: grid; place-items: center;
            background: linear-gradient(rgb(34 197 94 / 0%), rgb(22 163 74 / 60%));
            color: #fff; border: 1px solid rgba(255,255,255,0.18);
            box-shadow: 0 10px 24px rgba(2,8,23,.45), inset 0 1px 0 rgba(255,255,255,.25);
            cursor: pointer;
          "
          aria-label="Open publication trend chart"
        >
          📈
        </button>

        <!-- 3) About (open as separate page) -->
        <button
          class="fab"
          title="About ReMa"
          @click="openAboutPage"
          style="
            width: 56px; height: 56px; border-radius: 50%;
            display: grid; place-items: center;
            background: linear-gradient(rgb(167 139 250 / 0%), rgb(124 58 237 / 56%));
            color: #fff; border: 1px solid rgba(255,255,255,0.18);
            box-shadow: 0 10px 24px rgba(2,8,23,.45), inset 0 1px 0 rgba(255,255,255,.25);
            cursor: pointer;
          "
          aria-label="Open about page"
        >
          ℹ️
        </button>
      </div>

      <!-- Year range popup panel -->
      <transition name="fade">
        <div
          v-if="showYearPanel"
          class="year-card"
          style="position: fixed; left: 20px; bottom: 100px;"
          ref="yearCard"
          id="year-card"
        >
          <div class="year-row">
            <span>Years</span>
            <strong>{{ yearStart }}–{{ yearEnd }}</strong>
          </div>
          <div class="range-wrap">
            <input
              type="range"
              min="2015"
              max="2025"
              v-model.number="yearStart"
              @input="onYearInput"
            />
            <input
              type="range"
              min="2015"
              max="2025"
              v-model.number="yearEnd"
              @input="onYearInput"
            />
          </div>
          <div style="display:flex; gap:8px; margin-top:10px;">
            <button class="btn" @click="resetYears">Reset</button>
            <button class="btn primary" @click="toggleYearPanel">Done</button>
          </div>
        </div>
      </transition>
    </div>

    <!-- Results View -->
    <div v-else-if="showResultsOnly" class="results-view">
      <div class="results-header">
        <button class="back-button" @click="returnToSearch">
          Back to Search
        </button>
        <h2>Found "{{ searchPaperIds.length }}" papers for "{{ searchQuery }}" </h2>
      </div>

      <div class="results-layout">
        <!-- Results list -->
        <aside class="results-list">
          <div class="list-toolbar"></div>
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

        <!-- Results chart -->
        <section class="results-chart">
          <DeckGlChart
            ref="chartRef"
            :isSearchActive="true"
            :paperIds="searchPaperIds"
            :loading="loading"
            :year-start="yearStart"
            :year-end="yearEnd"
            :selectedPaperId="selectedPaperId"
            :ring-width="ringWidth"
            :ring-offset="ringOffset"
          />
        </section>
      </div>
    </div>

    <!-- About Page -->
    <div v-else class="about-view">
      <header class="about-header">
        <button class="back-button" @click="goHome">Back</button>
        <h2>About</h2>
      </header>
      
      <main class="about-main">
    <header>
      <h1><strong>ReMa</strong> (Research Maps)</h1>
      <p>
        <strong>ReMa</strong> is a scalable and interactive system designed to support semantic exploration of scientific research through clustering-based visualization. It enables users to navigate large collections of academic publications as a spatial map, where each paper is represented as a data point organized by semantic similarity.
      </p>
    </header>

    <section id="repository">
      <h2>Project Repository</h2>
      <p>
        Explore the source code and documentation on GitHub:
        <a href="https://github.com/Vinayak-biju/ResearchMap" target="_blank" rel="noopener noreferrer">
          github.com/Vinayak-biju/ResearchMap
        </a>
      </p>
    </section>

    <section id="team">
      <h2>Project Team</h2>
      <h3>M.Sc. Data Science — Practical Project, 2024/25</h3>
      <ul>
        <li>
          <strong>Vinaya Mukundan</strong> — <strong>Frontend Design, Development &amp; Visualization, Quality Control</strong>
        </li>
        <li>
          <strong>Rohan Jojy Cherian</strong> — <strong>Backend Engineering, Database Optimization, Product Management</strong>
        </li>
        <li>
          <strong>Vinayak Biju</strong> — <strong>Clustering Pipeline, Model Evaluation, DevOps</strong>
        </li>
      </ul>
    </section>

    <section id="supervisors">
      <h2>Supervisors</h2>
      <ul>
        <li><strong>Prof. Dr. Christin Seifert</strong></li>
        <li><strong>Pius Kern</strong> — <strong>University of Marburg</strong></li>
      </ul>
    </section>
  </main>








    </div>

    <!-- Global loading + error banners -->
    <div v-if="isLoading" class="loading-overlay">
      <div class="loading-spinner"></div>
      <p>Searching...</p>
    </div>

    <div v-if="error" class="error-message">{{ error }}</div>
  </div>
</template>

<script>
import { ref } from 'vue';
import DeckGlChart from './components/DeckGlChart.vue';
import SplashCard from './components/SplashCard.vue';
import trendChartUrl from '@/assets/publication_trend_chart.png';
import RemaLogo from '@/components/RemaLogo.vue';

const SPLASH_KEY = 'splashSeen';
localStorage.setItem('Isolate-Cluster-Papers', String(false));

export default {
  name: 'App',
  components: { DeckGlChart, SplashCard ,RemaLogo  },

  data() {
    return {
      isIsolateMode: false,

      showYearPanel: false,
      showAboutPage: false,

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

      // chart bindings
      loading: false,
      yearStart: 2015,
      yearEnd: 2025,

      selectedPaperId: null,
      ringWidth: 4,
      ringOffset: 8,

      // Splash state (now used by SplashCard)
      showSplash: false,
      splashLoading: false,
      splashError: null,
      splash: {
        totalPapers: null,
        totalClusters: null,
        yearRange: { min: null, max: null },
        avgPapersPerCluster: null,
        uniqueFosDomains: null
      },
      dontShowAgain: true,

      // About overlay flag used above
      showAbout: false
    };
  },

  methods: {
    toggleYearPanel() {
      this.showYearPanel = !this.showYearPanel;
    },
    handleIsolateChange(val) {
      this.isIsolateMode = !!val;
    },
    syncIsolateFlag() {
      this.isIsolateMode = localStorage.getItem('Isolate-Cluster-Papers') === 'true';
    },

    onYearInput() {
      if (this.yearStart > this.yearEnd) {
        const t = this.yearStart;
        this.yearStart = this.yearEnd;
        this.yearEnd = t;
      }
      this.$refs.chartRef?.updateYearRange?.(this.yearStart, this.yearEnd);
    },

    resetYears() {
      this.yearStart = 2015;
      this.yearEnd = 2025;
      this.$refs.chartRef?.updateYearRange?.(this.yearStart, this.yearEnd);
    },

    openAboutPage() {
      this.showAboutPage = true;
      this.showResultsOnly = false;
      this.showLiveResults = false;
    },

    closeAbout() {
      this.showAbout = false;
    },

    goHome() {
      this.showAboutPage = false;
      this.showResultsOnly = false;
    },

    returnToSearch() {
      this.showResultsOnly = false;
      this.searchResults = [];
      this.searchQuery = "";
      this.showLiveResults = false;
      this.searchPaperIds = [];
      this.showAboutPage = false;
    },

    openTrendChart() {
      if (typeof window !== 'undefined') {
        const win = window.open(trendChartUrl, '_blank', 'noopener');
        if (!win) {
          const a = document.createElement('a');
          a.href = trendChartUrl;
          a.target = '_blank';
          a.rel = 'noopener';
          document.body.appendChild(a);
          a.click();
          a.remove();
        }
      }
    },

    shouldShowSplash() {
      try {
        return !localStorage.getItem(SPLASH_KEY);
      } catch {
        return true;
      }
    },

    markSplashSeen() {
      try {
        if (this.dontShowAgain) localStorage.setItem(SPLASH_KEY, '1');
        else localStorage.removeItem(SPLASH_KEY);
      } catch { /* ignore */ }
    },

    closeSplash() {
      this.markSplashSeen();
      this.showSplash = false;
    },

    async fetchSplash() {
      this.splashLoading = true;
      this.splashError = null;
      try {
        const res = await fetch('http://127.0.0.1:5000/api/splash', { method: 'GET' });
        if (!res.ok) {
          const t = await res.text().catch(() => '');
          throw new Error(`HTTP ${res.status}${t ? ` – ${t}` : ''}`);
        }
        const json = await res.json();
        this.splash = {
          totalPapers: Number(json.totalPapers ?? 0),
          totalClusters: Number(json.totalClusters ?? 0),
          yearRange: { min: json.yearRange?.min ?? null, max: json.yearRange?.max ?? null },
          avgPapersPerCluster: Number(json.avgPapersPerCluster ?? 0),
          uniqueFosDomains: Number(json.uniqueFosDomains ?? 0)
        };
      } catch (err) {
        this.splashError = `Failed to load system stats. ${err?.message || ''}`.trim();
      } finally {
        this.splashLoading = false;
      }
    },

    highlightResult(result) {
      const paper_id = result.PaperID ?? null;
      if (!paper_id) return;

      this.selectedPaperId = paper_id;
      this.$refs.chartRef?.focusPaperById?.(paper_id);

      const chart = this.$refs.chartRef;
      if (chart?.showTooltipAt) {
        chart.openPaperSidebar(paper_id);
      }
    },

    triggerLiveSearch() {
      if (this.isLoading || this.searchInFlight || this.showResultsOnly) {
        clearTimeout(this.liveSearchTimeout);
        return;
      }
      const query = this.searchQuery.trim();
      if (query.length < 3) {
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
      const query = this.searchQuery.trim();
      if (this.isLoading || this.searchInFlight || this.showResultsOnly || query.length < 3) return;

      const now = Date.now();
      if (this.lastLiveQuery === query && now - this.lastLiveAt < 500) return;
      this.lastLiveQuery = query;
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
            keyword: query,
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
        this.searchResults = data.results || data || [];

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
  },

  async mounted() {
    // initialize from localStorage
    const val = localStorage.getItem('Isolate-Cluster-Papers');
    this.isIsolateMode = val === 'true';

    // keep it in sync even if updated from other components
    window.addEventListener('storage', this.syncIsolateFlag);

    if (this.shouldShowSplash()) {
      this.showSplash = true;
      await this.fetchSplash();
    }
  },

  setup() {
    const chartRef = ref(null);
    const currentLevel = ref(0);
    const pointCount = ref(0);
    const zoomScale = ref(1);

    return {
      chartRef,
      currentLevel,
      pointCount,
      zoomScale,
    };
  },

  beforeUnmount() {
    window.removeEventListener('storage', this.syncIsolateFlag);

    clearTimeout(this.liveSearchTimeout);
    this.liveAbortController?.abort?.();
    this.searchAbortController?.abort?.();
  }
};
</script>

<style>
/* Keep your existing global styles here.
   NOTE: All splash-specific styles were moved to SplashCard.vue (scoped). */

/* Example: about page styles (kept) */
.about-view {
  display: flex;
  flex-direction: column;
  height: 100vh;
  background: var(--bg-dark);
  color: var(--text);
}
.about-header {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 18px;
  border-bottom: 1px solid rgba(255,255,255,0.06);
  background: linear-gradient(180deg, rgba(37,45,69,0.25), rgba(17,21,33,0.35));
}
.about-header h2 { margin: 0; font-weight: 800; }
.about-main {
  max-width: 880px;
  margin: 24px auto;
  padding: 0 16px;
  line-height: 1.7;
  font-size: 18px;
}

/* Root/theme vars etc. */
* { margin: 0; padding: 0; box-sizing: border-box; }
:root {
  --bg-dark: #081328;
  --panel: rgba(10, 15, 27, 0.85);
  --panel-border: rgba(255, 255, 255, 0.08);
  --panel-soft: rgba(255, 255, 255, 0.04);
  --text: #e6ebff;
  --muted: #a9b7d9;
  --brand: #3b82f6;
  --brand-600: #2f6ee9;
  --ring: rgba(59, 130, 246, 0.5);
}
#app {
  font-family: Avenir, Helvetica, Arial, sans-serif;
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background: var(--bg-dark);
  color: var(--text);
}

/* search bar styling (kept) */
.search-container { display: flex; max-width: 500px; margin: 0 auto; gap: 20px; }
.search-section { 
  padding: 0px 2px 2px 2px; 
  display: grid;
  grid-template-columns: 1fr auto; /* first column grows, second fits content */
  align-items: center;
  gap: 10px;
}
.search-elev {
  position: fixed;               /* stays centered even when scrolling */
  top: 8%;
  left: 50%;
  transform: translate(-50%, -50%); /* perfect centering */
  
  background: #fff;
  border-radius: 16px;
  padding: 2px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);

  z-index: 2000; 
  width: 500px;
}
.search-bar.modern {
  flex: 1;
  padding: 2px 2px;
  font-size: 16px;
  border-radius: 14px;
  border: 2px solid transparent;
  outline: none;
  transition: box-shadow 0.2s ease, border-color 0.2s ease;
}
.search-bar.modern:focus { border-color: var(--brand); box-shadow: 0 0 0 0px var(--ring); }
.search-button.modern {
  min-width: 56px; height: 52px; padding: 0 16px; border-radius: 14px; border: 0;
  background: var(--brand); font-size: 20px; transition: transform 0.06s ease;
}
.search-button.modern:hover { background: var(--brand-600); }
.search-button.modern:active { transform: translateY(1px) scale(0.99); }
.search-button.modern:disabled { opacity: 0.7; cursor: not-allowed; }

/* live suggestions dropdown (kept) */
.live-results {
  position: absolute;
  left: 50%;
  top:11%;
  transform: translateX(-50%);
  margin-top: 10px;
  backdrop-filter: blur(8px);
  background: rgba(253, 253, 253, 0.96);
  border-radius: 14px;
  border: 1px solid rgba(0, 0, 0, 0.06);
  box-shadow: 0 18px 40px rgba(0, 0, 0, 0.18);
  max-height: 360px;
  overflow-y: auto;
  z-index: 4500;
  max-width: min(500px, calc(100% - 2rem));
  width:500px
}
.live-result-item { padding: 14px 16px; cursor: pointer; display: grid; gap: 4px; transition: background 0.15s ease; }
.live-result-item:hover { background: rgba(0, 0, 0, 0.04); }
.lri-title { font-weight: 700; color: #040302; letter-spacing: 0.2px; line-height: 1.3; }

/* chart block on home */
.home-chart { height: 72vh; min-height: 420px; margin: 14px 16px 18px; position: relative; z-index: 1; }
.home-chart > * { position: absolute; inset: 0; }

/* Results view (kept) */
.results-view { display: flex; flex-direction: column; height: 100vh; overflow: hidden; }
.results-header {
  padding: 14px 18px; display: flex; align-items: center; gap: 16px;
  background: linear-gradient(180deg, rgba(37, 45, 69, 0.25), rgba(17, 21, 33, 0.35));
  border-bottom: 1px solid rgba(255, 255, 255, 0.06);
}
.results-header h2 { margin: 0; font-weight: 800; letter-spacing: 0.3px; color: var(--text); }
.results-layout { flex: 1; display: flex; min-height: 0; }
.results-list {
  width: 30%; min-width: 280px; max-width: 520px;
  border-right: 1px solid rgba(255, 255, 255, 0.08);
  padding: 12px 14px; overflow-y: auto;
}
.results-chart { flex: 1; position: relative; min-height: 0; }
.results-chart > * { position: absolute; inset: 0; }

.search-results { list-style: none; padding: 0; margin: 0; }
.card-elev { box-shadow: 0 10px 24px rgba(0, 0, 0, 0.14); }
.result-item {
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 14px;
  padding: 16px; margin-bottom: 14px;
  transition: transform 0.25s ease, box-shadow 0.25s ease; transform-origin: center;
}
.result-item:hover {
  transform: scale(1.08); z-index: 1000;
  box-shadow: 0 10px 25px rgba(0, 0, 0, 0.25);
  background-color: var(--hover-bg, rgba(255, 255, 255, 0.06));
}
.result-title { margin: 0 0 6px 0; color: var(--text); letter-spacing: 0.2px; }
.result-meta { font-size: 13px; color: var(--muted); }
.result-abstract { color: #d9e1ff; opacity: 0.9; line-height: 1.55; font-size: 14px; }

/* Back button */
.back-button {
  padding: 14px 70px;
  border: 1px solid rgba(0, 195, 255, 0.35);
  background: linear-gradient(90deg, #0b64ff 0%, #00b7ff 100%);
  color: #eaf4ff;
  box-shadow: 0 10px 22px rgba(0, 153, 255, 0.22),
              inset 0 1px 0 rgba(255,255,255,0.25);
}
.back-button:hover:not(:disabled),
.back-button:focus-visible:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 16px 32px rgba(0, 183, 255, 0.28),
              0 0 0 3px rgba(0, 183, 255, 0.18);
  outline: none;
}
.back-button:active:not(:disabled) {
  transform: translateY(0);
  box-shadow: 0 8px 18px rgba(0, 153, 255, 0.22);
}

/* Loading + error banners */
.loading-overlay {
  position: fixed; inset: 0;
  background: rgba(255, 255, 255, 0.8);
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  z-index: 1000;
}
.loading-spinner {
  padding: 20px; background: white; border-radius: 8px;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.1);
}
.error-message {
  position: fixed; bottom: 20px; left: 50%; transform: translateX(-50%);
  background: #ffebee; color: #c62828; padding: 15px 25px; border-radius: 8px;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.1); z-index: 1000;
}

/* Year filter panel (kept) */
.year-card {
  position: fixed;
  bottom: 100px;
  left: 100px;
  background: #9fb1c900;
  border-radius: 14px;
  padding: 12px 100px;
  color: #e5e7eb;
  box-shadow: 0 6px 16px rgba(0, 0, 0, 0.4);
  z-index: 1200;
}
.year-row { display: flex; justify-content: space-between; color: #cbd5e1; margin-bottom: 8px; }
.range-wrap { position: relative; display: flex; gap: 8px; }
.range-wrap input[type="range"] { width: 100%; }
    
</style>