<template>
  <div ref="chartContainer" class="chart-container"></div>
  <ClusterNames :clusterColors="clusterColors" />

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
    };
  },
  mounted() {
    this.loadDataAndDrawChart();
  },
  methods: {
    async loadDataAndDrawChart() {
      try {
        // const response = await fetch("http://127.0.0.1:5000/api/coordinates", {
        //   method: "GET",
        //   headers: { "Content-Type": "application/json" },
        //   mode: "cors", // Ensure CORS mode is enabled
        // });
        //
        // const rawData = await response.json();
        //
        // if (!response.ok) {
        //   throw new Error(`HTTP error! Status: ${response.status}`);
        // }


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
        console.log("RAW DATA :", rawData);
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

      // Add double-click event listener to circles
      circles.on("dblclick", highlightCluster);

      // Add click event listener to SVG container (to reset everything)
      circles.on("click", () => {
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
            .text(`title: ${d.Title}`)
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
.chart-container {
  display: flex;
  justify-content: center;
  align-items: center;
  margin: 20px;
  position: relative;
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
</style>