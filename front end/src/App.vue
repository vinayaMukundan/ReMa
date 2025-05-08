<template>
  <div id="app">
    <!-- Main Search View -->
    <div v-if="!showResultsOnly" class="main-view">
      <h1 class="app-title">---Research Maps---</h1>
      
      <div class="search-section">
        <div class="search-container">
          <input
            v-model="searchQuery"
            @input="triggerLiveSearch"
            @keyup.enter="onSearch"
            @focus="showLiveResults = true"
            @blur="hideLiveResults"
            placeholder="Search research papers..."
            class="search-bar"
            ref="searchInput"
          />
          <button class="search-button" @click="onSearch">🔍</button>
        </div>

        <!-- Live Search Results (Max 10) -->
        <div v-if="showLiveResults && liveSearchResults.length > 0" class="live-results">
          <div 
            v-for="result in liveSearchResults.slice(0, 10)" 
            :key="result.id" 
            class="live-result-item"
            @mousedown="selectLiveResult(result)"
          >
            <h4>{{ result.title || result.Title }}</h4>
            <p v-if="result.authors" class="authors">{{ result.authors.join(', ') }}</p>
          </div>
        </div>

      </div>

      <div class="chart-section">
        <TopicModelingChart />
      </div>
    </div>

    <!-- Results View -->
    <div v-else class="results-view">
      <div class="results-header">
        <button class="back-button" @click="returnToSearch">
          ← Back to Search
        </button>
        <h2>Results for "{{ searchQuery }}"</h2>
      </div>

      <div class="results-container">
        <div class="results-scroll">
          <ul class="search-results">
            <li v-for="result in searchResults" :key="result.id" class="result-item">
              <h3>{{ result.title || result.Title }}</h3>
              <p v-if="result.authors" class="authors">Authors: {{ result.authors.join(', ') }}</p>
              <p v-if="result.year" class="year">Year: {{ result.year }}</p>
              <p v-if="result.abstract" class="abstract">
                {{ result.abstract.substring(0, 200) }}...
                <span v-if="result.abstract.length > 200" class="see-more">(see more)</span>
              </p>
            </li>
          </ul>
        </div>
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
import TopicModelingChart from './components/TopicModelingChart.vue';

export default {
  name: 'App',
  components: {
    TopicModelingChart
  },
  data() {
    return {
      searchQuery: "",
      searchResults: [],
      liveSearchResults: [],
      showResultsOnly: false,
      showLiveResults: false,
      isLoading: false,
      error: null,
      liveSearchTimeout: null
    }
  },
  methods: {

    triggerLiveSearch() {
      // Clear previous timeout
      clearTimeout(this.liveSearchTimeout);
      
      // Only search if query has at least 1 character
      if (this.searchQuery.trim().length > 0) {
        // Very fast debounce (150ms) for quick response
        this.liveSearchTimeout = setTimeout(this.fetchLiveResults, 150);
      } else {
        this.liveSearchResults = [];
      }
    },
    async fetchLiveResults() {
      try {
        const response = await fetch('http://127.0.0.1:5000/api/search', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            searchMode: "K",
            keyword: this.searchQuery,
            submit: true,
            limit: 10 // Explicitly limit to 10 results
          })
        });

        if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
        
        const data = await response.json();
        // Ensure we only take first 10 results (double safety)
        this.liveSearchResults = (data.results || data).slice(0, 10);
      } catch (error) {
        console.error('Live search error:', error);
        this.liveSearchResults = [];
      }
    },
    selectLiveResult(result) {
      this.searchQuery = result.title || result.Title;
      this.$refs.searchInput.focus(); // Keep focus on input
      this.onSearch(); // Immediately perform full search
    },
    hideLiveResults() {
      // Small delay to allow click events to register
      setTimeout(() => {
        this.showLiveResults = false;
      }, 200);
    },
    async onSearch() {
      const query = this.searchQuery.trim();
      
      if (!query) {
        this.searchResults = [];
        return;
      }

      this.isLoading = true;
      this.error = null;

      try {
        const response = await fetch('http://127.0.0.1:5000/api/search', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            searchMode: "K",
            keyword: query,
            submit: true
          })
        });

        if (!response.ok) {
          throw new Error(`HTTP error! status: ${response.status}`);
        }

        const data = await response.json();
        this.searchResults = data.results || data;
        this.showResultsOnly = true;
      } catch (error) {
        console.error('Search error:', error);
        this.error = "Failed to fetch results. Please try again later.";
        this.searchResults = [];
      } finally {
        this.isLoading = false;
      }
    },
    returnToSearch() {
      this.showResultsOnly = false;
      this.searchResults = [];
      this.searchQuery = "";
    }
  }
};
</script>

<style scoped>
#app {
  font-family: Avenir, Helvetica, Arial, sans-serif;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

.main-view h1 {
  text-align: center;
  margin-top: 40px;
  margin-bottom: 30px;
  font-weight: 700;
  letter-spacing: 2px;
  color: #2c3e50;
}


/* Main Search View Styles */
.main-view {
  display: flex;
  flex-direction: column;
  height: 100vh;
  overflow: hidden;
}


/*mmain live serch styles*/
/* Add these new styles */
/* .live-results {
  max-width: 700px;
  margin: 2px auto 0;
  background: white;
  border-radius: 0 0 var(--border-radius) var(--border-radius);
  box-shadow: var(--box-shadow);
  padding: 8px 0;
  position: absolute;
  width: calc(100% - 2rem);
  z-index: 100;
} */

.live-results {
  max-width: 700px;
  margin: 2px auto 0; /* This already centers horizontally */
  background: white;
  border-radius: 0 0 var(--border-radius) var(--border-radius);
  box-shadow: var(--box-shadow);
  padding: 8px 0;
  position: absolute;
  width: calc(100% - 2rem);
  z-index: 100;
  left: 50%; /* Add these two lines for perfect centering */
  transform: translateX(-50%); /* This accounts for the element's own width */
}
.live-result-item {
  padding: 10px 16px;
  cursor: pointer;
  transition: background-color 0.2s;
}
.live-result-item:hover {
  background-color: #f8f9fa;
}

.live-result-item h4 {
  margin: 0 0 4px 0;
  font-size: 15px;
  color: var(--dark-color);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.live-result-item .authors {
  margin: 0;
  font-size: 13px;
  color: var(--gray-color);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.search-section {
  position: relative;
}

.search-section {
  padding: 20px;
  background: #f8f9fa;
  border-bottom: 1px solid #e0e0e0;
}

.chart-section {
  flex: 1;
  overflow: hidden;
  padding: 20px;
}

/* Results View Styles */
.results-view {
  display: flex;
  flex-direction: column;
  height: 100vh;
  overflow: hidden;
}

.results-header {
  padding: 20px;
  background: #f8f9fa;
  border-bottom: 1px solid #e0e0e0;
  display: flex;
  align-items: center;
  gap: 20px;
}

.results-container {
  flex: 1;
  overflow: hidden;
  padding: 0 20px;
}

.results-scroll {
  height: 100%;
  overflow-y: auto;
  padding: 10px 0;
}

/* Common Elements */
.search-container {
  display: flex;
  max-width: 700px;
  margin: 0 auto;
  gap: 10px;
}

.search-bar {
  flex: 1;
  padding: 12px 15px;
  font-size: 16px;
  border-radius: 8px;
  border: 1px solid #ccc;
  transition: border 0.3s;
}

.search-bar:focus {
  border-color: #007BFF;
  outline: none;
}

.search-button {
  background-color: #007BFF;
  color: white;
  border: none;
  padding: 12px 20px;
  font-size: 16px;
  border-radius: 8px;
  cursor: pointer;
  transition: background-color 0.3s ease;
}

.search-button:hover {
  background-color: #0056b3;
}

.back-button {
  background: none;
  border: none;
  color: #007BFF;
  font-size: 16px;
  cursor: pointer;
  padding: 8px 12px;
  border-radius: 4px;
  transition: background-color 0.2s;
}

.back-button:hover {
  background-color: #f0f7ff;
}

.search-results {
  list-style: none;
  padding: 0;
  max-width: 900px;
  margin: 0 auto;
}

.result-item {
  background: white;
  border-radius: 8px;
  padding: 20px;
  margin-bottom: 20px;
  box-shadow: 0 2px 10px rgba(0,0,0,0.1);
  transition: transform 0.2s;
}

.result-item:hover {
  transform: translateY(-2px);
}

.result-item h3 {
  margin-top: 0;
  color: #2c3e50;
  margin-bottom: 8px;
}

.authors, .year {
  color: #555;
  margin: 5px 0;
  font-size: 14px;
}

.abstract {
  color: #555;
  line-height: 1.5;
  margin-top: 10px;
  font-size: 14px;
}

.see-more {
  color: #007BFF;
  cursor: pointer;
}

/* Loading and Error States */
.loading-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(255,255,255,0.8);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  z-index: 1000;
}

.loading-spinner {
  border: 4px solid #f3f3f3;
  border-top: 4px solid #007BFF;
  border-radius: 50%;
  width: 40px;
  height: 40px;
  animation: spin 1s linear infinite;
  margin-bottom: 15px;
}

@keyframes spin {
  0% { transform: rotate(0deg); }
  100% { transform: rotate(360deg); }
}

.error-message {
  position: fixed;
  bottom: 20px;
  left: 50%;
  transform: translateX(-50%);
  background: #ffebee;
  color: #c62828;
  padding: 15px 25px;
  border-radius: 8px;
  box-shadow: 0 2px 10px rgba(0,0,0,0.1);
  z-index: 1000;
}
</style>