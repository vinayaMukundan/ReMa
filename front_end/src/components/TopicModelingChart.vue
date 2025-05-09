<!-- <template>
  <div class="main-container">
    <div v-if="showDetails" class="details-panel">
      <button class="close-btn" @click="closeDetails">×</button>
      <div v-if="loading" class="loading">Loading...</div>
      <div v-else class="paper-details">
        <h3>{{ this.paperDetails.Title }}</h3>
        <p><strong>Authors:</strong> {{ paperDetails.Authors }}</p>
        <p><strong>Abstract:</strong> {{ paperDetails.Abstract }}</p>
        <p><strong>Published:</strong> {{ paperDetails.PublishedDate }}</p>
        <p><strong>DOI:</strong> {{ paperDetails.DOI }}</p>
      </div>
    </div>
    <div ref="chartContainer" class="chart-container"></div>
    <ClusterNames :clusterColors="clusterColors" />
  </div>
</template> -->


<template>
  <div class="main-container">
    <div v-if="showDetails" class="details-panel" :class="{ 'v-if-active': showDetails }">
      <button class="close-btn" @click="closeDetails">×</button>
      <div v-if="loading" class="loading">
        <div class="loading-spinner"></div>
        <div>Loading paper details...</div>
      </div>
      <div v-else class="paper-details">
        <h3>{{ paperDetails.Title }}</h3>
        
        <div class="meta-grid">
          <span class="meta-label">Authors:</span>
          <span class="meta-value">{{ formatAuthors(paperDetails.Authors) }}</span>
          
          <span class="meta-label">Published:</span>
          <span class="meta-value">{{ formatDate(paperDetails.DateOfPublication) }}</span>
          
          <span class="meta-label">Venue:</span>
          <span class="meta-value">{{ formatVenue(paperDetails.Venue) }}</span>

          <span class="meta-label">CitationCount:</span>
          <span class="meta-value">{{ formatCitationCount(paperDetails.CitationCount) }}</span>
        </div>
        
        <div class="abstract-card">
          <h4>Abstract</h4>
          <p>{{ paperDetails.Abstract }}</p>
        </div>

        <button 
              v-if="paperDetails.URL" 
              class="action-btn details-btn"
              @click="openPaperUrl"
            >
              <i class="icon-external-link"></i> View Full Paper
        </button>
        
        <div class="action-buttons">

          <button 
              v-if="paperDetails.URL" 
              class="action-btn details-btn"
              @click="openPaperUrl"
            >
              <i class="icon-external-link"></i> View Full Paper
        </button>
          
        </div>
      </div>
    </div>
    <div ref="chartContainer" class="chart-container"></div>
    <ClusterNames :clusterColors="clusterColors" />
    
    <!-- Rest of your template -->
  </div>
</template>

<script>
import * as d3 from "d3";
import ClusterNames from "./ClusterNames.vue";

export default {
  name: "TopicModelingChart",
  components: {
    ClusterNames, // Register the component
  },
  data() {
    return {
      clusterColors: {}, // Store cluster colors here
      showDetails: false,
      paperDetails: {},
      loading: false,
    };
  },
  mounted() {
    this.loadDataAndDrawChart();
  },
  methods: {
    openPaperUrl() {
    if (this.paperDetails.URL) {
      window.open(this.paperDetails.URL, '_blank', 'noopener,noreferrer');
    } else {
      console.warn("No URL available for this paper");
    }
  },
    formatAuthors(authors) {
    return Array.isArray(authors) ? authors.join(', ') : authors;
  },
  formatDate(dateString) {
    return new Date(dateString).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'long',
      day: 'numeric'
    });
  },
  formatVenue(venue) {
  return Array.isArray(venue) ? venue.join(', ') : venue;
}
,
  formatCitationCount(count) {
  return typeof count === 'number' ? count : 'N/A';
  },
    async loadDataAndDrawChart() {
      try {

        const rawData = await d3.json("http://127.0.0.1:5000/api/coordinates");
        const xMin = Math.min(...rawData.map(d => d.XCoOrd));
        const xMax = Math.max(...rawData.map(d => d.XCoOrd));
        const yMin = Math.min(...rawData.map(d => d.YCoOrd));
        const yMax = Math.max(...rawData.map(d => d.YCoOrd));
        
        const data = rawData.map((item, index) => ({
          ...item,
          id: item.PaperID || index,
        }));

        // Generate cluster color mapping
        // console.log("RAW DATA :", rawData);
        const clusterMap = this.generateClusterColorMapping(data);

        // Assign colors to data points
        data.forEach(d => {
          d.color = clusterMap[d.ClusterID];
        });

        this.clusterColors = clusterMap; // Update reactive data

        this.drawScatterPlot(data, xMin, xMax, yMin, yMax);
      
      } catch (error) {
        console.error("Error loading data:", error);
      }
    },

    generateClusterColorMapping(data) {
      const uniqueClusters = [...new Set(data.map(d => d.GeneratedName))];
      const colorScale = d3.scaleOrdinal(d3.schemeCategory10).domain(uniqueClusters);
      
      const clusterMap = {};
      uniqueClusters.forEach(clusterName => {
        clusterMap[clusterName] = colorScale(clusterName);
      });
      
      return clusterMap;
    },

    async fetchPaperDetails(paperId) {

      // console.log("try to fetch paper id ")
      this.loading = true;
      this.showDetails = true;
      
      try {

        // Replace with your actual API endpoint
        const response = await fetch(`http://127.0.0.1:5000/api/paper-details?paperID=${paperId}`);
        if (!response.ok) throw new Error('Failed to fetch paper details');
        
        const data = await response.json();
        const array = Object.values(data);

        const rawArray = Array.from(array); // or [...array]
        this.paperDetails = rawArray[0];

       // Convert Authors array of objects to an array of strings
        if (this.paperDetails.Authors && Array.isArray(this.paperDetails.Authors)) {
            this.paperDetails.Authors = this.paperDetails.Authors.map(author => 
                JSON.stringify(author)
            );
        }

      
        // Optionally, convert the entire paperDetails to a string for logging
 const paperDetailsString = JSON.stringify(this.paperDetails, null, 2);
console.log("Stringified paperDetails:", paperDetailsString);
// console.log("this.paperDetails", paperDetailsString);

      } catch (error) {
        console.error("Error fetching paper details:", error);
        this.paperDetails = {
          Title: "Error loading details",
          Authors: "",
          Abstract: "Could not fetch paper details. Please try again.",
          PublishedDate: "",
          URL: "",
          Venu:"",
          CitationCount:""
        };
      } finally {
        this.loading = false;
      }
    },
    closeDetails() {
      this.showDetails = false;
      this.paperDetails = {};
    },
    
    drawScatterPlot(data, xMin, xMax, yMin, yMax) {
      const container = this.$refs.chartContainer;
      const width = 1000, height = 600;
      const margin = { top: 0, right: 0, bottom: 20, left: 20 };
      
      //remove the svg container
      d3.select(container).selectAll("svg").remove();
      
      const svg = d3.select(container).append("svg")
        .attr("width", width)
        .attr("height", height)
        .attr("transform", `translate(${margin.left}, ${margin.top})`);
      
      const xScale = d3.scaleLinear().domain([xMin, xMax]).range([0, width - margin.left - margin.right]);
      const yScale = d3.scaleLinear().domain([yMin, yMax]).range([height - margin.bottom - margin.top, 0]);
      
      const xAxis = svg.append("gx")
        .attr("transform", `translate(0, ${height - margin.bottom - margin.top})`)
        .call(d3.axisBottom(xScale));
      
      const yAxis = svg.append("gy")
        .call(d3.axisLeft(yScale));
      
      const clusterIds = [...new Set(data.map(d => d.ClusterID))];
      const colorScale = d3.scaleOrdinal(d3.schemeCategory10).domain(clusterIds);

      const scatter = svg.append("g");

       // Tooltip setup
       const tooltip = d3.select(container)
        .append("div")
        .style("position", "absolute")
        .style("visibility", "hidden")
        .style("background-color", "#FFFFC5")
        .style("border", "1px solid #ccc")
        .style("padding", "5px")
        .style("border-radius", "4px");
      
      const circles = svg.selectAll("circle")
        .data(data)
        .enter()
        .append("circle")
        .attr("class", (d) => `dot cluster-${d.ClusterID}`)
        .attr("cx", d => xScale(d.XCoOrd))
        .attr("cy", d => yScale(d.YCoOrd))
        .attr("r", 5)
        .attr("fill", d => colorScale(d.ClusterID))
        .attr("opacity", 0.7)

       // Variables to track highlighted cluster
      let highlightedCluster = null;

      // Variables to track Double clicked or not if doubl clicked,no need to zoom chart
      let doubleClick = false;

      // Double-click to highlight the cluster
      const highlightCluster = (event, d) => {
        event.stopPropagation();
        doubleClick = true;        
        const selectedCluster = d.ClusterID;

        if (highlightedCluster === selectedCluster) {
          // If the cluster is already highlighted, unhighlight it
          d3.selectAll(".dot")
            .transition()
            .duration(200)
            .style("fill", (d) => colorScale(d.ClusterID))
            .attr("r", 5)
            .attr("opacity", 0.7);
          highlightedCluster = null;
          doubleClick = false;
        } else {
          // Highlight the selected cluster
          d3.selectAll(".dot")
            .transition()
            .duration(200)
            .style("fill", "lightgrey")
            .attr("r", 3)
            .attr("opacity", 0.3);

          d3.selectAll(`.cluster-${selectedCluster}`)
            .transition()
            .duration(200)
            .style("fill", colorScale(selectedCluster))
            .attr("r", 7)
            .attr("opacity", 1);

          highlightedCluster = selectedCluster;
        }
      };

      // Modified click handler to show paper details
      const showPaperDetails = (event, d) => {
        // console.log("Inside show paper details",d.PaperID)
        // event.stopPropagation();
        this.fetchPaperDetails(d.PaperID);
      };

      // Add double-click event listener to circles
      circles.on("dblclick", highlightCluster);
      circles.on("click",showPaperDetails);

      // Add click event listener to SVG container (to reset everything)
      svg.on("click", () => {
        // Reset to default state (unhighlighted)
        if (highlightedCluster !== null) {
          d3.selectAll(".dot")
            .transition()
            .duration(200)
            .style("fill", (d) => colorScale(d.ClusterID))
            .attr("r", 5)
            .attr("opacity", 0.7);
          highlightedCluster = null;
        }
      });

      const brush = d3.brush()
        .extent([[0, 0], [width - margin.left - margin.right, height - margin.top - margin.bottom]])
        .on("end", brushed);
      
      scatter.append("g").attr("class", "brush").call(brush);

      let zoom = null;

      // Zoom behavior
      if(!doubleClick){
         zoom = d3.zoom()
        .scaleExtent([1, 10])
        .translateExtent([[0, 0], [width, height]])
        .extent([[0, 0], [width, height]])
        .on("zoom", zoomed);
        svg.call(zoom);
      }
      
      function brushed(event) {
        if (!event.selection) return;
        const [[x0, y0], [x1, y1]] = event.selection;
        const newXDomain = [xScale.invert(x0), xScale.invert(x1)];
        const newYDomain = [yScale.invert(y1), yScale.invert(y0)];
        xScale.domain(newXDomain);
        yScale.domain(newYDomain);
        updatePlot();
        scatter.select(".brush").call(brush.move, null);
      }

      function zoomed(event) {
        if (!doubleClick) {
          const newXScale = event.transform.rescaleX(xScale);
          const newYScale = event.transform.rescaleY(yScale);
          xScale.domain(newXScale.domain());
          yScale.domain(newYScale.domain());
          updatePlot();
        }
      }

      function updatePlot() {
        xAxis.call(d3.axisBottom(xScale));
        yAxis.call(d3.axisLeft(yScale));
        circles.attr("cx", d => xScale(d.XCoOrd)).attr("cy", d => yScale(d.YCoOrd));
      }

       // Tooltip display
       circles
        .on("mouseover", (event, d) => {
          tooltip.style("visibility", "visible")
            .text(`${d.Title}`)
            .style("left", `${event.pageX + 10}px`)
            .style("top", `${event.pageY - 10}px`);
        })
        .on("mousemove", (event) => {
          tooltip.style("left", `${event.pageX + 10}px`)
            .style("top", `${event.pageY - 10}px`);
        })
        .on("mouseout", () => tooltip.style("visibility", "hidden"));
    },
  },
};
</script>

<style scoped>
/* Modern Base Styles */
.main-container {
  display: flex;
  width: 100%;
  height: 100%;
  position: relative;
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
  --primary-color: #4361ee;
  --secondary-color: #3a0ca3;
  --accent-color: #f72585;
  --text-dark: #2b2d42;
  --text-medium: #4a4e69;
  --text-light: #8e9aaf;
  --bg-light: #f8f9fa;
  --card-shadow: 0 10px 30px -15px rgba(0,0,0,0.1);
}

/* Floating Details Panel with Glass Morphism */
.details-panel {
  position: fixed;
  left: 0;
  top: 0;
  width: 420px;
  height: 100vh;
  background: rgba(255, 255, 255, 0.95);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  box-shadow: var(--card-shadow);
  padding: 2.5rem;
  overflow-y: auto;
  z-index: 1000;
  border-right: 1px solid rgba(255,255,255,0.3);
  transform: translateX(-100%);
  transition: transform 0.4s cubic-bezier(0.16, 1, 0.3, 1), 
              box-shadow 0.3s ease;
  scrollbar-width: thin;
  scrollbar-color: var(--primary-color) var(--bg-light);
}

.details-panel::-webkit-scrollbar {
  width: 6px;
}

.details-panel::-webkit-scrollbar-thumb {
  background-color: var(--primary-color);
  border-radius: 3px;
}

.details-panel.v-if-active {
  transform: translateX(0);
}

/* Animated Close Button */
.close-btn {
  position: absolute;
  right: 1.5rem;
  top: 1.5rem;
  width: 2.5rem;
  height: 2.5rem;
  background: rgba(0,0,0,0.05);
  border: none;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  font-size: 1.2rem;
  color: var(--text-medium);
  transition: all 0.3s ease;
  z-index: 10;
}

.close-btn:hover {
  background: rgba(0,0,0,0.1);
  transform: rotate(90deg) scale(1.1);
  color: var(--accent-color);
}

/* Paper Content Styling */
.paper-details {
  animation: fadeIn 0.6s ease forwards;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(20px); }
  to { opacity: 1; transform: translateY(0); }
}

.paper-details h3 {
  font-size: 1.8rem;
  font-weight: 700;
  color: var(--text-dark);
  margin-bottom: 1.5rem;
  line-height: 1.4;
  position: relative;
  padding-bottom: 1rem;
}

.cluster-names-wrapper {
  position: absolute;
  right: 0;
  top: 0;
  height: 100%;
  display: flex;
  flex-direction: column;
  justify-content: flex-start;
  pointer-events: none; /* Allows clicks to pass through to the chart */
}
/* Ensure the ClusterNames component gets proper pointer events */
.cluster-names-wrapper >>> .cluster-names-container {
  pointer-events: auto;
}

.paper-details h3::after {
  content: '';
  position: absolute;
  bottom: 0;
  left: 0;
  width: 60px;
  height: 4px;
  background: linear-gradient(90deg, var(--primary-color), var(--accent-color));
  border-radius: 2px;
}

/* Metadata Grid */
.meta-grid {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: 0.8rem 1.2rem;
  margin-bottom: 2rem;
}

.meta-label {
  font-weight: 600;
  color: var(--primary-color);
  white-space: nowrap;
}

.meta-value {
  color: var(--text-medium);
  line-height: 1.5;
}

/* Abstract Card */
.abstract-card {
  background: white;
  padding: 1.5rem;
  border-radius: 12px;
  box-shadow: 0 5px 15px -5px rgba(0,0,0,0.05);
  margin: 2rem 0;
  border-left: 4px solid var(--primary-color);
  position: relative;
  overflow: hidden;
}

.abstract-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: linear-gradient(135deg, rgba(67,97,238,0.03) 0%, rgba(247,37,133,0.03) 100%);
  z-index: -1;
}

/* Action Buttons */
.action-buttons {
  display: flex;
  gap: 1rem;
  margin-top: 2rem;
  flex-wrap: wrap;
}

.action-btn {
  padding: 0.6rem 1.2rem;
  border-radius: 8px;
  border: none;
  font-weight: 500;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  transition: all 0.3s ease;
}

.download-btn {
  background: var(--primary-color);
  color: white;
}

.download-btn:hover {
  background: var(--secondary-color);
  transform: translateY(-2px);
}

.cite-btn {
  background: var(--bg-light);
  color: var(--text-medium);
}

.cite-btn:hover {
  background: #e9ecef;
}

/* Responsive Design */
@media (max-width: 768px) {
  .details-panel {
    width: 100%;
    height: 70vh;
    bottom: 0;
    top: auto;
    transform: translateY(100%);
    border-right: none;
    border-top: 1px solid rgba(0,0,0,0.1);
  }
  
  .details-panel.v-if-active {
    transform: translateY(0);
  }
  
  .paper-details h3 {
    font-size: 1.5rem;
  }
}

/* Enhanced Tooltip */
.tooltip {
  position: absolute;
  background: rgba(0,0,0,0.9);
  color: white;
  padding: 0.8rem 1.2rem;
  border-radius: 8px;
  font-size: 0.9rem;
  pointer-events: none;
  max-width: 300px;
  backdrop-filter: blur(4px);
  transform: translateY(10px);
  opacity: 0;
  transition: opacity 0.2s, transform 0.2s;
  box-shadow: 0 5px 15px rgba(0,0,0,0.2);
  z-index: 100;
}

.tooltip[style*="visible"] {
  opacity: 1;
  transform: translateY(0);
}

/* Loading Animation */
.loading {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 200px;
  gap: 1rem;
}

.loading-spinner {
  width: 50px;
  height: 50px;
  border: 4px solid rgba(67,97,238,0.2);
  border-top-color: var(--primary-color);
  border-radius: 50%;
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.details-btn {
  background: var(--accent-color);
  color: white;
  margin-top: 1.5rem;
}

.details-btn:hover {
  background: #d91a6a;
  transform: translateY(-2px);
  box-shadow: 0 4px 8px rgba(247, 37, 133, 0.3);
}

.icon-external-link {
  /* You can use an actual icon library or Unicode character */
  margin-right: 0.5rem;
}
</style>

<!-- <style scoped>

.main-container {
  display: flex;
  position: relative;
}
.chart-container {
  display: flex;
  justify-content: center;
  align-items: center;
  margin: 20px;
  position: relative;
}
.details-panel {
  position: fixed;
  left: 0;
  top: 0;
  width: 350px;
  height: 100vh;
  background-color: white;
  box-shadow: 2px 0 5px rgba(0,0,0,0.1);
  padding: 20px;
  overflow-y: auto;
  z-index: 1000;
}

.close-btn {
  position: absolute;
  right: 10px;
  top: 10px;
  background: none;
  border: none;
  font-size: 1.5rem;
  cursor: pointer;
}

.paper-details {
  margin-top: 20px;
}

.paper-details h3 {
  margin-bottom: 15px;
}

.paper-details p {
  margin-bottom: 10px;
  line-height: 1.5;
}

.loading {
  padding: 20px;
  text-align: center;
}

.tooltip {
  position: absolute;
  background-color: white;
  padding: 5px;
  border: 1px solid #ccc;
  border-radius: 5px;
  font-size: 12px;
  pointer-events: none;
}
</style> -->