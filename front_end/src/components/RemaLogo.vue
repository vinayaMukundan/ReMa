<template>
  <svg width="420" height="100" viewBox="0 0 420 100" xmlns="http://www.w3.org/2000/svg" id="logo">
    <defs>
      <filter id="textGlow" x="-25%" y="-25%" width="150%" height="150%">
        <feGaussianBlur in="SourceAlpha" stdDeviation="1.2" result="blur"/>
        <feFlood flood-color="#b388ff" flood-opacity="0.35" result="glowColor"/>
        <feComposite in="glowColor" in2="blur" operator="in" result="glow"/>
        <feMerge>
          <feMergeNode in="glow"/>
          <feMergeNode in="SourceGraphic"/>
        </feMerge>
      </filter>
    </defs>

    <!-- TEXT -->
    <g transform="translate(130, 68) skewX(-6)">
      <text font-family="'Plus Jakarta Sans', system-ui, sans-serif"
            font-weight="500" font-size="36" letter-spacing="-0.02em"
            fill="#8A7FFF" filter="url(#textGlow)">ReMa</text>
    </g>

    <!-- DOT 1: r=10 → 5 fragments -->
    <g transform="translate(40,50)">
      <circle class="original" r="10" fill="#ff2d75"/>
      <circle class="fragment dot1-tl" r="2.8" fill="#ff2d75"/>
      <circle class="fragment dot1-tr" r="2.8" fill="#ff2d75"/>
      <circle class="fragment dot1-b" r="2.8" fill="#ff2d75"/>
      <circle class="fragment dot1-l" r="2.8" fill="#ff2d75"/>
      <circle class="fragment dot1-r" r="2.8" fill="#ff2d75"/>
    </g>

    <!-- DOT 2: r=7 → 4 fragments -->
    <g transform="translate(70,35)">
      <circle class="original" r="7" fill="#25b0ff"/>
      <circle class="fragment dot2-tl" r="2.2" fill="#25b0ff"/>
      <circle class="fragment dot2-tr" r="2.2" fill="#25b0ff"/>
      <circle class="fragment dot2-b" r="2.2" fill="#25b0ff"/>
      <circle class="fragment dot2-t" r="2.2" fill="#25b0ff"/>
    </g>

    <!-- DOT 3: r=9 → 5 fragments -->
    <g transform="translate(90,60)">
      <circle class="original" r="9" fill="#00d4aa"/>
      <circle class="fragment dot3-tl" r="2.6" fill="#00d4aa"/>
      <circle class="fragment dot3-tr" r="2.6" fill="#00d4aa"/>
      <circle class="fragment dot3-b" r="2.6" fill="#00d4aa"/>
      <circle class="fragment dot3-l" r="2.6" fill="#00d4aa"/>
      <circle class="fragment dot3-r" r="2.6" fill="#00d4aa"/>
    </g>

    <!-- DOT 4: r=6 → 3 fragments -->
    <g transform="translate(60,80)">
      <circle class="original" r="6" fill="#ffd166"/>
      <circle class="fragment dot4-tl" r="2.0" fill="#ffd166"/>
      <circle class="fragment dot4-tr" r="2.0" fill="#ffd166"/>
      <circle class="fragment dot4-b" r="2.0" fill="#ffd166"/>
    </g>

    <!-- DOT 5: r=4 → 3 fragments -->
    <g transform="translate(30,70)">
      <circle class="original" r="4" fill="#9d4edd"/>
      <circle class="fragment dot5-tl" r="1.6" fill="#9d4edd"/>
      <circle class="fragment dot5-tr" r="1.6" fill="#9d4edd"/>
      <circle class="fragment dot5-b" r="1.6" fill="#9d4edd"/>
    </g>
  </svg>
</template>

<script>
export default {
  name: 'RemaLogo'
};
</script>

<style scoped>
/* Hide fragments by default */
.fragment { 
  opacity: 0; 
  transform: scale(0.2);
}

/* Original dots visible */
.original { opacity: 0.9; }

/* On hover: hide originals, show & animate fragments */
#logo:hover .original {
  opacity: 0;
  transition: opacity 0.2s;
}

#logo:hover .fragment {
  opacity: 0.75;
  animation: explode 0.6s cubic-bezier(0.22, 0.61, 0.36, 1) forwards;
}

/* Individual explosion animations for each fragment position */
@keyframes explode-tl { /* top-left */
  0% { transform: translate(0,0) scale(0.2); opacity: 0; }
  100% { transform: translate(-14px,-14px) scale(1); opacity: 0.75; }
}
@keyframes explode-tr { /* top-right */
  0% { transform: translate(0,0) scale(0.2); opacity: 0; }
  100% { transform: translate(14px,-14px) scale(1); opacity: 0.75; }
}
@keyframes explode-b { /* bottom */
  0% { transform: translate(0,0) scale(0.2); opacity: 0; }
  100% { transform: translate(0,18px) scale(1); opacity: 0.75; }
}
@keyframes explode-l { /* left */
  0% { transform: translate(0,0) scale(0.2); opacity: 0; }
  100% { transform: translate(-18px,0) scale(1); opacity: 0.75; }
}
@keyframes explode-r { /* right */
  0% { transform: translate(0,0) scale(0.2); opacity: 0; }
  100% { transform: translate(18px,0) scale(1); opacity: 0.75; }
}

/* Dot 2 animations */
@keyframes explode2-tl { 0% { transform: translate(0,0) scale(0.2); opacity: 0; } 100% { transform: translate(-12px,-12px) scale(1); opacity: 0.75; } }
@keyframes explode2-tr { 0% { transform: translate(0,0) scale(0.2); opacity: 0; } 100% { transform: translate(12px,-12px) scale(1); opacity: 0.75; } }
@keyframes explode2-b { 0% { transform: translate(0,0) scale(0.2); opacity: 0; } 100% { transform: translate(0,15px) scale(1); opacity: 0.75; } }
@keyframes explode2-t { 0% { transform: translate(0,0) scale(0.2); opacity: 0; } 100% { transform: translate(0,-15px) scale(1); opacity: 0.75; } }

/* Dot 3 animations */
@keyframes explode3-tl { 0% { transform: translate(0,0) scale(0.2); opacity: 0; } 100% { transform: translate(-13px,-13px) scale(1); opacity: 0.75; } }
@keyframes explode3-tr { 0% { transform: translate(0,0) scale(0.2); opacity: 0; } 100% { transform: translate(13px,-13px) scale(1); opacity: 0.75; } }
@keyframes explode3-b { 0% { transform: translate(0,0) scale(0.2); opacity: 0; } 100% { transform: translate(0,16px) scale(1); opacity: 0.75; } }
@keyframes explode3-l { 0% { transform: translate(0,0) scale(0.2); opacity: 0; } 100% { transform: translate(-16px,0) scale(1); opacity: 0.75; } }
@keyframes explode3-r { 0% { transform: translate(0,0) scale(0.2); opacity: 0; } 100% { transform: translate(16px,0) scale(1); opacity: 0.75; } }

/* Dot 4 animations */
@keyframes explode4-tl { 0% { transform: translate(0,0) scale(0.2); opacity: 0; } 100% { transform: translate(-10px,-10px) scale(1); opacity: 0.75; } }
@keyframes explode4-tr { 0% { transform: translate(0,0) scale(0.2); opacity: 0; } 100% { transform: translate(10px,-10px) scale(1); opacity: 0.75; } }
@keyframes explode4-b { 0% { transform: translate(0,0) scale(0.2); opacity: 0; } 100% { transform: translate(0,13px) scale(1); opacity: 0.75; } }

/* Dot 5 animations */
@keyframes explode5-tl { 0% { transform: translate(0,0) scale(0.2); opacity: 0; } 100% { transform: translate(-8px,-8px) scale(1); opacity: 0.75; } }
@keyframes explode5-tr { 0% { transform: translate(0,0) scale(0.2); opacity: 0; } 100% { transform: translate(8px,-8px) scale(1); opacity: 0.75; } }
@keyframes explode5-b { 0% { transform: translate(0,0) scale(0.2); opacity: 0; } 100% { transform: translate(0,10px) scale(1); opacity: 0.75; } }

/* Apply specific animations to each fragment */
#logo:hover .fragment.dot1-tl { animation: explode-tl 0.6s 0.0s cubic-bezier(0.22, 0.61, 0.36, 1) forwards; }
#logo:hover .fragment.dot1-tr { animation: explode-tr 0.6s 0.08s cubic-bezier(0.22, 0.61, 0.36, 1) forwards; }
#logo:hover .fragment.dot1-b { animation: explode-b 0.6s 0.16s cubic-bezier(0.22, 0.61, 0.36, 1) forwards; }
#logo:hover .fragment.dot1-l { animation: explode-l 0.6s 0.24s cubic-bezier(0.22, 0.61, 0.36, 1) forwards; }
#logo:hover .fragment.dot1-r { animation: explode-r 0.6s 0.32s cubic-bezier(0.22, 0.61, 0.36, 1) forwards; }

#logo:hover .fragment.dot2-tl { animation: explode2-tl 0.6s 0.0s cubic-bezier(0.22, 0.61, 0.36, 1) forwards; }
#logo:hover .fragment.dot2-tr { animation: explode2-tr 0.6s 0.1s cubic-bezier(0.22, 0.61, 0.36, 1) forwards; }
#logo:hover .fragment.dot2-b { animation: explode2-b 0.6s 0.2s cubic-bezier(0.22, 0.61, 0.36, 1) forwards; }
#logo:hover .fragment.dot2-t { animation: explode2-t 0.6s 0.3s cubic-bezier(0.22, 0.61, 0.36, 1) forwards; }

#logo:hover .fragment.dot3-tl { animation: explode3-tl 0.6s 0.0s cubic-bezier(0.22, 0.61, 0.36, 1) forwards; }
#logo:hover .fragment.dot3-tr { animation: explode3-tr 0.6s 0.08s cubic-bezier(0.22, 0.61, 0.36, 1) forwards; }
#logo:hover .fragment.dot3-b { animation: explode3-b 0.6s 0.16s cubic-bezier(0.22, 0.61, 0.36, 1) forwards; }
#logo:hover .fragment.dot3-l { animation: explode3-l 0.6s 0.24s cubic-bezier(0.22, 0.61, 0.36, 1) forwards; }
#logo:hover .fragment.dot3-r { animation: explode3-r 0.6s 0.32s cubic-bezier(0.22, 0.61, 0.36, 1) forwards; }

#logo:hover .fragment.dot4-tl { animation: explode4-tl 0.6s 0.0s cubic-bezier(0.22, 0.61, 0.36, 1) forwards; }
#logo:hover .fragment.dot4-tr { animation: explode4-tr 0.6s 0.12s cubic-bezier(0.22, 0.61, 0.36, 1) forwards; }
#logo:hover .fragment.dot4-b { animation: explode4-b 0.6s 0.24s cubic-bezier(0.22, 0.61, 0.36, 1) forwards; }

#logo:hover .fragment.dot5-tl { animation: explode5-tl 0.6s 0.0s cubic-bezier(0.22, 0.61, 0.36, 1) forwards; }
#logo:hover .fragment.dot5-tr { animation: explode5-tr 0.6s 0.12s cubic-bezier(0.22, 0.61, 0.36, 1) forwards; }
#logo:hover .fragment.dot5-b { animation: explode5-b 0.6s 0.24s cubic-bezier(0.22, 0.61, 0.36, 1) forwards; }

</style>
