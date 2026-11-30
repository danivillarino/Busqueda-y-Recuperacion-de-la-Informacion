<script setup>
import { computed } from "vue";

const props = defineProps({
  result: { type: Object, required: true },
  query: { type: String, default: "" },
});

function plainText(value) {
  const text = Array.isArray(value) ? value[0] : value;
  return String(text || "").replace(/<[^>]*>/g, "");
}

const title = computed(() => plainText(props.result.title) || "Documento sin título");
const snippet = computed(
  () => plainText(props.result.snippet || props.result.description || props.result.content),
);
const url = computed(() => plainText(props.result.url));
const domain = computed(() => {
  if (props.result.domain) return plainText(props.result.domain);
  try {
    return new URL(url.value).hostname;
  } catch {
    return "";
  }
});
const score = computed(() => {
  const value = Number(props.result.score);
  return Number.isFinite(value) ? value.toFixed(2) : "—";
});
const category = computed(() => plainText(props.result.category));
const crawledAt = computed(() => {
  const raw = props.result.crawled_at || props.result.indexed_at;
  if (!raw) return "";
  const date = new Date(raw);
  return Number.isNaN(date.getTime())
    ? ""
    : new Intl.DateTimeFormat("es-MX", { dateStyle: "medium" }).format(date);
});

const highlightedParts = computed(() => {
  const words = props.query
    .split(/\s+/)
    .map((word) => word.trim())
    .filter((word) => word.length > 2)
    .sort((a, b) => b.length - a.length);
  if (!words.length || !snippet.value) {
    return [{ text: snippet.value, match: false }];
  }
  const pattern = new RegExp(
    `(${words.map((word) => word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})`,
    "ig",
  );
  return snippet.value
    .split(pattern)
    .filter(Boolean)
    .map((text) => ({
      text,
      match: words.some((word) => text.toLocaleLowerCase() === word.toLocaleLowerCase()),
    }));
});
</script>

<template>
  <article class="result-card">
    <header class="result-card__header">
      <div class="result-card__heading">
        <p v-if="domain" class="result-card__domain">{{ domain }}</p>
        <h2>
          <a :href="url || undefined" target="_blank" rel="noopener noreferrer">
            {{ title }}
          </a>
        </h2>
      </div>
      <span class="result-card__score">Relevancia {{ score }}</span>
    </header>
    <p v-if="snippet" class="result-card__snippet">
      <template v-for="(part, index) in highlightedParts" :key="index">
        <mark v-if="part.match">{{ part.text }}</mark>
        <template v-else>{{ part.text }}</template>
      </template>
    </p>
    <footer class="result-card__meta">
      <span v-if="crawledAt">
        <span class="material-symbols-outlined" aria-hidden="true">calendar_today</span>
        Indexado: {{ crawledAt }}
      </span>
      <span v-if="category">
        <span class="material-symbols-outlined" aria-hidden="true">folder_open</span>
        {{ category }}
      </span>
    </footer>
  </article>
</template>

<style scoped>
.result-card {
  border: 1px solid var(--outline-soft);
  border-radius: 14px;
  padding: 20px;
  background: var(--card);
  box-shadow: var(--shadow);
  transition:
    border-color 120ms ease-out,
    box-shadow 120ms ease-out,
    transform 120ms ease-out;
}

.result-card:hover {
  transform: translateY(-1px);
  border-color: var(--lavender);
  box-shadow: 0 6px 20px rgba(112, 65, 198, 0.08);
}

.result-card__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  margin-bottom: 8px;
}

.result-card__heading {
  min-width: 0;
}

.result-card__domain {
  overflow: hidden;
  margin: 0 0 4px;
  color: var(--primary-dark);
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.result-card h2 {
  margin: 0;
  font-size: 17px;
  font-weight: 600;
  line-height: 1.45;
}

.result-card h2 a {
  color: var(--ink);
  text-decoration: none;
}

.result-card h2 a:hover {
  color: var(--primary);
}

.result-card__score {
  flex: 0 0 auto;
  border-radius: 999px;
  padding: 5px 10px;
  color: var(--primary-dark);
  background: var(--lilac);
  font-family: "JetBrains Mono", monospace;
  font-size: 11px;
  white-space: nowrap;
}

.result-card__snippet {
  margin: 0 0 14px;
  color: var(--muted);
  font-size: 14px;
  line-height: 1.65;
}

.result-card__snippet mark {
  border-radius: 3px;
  padding: 0 2px;
  color: var(--primary-dark);
  background: var(--lavender);
  font-weight: 600;
}

.result-card__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 18px;
  color: var(--muted-light);
  font-size: 11px;
}

.result-card__meta span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.result-card__meta .material-symbols-outlined {
  font-size: 14px;
}

@media (max-width: 560px) {
  .result-card {
    padding: 16px;
  }

  .result-card__header {
    flex-direction: column-reverse;
    gap: 8px;
  }

  .result-card__score {
    align-self: flex-start;
  }
}
</style>
