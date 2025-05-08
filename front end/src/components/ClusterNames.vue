<template>
  <div class="cluster-names-container">
    <div class="cluster-names-header">
      <span class="title">Cluster Names</span>
      <span class="counter">{{ Object.keys(clusterColors).length }} topics</span>
    </div>
    <div class="cluster-names-scrollbox">
      <div 
        v-for="(color, name) in clusterColors" 
        :key="name" 
        class="cluster-item"
        @click="$emit('cluster-selected', name)"
      >
        <span class="color-dot" :style="{ backgroundColor: color }"></span>
        <span class="cluster-name">{{ name }}</span>
        <span class="hover-arrow">→</span>
      </div>
    </div>
  </div>
</template>

<script>
export default {
  props: {
    clusterColors: {
      type: Object,
      required: true
    }
  },
  emits: ['cluster-selected']
}
</script>

<style scoped>
.cluster-names-container {
  position: absolute;
  right: 24px;
  top: 24px;
  width: 280px;
  background: rgba(255, 255, 255, 0.98);
  border-radius: 12px;
  box-shadow: 
    0 6px 20px rgba(0, 0, 0, 0.08),
    0 0 0 1px rgba(0, 0, 0, 0.03);
  backdrop-filter: blur(12px);
  z-index: 100;
  overflow: hidden;
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
  transform: translateZ(0);
  transition: transform 0.3s ease, box-shadow 0.3s ease;
}

.cluster-names-container:hover {
  box-shadow: 
    0 12px 32px rgba(0, 0, 0, 0.12),
    0 0 0 1px rgba(0, 0, 0, 0.05);
  transform: translateY(-2px);
}

.cluster-names-header {
  padding: 16px 20px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 1px solid rgba(0, 0, 0, 0.05);
  background: linear-gradient(to right, rgba(250,250,252,0.9), rgba(255,255,255,0.9));
}

.title {
  font-weight: 650;
  font-size: 1.1rem;
  color: #1a1d2b;
  letter-spacing: -0.2px;
}

.counter {
  font-size: 0.8rem;
  color: #6b7280;
  background: rgba(0,0,0,0.04);
  padding: 4px 8px;
  border-radius: 12px;
  font-weight: 500;
}

.cluster-names-scrollbox {
  max-height: 65vh;
  overflow-y: auto;
  padding: 4px 0;
}

.cluster-item {
  display: flex;
  align-items: center;
  padding: 12px 20px;
  transition: all 0.25s ease;
  cursor: pointer;
  position: relative;
  overflow: hidden;
}

.cluster-item:not(:last-child) {
  border-bottom: 1px solid rgba(0, 0, 0, 0.03);
}

.cluster-item:hover {
  background: linear-gradient(to right, rgba(245,247,250,0.8), rgba(248,250,252,0.6));
  transform: translateX(4px);
}

.cluster-item:hover .hover-arrow {
  opacity: 1;
  transform: translateX(0);
}

.color-dot {
  display: inline-block;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  margin-right: 14px;
  flex-shrink: 0;
  box-shadow: 0 2px 4px rgba(0,0,0,0.1);
  position: relative;
  z-index: 1;
}

.cluster-name {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  font-size: 0.92rem;
  color: #374151;
  font-weight: 500;
  letter-spacing: -0.1px;
  flex-grow: 1;
}

.hover-arrow {
  color: #9ca3af;
  opacity: 0;
  transform: translateX(-8px);
  transition: all 0.3s cubic-bezier(0.175, 0.885, 0.32, 1.275);
  font-weight: 600;
  margin-left: 8px;
}

/* Modern scrollbar */
.cluster-names-scrollbox::-webkit-scrollbar {
  width: 8px;
}

.cluster-names-scrollbox::-webkit-scrollbar-track {
  background: rgba(245,245,245,0.8);
  border-radius: 4px;
  margin: 8px 0;
}

.cluster-names-scrollbox::-webkit-scrollbar-thumb {
  background: rgba(0, 0, 0, 0.12);
  border-radius: 4px;
  border: 2px solid transparent;
  background-clip: content-box;
}

.cluster-names-scrollbox::-webkit-scrollbar-thumb:hover {
  background: rgba(0, 0, 0, 0.2);
}

/* Animation for list items */
@keyframes fadeIn {
  from { opacity: 0; transform: translateY(8px); }
  to { opacity: 1; transform: translateY(0); }
}

.cluster-item {
  animation: fadeIn 0.4s ease forwards;
  animation-delay: calc(var(--i) * 0.05s);
  opacity: 0;
}
</style>