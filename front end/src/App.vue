<template>
  <div id="app">
    <h1>---Research Maps---</h1>
    <TopicModelingChart />
  </div>
</template>

<script>
import TopicModelingChart from './components/TopicModelingChart.vue';

export default {
  name: 'App',
  components: {
    TopicModelingChart
  }
};
</script>

<style>
#app {
  font-family: Avenir, Helvetica, Arial, sans-serif;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  text-align: center;
}
</style>
