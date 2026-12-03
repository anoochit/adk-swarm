<template>
  <!-- Ultra-clean minimal footer on light content slides (hidden on dark navy bookends) -->
  <footer
    v-if="$nav.currentPage !== 1 && $nav.currentPage !== $nav.total"
    class="pointer-events-none fixed bottom-0 left-0 right-0 z-10 flex items-center justify-between px-14 py-3.5 text-[10px] tracking-[0.14em] uppercase select-none"
    style="color: #94a3b8; font-family: var(--slidev-font-mono), monospace;"
  >
    <span>PRESENTATION TITLE</span>
    <span class="tabular-nums">
      {{ String($nav.currentPage).padStart(2, '0') }} / {{ String($nav.total).padStart(2, '0') }}
    </span>
  </footer>
</template>
