<template>
  <footer class="site-footer">
    <p>Luma Search · Motor de recuperación de información en español</p>
    <span>Vue.js 3 · FastAPI · Apache Solr</span>
  </footer>
</template>

<style scoped>
.site-footer {
  display: flex;
  min-height: 54px;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  border-top: 1px solid var(--outline-soft);
  padding: 12px max(24px, calc((100% - 1280px) / 2));
  color: var(--muted-light);
  background: rgb(255 255 255 / 55%);
  font-size: 12px;
}

.site-footer span {
  font-family: "JetBrains Mono", monospace;
  font-size: 11px;
}

@media (max-width: 600px) {
  .site-footer {
    flex-direction: column;
    align-items: flex-start;
    padding-inline: 16px;
  }
}
</style>
