<template>
    <!-- Splash Overlay -->
    <transition name="fade">
      <div
        v-if="visible"
        class="splash-overlay"
        aria-modal="true"
        role="dialog"
      >
        <div class="splash-backdrop"></div>
  
        <!-- Card entrance animation -->
        <transition name="lift">
          <div v-show="visible" class="splash-card">
            <!-- Close button -->
            <button
              class="splash-close"
              @click="onClose"
              aria-label="Close"
            >
              ✕
            </button>
  
            <!-- Header: Title + subtitle -->
            <header class="splash-header">
              <div class="splash-eyebrow">ReMa</div>
              <h1 class="splash-title">
                ReMa: A web app to facilitate navigation through the landscape of academic publications in 2D space.
              </h1>
              <p class="splash-subtitle">
                Explore clusters of papers, zoom into neighborhoods, and jump to specific works, all on an interactive 2D map.
              </p>
            </header>
  
            <!-- Loading skeleton shown while splash data is fetching -->
            <div v-if="loading" class="skeleton-wrap">
              <div class="sk sk-title"></div>
              <div class="sk sk-row"></div>
              <div class="sk sk-row"></div>
              <div class="sk sk-row"></div>
            </div>
  
            <!-- Error state with retry -->
            <div v-else-if="error" class="splash-error">
              <p>{{ error }}</p>
              <button class="btn primary" @click="$emit('retry')">Try again</button>
            </div>
  
            <!-- Stats state (loaded) -->
            <div v-else class="stats-grid">
              <div class="stat">
                <div class="stat-label">Total Papers</div>
                <div class="stat-value">{{ nf(splash.totalPapers) }}</div>
              </div>
              <div class="stat">
                <div class="stat-label">Total Clusters</div>
                <div class="stat-value">{{ nf(splash.totalClusters) }}</div>
              </div>
              <div class="stat">
                <div class="stat-label">Years</div>
                <div class="stat-value">
                  {{ splash.yearRange?.min ?? '—' }} – {{ splash.yearRange?.max ?? '—' }}
                </div>
              </div>
              <div class="stat">
                <div class="stat-label">Average Cluster density</div>
                <div class="stat-value">{{ ff(splash.avgPapersPerCluster) }}</div>
              </div>
              <div class="stat">
                <div class="stat-label">Unique FoS Domains</div>
                <div class="stat-value">{{ nf(splash.uniqueFosDomains) }}</div>
              </div>
            </div>
  
            <!-- Footer: remember checkbox + CTA -->
            <footer class="splash-footer">
              <label class="remember">
                <input
                  type="checkbox"
                  :checked="dontShowAgain"
                  @change="$emit('update:dontShowAgain', $event.target.checked)"
                />
                Don't show again
              </label>
              <button class="btn big primary" @click="onClose">Get started</button>
            </footer>
          </div>
        </transition>
      </div>
    </transition>
  </template>
  
  <script>
  export default {
    name: 'SplashCard',
    props: {
      visible: { type: Boolean, required: true },
      splash: {
        type: Object,
        required: true,
        default: () => ({
          totalPapers: null,
          totalClusters: null,
          yearRange: { min: null, max: null },
          avgPapersPerCluster: null,
          uniqueFosDomains: null
        })
      },
      loading: { type: Boolean, default: false },
      error: { type: String, default: null },
      dontShowAgain: { type: Boolean, default: true }
    },
    emits: ['update:visible', 'update:dontShowAgain', 'retry', 'close'],
    methods: {
      nf(n) {
        return (n == null || isNaN(n)) ? '—' : new Intl.NumberFormat().format(n);
      },
      ff(n) {
        if (n == null || isNaN(n)) return '—';
        const s = Number(n).toFixed(2);
        return s.replace(/\.00$/, '');
      },
      onClose() {
        this.$emit('update:visible', false);
        this.$emit('close');
      }
    }
  };
  </script>
  
  <style scoped>
  /* --- Transitions --- */
  .fade-enter-active, .fade-leave-active { transition: opacity .18s ease; }
  .fade-enter-from, .fade-leave-to { opacity: 0; }
  
  .lift-enter-active, .lift-leave-active { transition: transform .22s ease, opacity .22s ease; }
  .lift-enter-from, .lift-leave-to { transform: translateY(6px) scale(.98); opacity: 0; }
  
  /* --- Splash overlay --- */
  .splash-overlay {
    position: fixed;
    inset: 0;
    z-index: 5000;
    display: grid;
    place-items: center;
  }
  
  .splash-backdrop {
    position: absolute;
    inset: 0;
    background:
      radial-gradient(60% 50% at 50% 0%, rgba(25, 35, 58, 0.65), rgba(10, 15, 25, 0.86)),
      rgba(0, 0, 0, 0.45);
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
  }
  
  /* --- Card --- */
  .splash-card {
    position: relative;
    width: min(980px, 92vw);
    max-height: min(88vh, 820px);
    overflow: auto;
    background: linear-gradient(180deg, rgba(12, 19, 33, 0.92) 0%, rgba(10, 16, 28, 0.9) 100%);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 18px;
    box-shadow: 0 24px 64px rgba(0, 0, 0, 0.55), inset 0 1px 0 rgba(255, 255, 255, 0.05);
    padding: 22px 22px 18px;
    color: #e6edf3;
  }
  
  /* Close */
  .splash-close {
    position: absolute;
    top: 10px;
    right: 10px;
    width: 34px;
    height: 34px;
    border-radius: 10px;
    border: 1px solid rgba(255, 255, 255, 0.12);
    background: rgba(255, 255, 255, 0.06);
    color: #cfd9ee;
    cursor: pointer;
    transition: transform 0.12s ease, background 0.16s ease, border-color 0.16s ease, box-shadow 0.16s ease;
  }
  .splash-close:hover {
    transform: translateY(-1px);
    background: rgba(255, 255, 255, 0.1);
    border-color: rgba(255, 255, 255, 0.22);
    box-shadow: 0 6px 16px rgba(0, 0, 0, 0.35);
  }
  
  /* Header */
  .splash-header { padding: 6px; }
  
  .splash-eyebrow {
    display: inline-block;
    font-size: 12px;
    letter-spacing: 0.28em;
    text-transform: uppercase;
    padding: 4px 8px;
    border-radius: 999px;
    background: linear-gradient(90deg, #0b64ff 0%, #00b7ff 100%);
    color: #eaf4ff;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.35);
  }
  
  .splash-title {
    margin: 12px 0 6px;
    font-size: clamp(20px, 2.6vw, 28px);
    line-height: 1.25;
    color: #e8f0ff;
  }
  .splash-subtitle { margin: 0; color: #a9bbd6; }
  
  /* Skeletons */
  .skeleton-wrap { margin-top: 14px; }
  .sk {
    border-radius: 10px;
    background: linear-gradient(90deg, rgba(255, 255, 255, 0.06) 0%, rgba(255, 255, 255, 0.12) 50%, rgba(255, 255, 255, 0.06) 100%);
    background-size: 200% 100%;
    animation: sh 1.2s linear infinite;
    margin: 12px 6px;
  }
  @keyframes sh {
    0% { background-position: 200% 0; }
    100% { background-position: -200% 0; }
  }
  .sk-title { height: 22px; width: 45%; }
  .sk-row { height: 16px; width: 80%; }
  
  /* Stats */
  .stats-grid {
    display: flex;
    flex-wrap: nowrap;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    margin-top: 14px;
    padding: 6px;
  }
  .stat {
    flex: 1;
    min-width: 120px;
    text-align: center;
    background: rgba(255, 255, 255, 0.04);
    border: 1px solid rgba(255, 255, 255, 0.08);
    border-radius: 14px;
    padding: 14px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04);
  }
  .stat-label {
    color: #9fb1c9;
    font-size: 13px;
    letter-spacing: 0.2px;
  }
  .stat-value {
    margin-top: 6px;
    font-size: 22px;
    font-weight: 700;
    color: #f0f7ff;
  }
  
  /* Footer */
  .splash-footer {
    margin-top: 16px;
    padding: 6px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }
  
  .remember {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    color: #cfe1ff;
    font-size: 14px;
  }
  
  /* Buttons (match your theme) */
  .btn {
    min-height: 42px;
    border-radius: 12px;
    padding: 10px 14px;
    cursor: pointer;
    border: 1px solid transparent;
    transition: transform 0.12s ease, box-shadow 0.16s ease, background 0.16s ease, border-color 0.16s ease, color 0.16s ease;
  }
  .btn.big {
    min-height: 48px;
    padding: 12px 18px;
    font-weight: 700;
  }
  .btn.primary {
    border: 1px solid rgba(0, 195, 255, 0.35);
    background: linear-gradient(90deg, #0b64ff 0%, #00b7ff 100%);
    color: #eaf4ff;
    box-shadow: 0 10px 22px rgba(0, 153, 255, 0.22), inset 0 1px 0 rgba(255, 255, 255, 0.25);
  }
  .btn.primary:hover {
    transform: translateY(-1px);
    box-shadow: 0 16px 32px rgba(0, 183, 255, 0.28), 0 0 0 3px rgba(0, 183, 255, 0.18);
  }
  </style>
  