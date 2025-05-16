<template>
    <div class="cluster-wrapper">
      <div class="cluster-name-container">
        <h3>Name of Clusters</h3>
        <ul>
          <li v-for="(color, clusterName) in clusterColors" :key="clusterName">
            <span class="color-box" :style="{ backgroundColor: color }"></span>
            <!-- <span class="cluster-text">{{ clusterName }} ({{ color }})</span> -->
            <span class="cluster-text">{{ clusterName }}</span>

          </li>
        </ul>
      </div>
    </div>
  </template>
  
  <script>
  export default {
    props: {
      clusterColors: Object,
    },
  };
  </script>
  
  <style scoped>
  .cluster-wrapper {
    display: flex;
    justify-content: center;
    align-items: flex-start;
    height: 100vh;
    padding-top: 50px;
  }
  
  .cluster-name-container {
    padding: 20px;
    border: 1px solid #ccc;
    border-radius: 5px;
    width: 350px;
    background-color: #f9f9f9;
    text-align: center;
    box-shadow: 0px 4px 8px rgba(0, 0, 0, 0.2);
  }
  
  h3 {
    margin: 0 0 15px;
    font-size: 18px;
  }
  
  ul {
    list-style-type: none;
    padding: 0;
    margin: 0;
  }
  
  li {
    display: flex;
    align-items: center;
    margin-bottom: 8px;
  }
  
  /* Color box next to cluster name */
  .color-box {
    width: 20px;
    height: 15px;
    border-radius: 3px;
    margin-right: 10px;
    border: 1px solid #000;
    display: inline-block;
  }
  </style>  