<script setup>
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import ResultCard from "../components/ResultCard.vue";
import SearchBox from "../components/SearchBox.vue";
import SiteFooter from "../components/SiteFooter.vue";
import SiteHeader from "../components/SiteHeader.vue";
import { searchDocuments } from "../services/searchService";

const route = useRoute();
const router = useRouter();
const query = ref("");
const response = ref(null);
const loading = ref(false);
const error = ref("");
const searchType = ref("normal");
const operator = ref("AND");
const categoryFilters = ref([]);
const domainFilters = ref([]);
const sortBy = ref("relevance");
const page = ref(1);
let requestId = 0;

const totalResults = computed(() => Number(response.value?.total_results || 0));
const pageSize = computed(() => Number(response.value?.page_size || 10));
const pageCount = computed(() => Math.max(1, Math.ceil(totalResults.value / pageSize.value)));
const firstResult = computed(() =>
  totalResults.value ? (page.value - 1) * pageSize.value + 1 : 0,
);
const lastResult = computed(() => Math.min(page.value * pageSize.value, totalResults.value));
const facets = computed(() => response.value?.facets || {});
const categories = computed(() => facetValues(facets.value.category));
const domains = computed(() => facetValues(facets.value.domain));

function facetValues(value) {
  if (Array.isArray(value)) {
    return value
      .map((item) => (Array.isArray(item) ? item[0] : item?.value ?? item))
      .filter((item) => typeof item === "string" && item);
  }
  if (value && typeof value === "object") return Object.keys(value);
  return [];
}

function optionsFromRoute() {
  const filters = {};
  const category = route.query.category;
  const domain = route.query.domain;
  if (category) filters.category = Array.isArray(category) ? category : [category];
  if (domain) filters.domain = Array.isArray(domain) ? domain : [domain];
  return {
    filters,
    operator: String(route.query.operator || "AND"),
    searchType: String(route.query.type || "normal"),
    sortBy: String(route.query.sort || "relevance"),
    fieldWeights: {
      title: Number(route.query.titleWeight || 5),
      description: Number(route.query.descriptionWeight || 3),
      content: Number(route.query.contentWeight || 1),
    },
  };
}

async function loadResults() {
  const currentId = ++requestId;
  const currentQuery = String(route.query.q || "").trim();
  query.value = currentQuery;
  page.value = Math.max(1, Number.parseInt(String(route.query.page || "1"), 10) || 1);
  const options = optionsFromRoute();
  searchType.value = options.searchType;
  operator.value = options.operator;
  categoryFilters.value = options.filters.category || [];
  domainFilters.value = options.filters.domain || [];
  sortBy.value = options.sortBy;

  if (!currentQuery) {
    response.value = null;
    error.value = "";
    return;
  }

  loading.value = true;
  error.value = "";
  try {
    const result = await searchDocuments(currentQuery, page.value, 10, options);
    if (currentId === requestId) response.value = result;
  } catch (reason) {
    if (currentId === requestId) {
      response.value = null;
      error.value = reason.message || "Ocurrió un error al realizar la búsqueda.";
    }
  } finally {
    if (currentId === requestId) loading.value = false;
  }
}

function navigateToSearch(nextQuery = query.value, nextPage = 1) {
  const queryParams = { ...route.query, q: nextQuery, page: String(nextPage) };
  if (searchType.value === "normal") delete queryParams.type;
  else queryParams.type = searchType.value;
  if (operator.value === "AND") delete queryParams.operator;
  else queryParams.operator = operator.value;
  if (sortBy.value === "relevance") delete queryParams.sort;
  else queryParams.sort = sortBy.value;
  delete queryParams.category;
  delete queryParams.domain;
  if (categoryFilters.value.length) queryParams.category = categoryFilters.value;
  if (domainFilters.value.length) queryParams.domain = domainFilters.value;
  router.push({ name: "results", query: queryParams });
}

function changeSearchType() {
  if (!["normal", "facets"].includes(searchType.value)) {
    categoryFilters.value = [];
    domainFilters.value = [];
    sortBy.value = "relevance";
  }
  navigateToSearch(query.value);
}

function goToPage(nextPage) {
  if (nextPage < 1 || nextPage > pageCount.value) return;
  navigateToSearch(query.value, nextPage);
}

watch(
  () => route.fullPath,
  () => loadResults(),
  { immediate: true },
);
</script>

<template>
  <div class="page-shell results-view">
    <SiteHeader
      active="search"
      compact
      :model-value="query"
      :searching="loading"
      @update:model-value="query = $event"
      @search="navigateToSearch($event)"
    />

    <main class="results-layout">
      <aside class="filters-panel surface-card" aria-label="Filtros de resultados">
        <div class="filters-panel__heading">
          <h2><span class="material-symbols-outlined" aria-hidden="true">tune</span> Filtros</h2>
          <button
            v-if="categoryFilters.length || domainFilters.length"
            type="button"
            @click="categoryFilters = []; domainFilters = []; navigateToSearch(query)"
          >Limpiar</button>
        </div>
        <fieldset v-if="categories.length">
          <legend>Categoría</legend>
          <label v-for="category in categories" :key="category">
            <input v-model="categoryFilters" type="checkbox" :value="category" @change="navigateToSearch(query)" />
            <span>{{ category }}</span>
          </label>
        </fieldset>
        <fieldset v-if="domains.length">
          <legend>Dominio</legend>
          <label v-for="domain in domains" :key="domain">
            <input v-model="domainFilters" type="checkbox" :value="domain" @change="navigateToSearch(query)" />
            <span>{{ domain }}</span>
          </label>
        </fieldset>
        <fieldset v-if="['normal', 'facets'].includes(searchType)">
          <legend>Ordenar por</legend>
          <label>
            <input v-model="sortBy" type="radio" value="relevance" @change="navigateToSearch(query)" />
            <span>Relevancia</span>
          </label>
          <label>
            <input v-model="sortBy" type="radio" value="date" @change="navigateToSearch(query)" />
            <span>Más recientes</span>
          </label>
        </fieldset>
        <div class="filters-panel__note">
          <span class="material-symbols-outlined" aria-hidden="true">info</span>
          Los filtros se muestran cuando el índice proporciona facetas.
        </div>
      </aside>

      <section class="results-content" aria-live="polite">
        <div v-if="!query" class="empty-state surface-card">
          <span class="empty-state__icon material-symbols-outlined" aria-hidden="true">search</span>
          <h1>¿Qué te gustaría encontrar?</h1>
          <p>Escribe una consulta para explorar los documentos indexados.</p>
          <RouterLink class="btn btn-soft" to="/">Volver al buscador</RouterLink>
        </div>

        <template v-else>
          <div class="results-heading">
            <div>
              <p class="eyebrow">Resultados de búsqueda</p>
              <h1>{{ query }}</h1>
              <p v-if="!loading && !error" class="results-count">
                {{ totalResults.toLocaleString("es-MX") }} resultados
                <span v-if="totalResults"> · {{ firstResult }}–{{ lastResult }}</span>
              </p>
            </div>
            <label class="mode-select">
              <span>Modo</span>
              <select v-model="searchType" @change="changeSearchType">
                <option value="normal">Relevancia</option>
                <option value="boolean">Booleano</option>
                <option value="weighted">Ponderado</option>
                <option value="facets">Con facetas</option>
              </select>
            </label>
          </div>

          <div v-if="searchType === 'boolean'" class="operator-control">
            <label for="boolean-operator">Operador booleano</label>
            <select id="boolean-operator" v-model="operator" @change="navigateToSearch(query)">
              <option>AND</option>
              <option>OR</option>
              <option>NOT</option>
            </select>
          </div>

          <div v-if="loading" class="status-card surface-card" role="status">
            <span class="spinner" aria-hidden="true"></span>
            <strong>Buscando documentos</strong>
            <span>Estamos consultando el índice para encontrar coincidencias.</span>
          </div>

          <div v-else-if="error" class="status-card status-card--error surface-card" role="alert">
            <span class="status-card__icon material-symbols-outlined" aria-hidden="true">cloud_off</span>
            <div>
              <p class="eyebrow">No se pudo completar la búsqueda</p>
              <h2>El servicio de búsqueda no está disponible.</h2>
              <p>{{ error }}</p>
              <p class="status-card__help">Verifica que FastAPI, Solr y el motor de búsqueda estén activos.</p>
              <button class="btn btn-primary" type="button" @click="loadResults">Intentar de nuevo</button>
            </div>
          </div>

          <div v-else-if="!totalResults" class="empty-state surface-card">
            <span class="empty-state__icon material-symbols-outlined" aria-hidden="true">manage_search</span>
            <p class="eyebrow">No encontramos coincidencias</p>
            <h2>Prueba con otros términos.</h2>
            <p>Revisa la ortografía o intenta una consulta más general.</p>
            <div v-if="response?.correction || response?.suggestions?.length" class="empty-state__suggestions">
              <span>Quizá te interese:</span>
              <button
                v-for="suggestion in [response?.correction, ...(response?.suggestions || [])].filter(Boolean)"
                :key="suggestion"
                class="btn btn-soft"
                type="button"
                @click="navigateToSearch(suggestion)"
              >{{ suggestion }}</button>
            </div>
            <RouterLink class="btn btn-outline" to="/">Nueva búsqueda</RouterLink>
          </div>

          <template v-else>
            <div v-if="response?.correction" class="correction-banner">
              <span class="material-symbols-outlined" aria-hidden="true">spellcheck</span>
              ¿Quisiste decir
              <button type="button" @click="navigateToSearch(response.correction)">{{ response.correction }}</button>?
            </div>
            <div class="result-list">
              <ResultCard
                v-for="(result, index) in response.results"
                :key="result.id || result.url || index"
                :result="result"
                :query="query"
              />
            </div>
            <nav v-if="pageCount > 1" class="pagination" aria-label="Paginación">
              <button class="btn btn-outline" type="button" :disabled="page <= 1" @click="goToPage(page - 1)">
                <span class="material-symbols-outlined" aria-hidden="true">chevron_left</span>
                Anterior
              </button>
              <span>Página {{ page }} de {{ pageCount }}</span>
              <button class="btn btn-outline" type="button" :disabled="page >= pageCount" @click="goToPage(page + 1)">
                Siguiente
                <span class="material-symbols-outlined" aria-hidden="true">chevron_right</span>
              </button>
            </nav>
          </template>
        </template>
      </section>
    </main>
    <SiteFooter />
  </div>
</template>

<style scoped>
.results-layout {
  display: grid;
  width: min(100% - 48px, 1180px);
  flex: 1;
  grid-template-columns: 220px minmax(0, 1fr);
  align-items: start;
  gap: 26px;
  margin: 0 auto;
  padding-block: 34px 48px;
}

.filters-panel {
  position: sticky;
  top: 88px;
  padding: 18px;
}

.filters-panel__heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}

.filters-panel__heading h2 {
  display: flex;
  align-items: center;
  gap: 7px;
  margin: 0;
  font-size: 15px;
}

.filters-panel__heading h2 .material-symbols-outlined {
  color: var(--primary);
  font-size: 19px;
}

.filters-panel__heading button {
  border: 0;
  padding: 3px;
  color: var(--primary);
  background: transparent;
  font-size: 11px;
  font-weight: 600;
}

.filters-panel fieldset {
  display: grid;
  gap: 10px;
  border: 0;
  border-top: 1px solid var(--outline-soft);
  margin: 0;
  padding: 14px 0;
}

.filters-panel legend {
  padding: 0 8px 0 0;
  color: var(--ink);
  font-size: 12px;
  font-weight: 600;
}

.filters-panel label {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--muted);
  font-size: 12px;
  cursor: pointer;
}

.filters-panel input {
  accent-color: var(--primary);
}

.filters-panel__note {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  border-radius: 9px;
  padding: 10px;
  color: var(--muted-light);
  background: var(--lilac);
  font-size: 10px;
  line-height: 1.5;
}

.filters-panel__note .material-symbols-outlined {
  flex: 0 0 auto;
  color: var(--primary);
  font-size: 15px;
}

.results-content {
  min-width: 0;
}

.results-heading {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 20px;
}

.results-heading h1 {
  margin: 5px 0 4px;
  font-size: clamp(22px, 3vw, 30px);
  font-weight: 600;
  letter-spacing: -0.025em;
  overflow-wrap: anywhere;
}

.results-count {
  margin: 0;
  color: var(--muted-light);
  font-size: 12px;
}

.mode-select {
  display: grid;
  flex: 0 0 auto;
  gap: 5px;
  color: var(--muted-light);
  font-size: 11px;
}

.mode-select select,
.operator-control select {
  min-height: 36px;
  border: 1px solid var(--outline);
  border-radius: 8px;
  padding: 6px 28px 6px 10px;
  color: var(--ink);
  background: var(--card);
  font-size: 12px;
}

.operator-control {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: -5px 0 14px;
  color: var(--muted);
  font-size: 12px;
}

.result-list {
  display: grid;
  gap: 12px;
}

.status-card,
.empty-state {
  display: flex;
  min-height: 240px;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 28px;
  text-align: center;
}

.status-card strong {
  font-size: 16px;
}

.status-card > span:last-child {
  color: var(--muted);
  font-size: 13px;
}

.spinner {
  width: 32px;
  height: 32px;
  border: 3px solid var(--lavender);
  border-top-color: var(--primary);
  border-radius: 50%;
  animation: spin 800ms linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.status-card--error {
  flex-direction: row;
  align-items: flex-start;
  justify-content: flex-start;
  gap: 16px;
  text-align: left;
}

.status-card__icon {
  display: grid;
  width: 42px;
  height: 42px;
  flex: 0 0 auto;
  place-items: center;
  border-radius: 12px;
  color: var(--error);
  background: var(--error-bg);
  font-size: 22px;
}

.status-card h2 {
  margin: 6px 0;
  font-size: 18px;
}

.status-card p {
  margin: 6px 0 12px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.6;
}

.status-card .status-card__help {
  color: var(--muted-light);
  font-size: 11px;
}

.empty-state__icon {
  display: grid;
  width: 52px;
  height: 52px;
  place-items: center;
  border-radius: 16px;
  color: var(--primary);
  background: var(--lilac);
  font-size: 27px;
}

.empty-state h1,
.empty-state h2 {
  margin: 3px 0 0;
  font-size: 20px;
  font-weight: 600;
}

.empty-state p:not(.eyebrow) {
  max-width: 440px;
  margin: 0 0 6px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1.6;
}

.empty-state__suggestions {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-wrap: wrap;
  gap: 8px;
  margin: 4px 0 8px;
  color: var(--muted);
  font-size: 12px;
}

.correction-banner {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 12px;
  border-radius: 10px;
  padding: 10px 12px;
  color: var(--muted);
  background: var(--lilac);
  font-size: 12px;
}

.correction-banner .material-symbols-outlined {
  color: var(--primary);
}

.correction-banner button {
  border: 0;
  padding: 0;
  color: var(--primary-dark);
  background: transparent;
  font-weight: 700;
  text-decoration: underline;
}

.pagination {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 16px;
  margin-top: 22px;
}

.pagination > span {
  color: var(--muted);
  font-size: 12px;
}

.pagination button {
  min-height: 36px;
  padding: 6px 10px;
  font-size: 12px;
}

@media (max-width: 800px) {
  .results-layout {
    grid-template-columns: 1fr;
    gap: 16px;
    padding-block: 22px 36px;
  }

  .filters-panel {
    position: static;
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px 16px;
    padding: 12px;
  }

  .filters-panel__heading {
    margin: 0;
  }

  .filters-panel fieldset {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 9px;
    border: 0;
    padding: 4px 0;
  }

  .filters-panel legend {
    float: left;
  }

  .filters-panel__note {
    display: none;
  }
}

@media (max-width: 560px) {
  .results-layout {
    width: calc(100% - 32px);
  }

  .results-heading {
    align-items: flex-start;
  }

  .results-heading h1 {
    font-size: 22px;
  }

  .mode-select select {
    max-width: 120px;
  }

  .status-card--error {
    flex-direction: column;
  }

  .pagination {
    gap: 7px;
  }

  .pagination button {
    gap: 3px;
    padding-inline: 8px;
  }
}
</style>
