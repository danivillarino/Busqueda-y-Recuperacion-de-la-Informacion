<script setup>
import { ref } from "vue";
import { useRouter } from "vue-router";
import SiteFooter from "../components/SiteFooter.vue";
import SiteHeader from "../components/SiteHeader.vue";

const router = useRouter();
const query = ref("");
const searchType = ref("boolean");
const operator = ref("AND");
const category = ref("");
const domain = ref("");
const titleWeight = ref(5);
const descriptionWeight = ref(3);
const contentWeight = ref(1);
const error = ref("");

function submitSearch() {
  const value = query.value.trim();
  if (!value) {
    error.value = "Escribe una consulta antes de buscar.";
    return;
  }
  if (
    searchType.value === "weighted" &&
    Number(titleWeight.value) === 0 &&
    Number(descriptionWeight.value) === 0 &&
    Number(contentWeight.value) === 0
  ) {
    error.value = "Al menos un campo debe tener un peso mayor que cero.";
    return;
  }

  error.value = "";
  const queryParams = {
    q: value,
    type: searchType.value,
  };
  if (searchType.value === "boolean" && operator.value !== "AND") {
    queryParams.operator = operator.value;
  }
  if (category.value.trim()) queryParams.category = category.value.trim();
  if (domain.value.trim()) queryParams.domain = domain.value.trim();
  if (searchType.value === "weighted") {
    queryParams.titleWeight = String(titleWeight.value);
    queryParams.descriptionWeight = String(descriptionWeight.value);
    queryParams.contentWeight = String(contentWeight.value);
  }
  router.push({ name: "results", query: queryParams });
}
</script>

<template>
  <div class="page-shell advanced-view">
    <SiteHeader active="advanced" />
    <main class="page-main page-main--narrow">
      <header class="advanced-heading">
        <p class="eyebrow">Más control, mejores resultados</p>
        <h1>Búsqueda avanzada</h1>
        <p>Combina términos, operadores y campos para afinar tu exploración.</p>
      </header>

      <form class="advanced-form surface-card" @submit.prevent="submitSearch">
        <div class="form-section">
          <label class="form-label" for="advanced-query">Tu consulta</label>
          <textarea
            id="advanced-query"
            v-model="query"
            rows="3"
            maxlength="500"
            placeholder="Ej. cambio climático AND energías renovables"
            @input="error = ''"
          ></textarea>
          <div class="field-hint">
            <span>Máximo 500 caracteres.</span>
            <span>{{ query.length }}/500</span>
          </div>
        </div>

        <div class="form-section">
          <label class="form-label" for="search-mode">Tipo de búsqueda</label>
          <select id="search-mode" v-model="searchType">
            <option value="normal">Búsqueda general</option>
            <option value="boolean">Búsqueda booleana</option>
            <option value="weighted">Búsqueda ponderada</option>
            <option value="facets">Búsqueda con facetas</option>
          </select>
          <p class="section-hint">
            Elige cómo combinar la consulta con los campos y filtros disponibles.
          </p>
        </div>

        <div v-if="searchType === 'boolean'" class="form-section">
          <span class="form-label">Operador</span>
          <div class="operator-options">
            <label v-for="item in ['AND', 'OR', 'NOT']" :key="item" class="operator-option">
              <input v-model="operator" type="radio" :value="item" />
              <span class="operator-option__name">{{ item }}</span>
              <span class="operator-option__description">
                {{ item === "AND" ? "Deben coincidir todos los términos" : item === "OR" ? "Puede coincidir cualquier término" : "Excluye términos de la búsqueda" }}
              </span>
            </label>
          </div>
        </div>

        <div v-if="searchType === 'weighted'" class="form-section">
          <span class="form-label">Importancia por campo</span>
          <p class="section-hint">Ajusta cuánto influye cada campo en la relevancia (0–20).</p>
          <div class="weight-fields">
            <label>
              <span>Título <strong>{{ titleWeight }}</strong></span>
              <input v-model.number="titleWeight" type="range" min="0" max="20" />
            </label>
            <label>
              <span>Descripción <strong>{{ descriptionWeight }}</strong></span>
              <input v-model.number="descriptionWeight" type="range" min="0" max="20" />
            </label>
            <label>
              <span>Contenido <strong>{{ contentWeight }}</strong></span>
              <input v-model.number="contentWeight" type="range" min="0" max="20" />
            </label>
          </div>
        </div>

        <div v-if="searchType === 'normal' || searchType === 'facets'" class="form-section">
          <span class="form-label">Limitar por</span>
          <div class="filter-fields">
            <label>
              <span>Categoría</span>
              <input v-model="category" type="text" maxlength="200" placeholder="Ej. ciencia" />
            </label>
            <label>
              <span>Dominio web</span>
              <input v-model="domain" type="text" maxlength="200" placeholder="Ej. gob.mx" />
            </label>
          </div>
          <p class="section-hint">Opcional. Puedes dejar estos campos vacíos.</p>
        </div>

        <p v-if="error" class="form-error" role="alert">{{ error }}</p>
        <div class="form-actions">
          <RouterLink class="btn btn-outline" to="/">Cancelar</RouterLink>
          <button class="btn btn-primary" type="submit">
            <span class="material-symbols-outlined" aria-hidden="true">search</span>
            Buscar documentos
          </button>
        </div>
      </form>

      <aside class="syntax-note">
        <span class="material-symbols-outlined" aria-hidden="true">tips_and_updates</span>
        <p><strong>Consejo:</strong> usa AND para exigir todos los términos, OR para ampliar resultados y NOT para excluir coincidencias.</p>
      </aside>
    </main>
    <SiteFooter />
  </div>
</template>

<style scoped>
.advanced-heading {
  margin-bottom: 22px;
}

.advanced-heading h1 {
  margin: 6px 0 7px;
  font-size: clamp(28px, 4vw, 36px);
  font-weight: 600;
  letter-spacing: -0.035em;
}

.advanced-heading > p:last-child {
  margin: 0;
  color: var(--muted);
  font-size: 14px;
  line-height: 1.6;
}

.advanced-form {
  padding: clamp(18px, 4vw, 30px);
}

.form-section {
  border-bottom: 1px solid var(--outline-soft);
  padding: 0 0 22px;
  margin-bottom: 20px;
}

.form-label {
  display: block;
  margin-bottom: 10px;
  color: var(--ink);
  font-size: 13px;
  font-weight: 600;
}

.form-section textarea,
.form-section select,
.filter-fields input {
  width: 100%;
  border: 1px solid var(--outline);
  border-radius: 9px;
  padding: 11px 12px;
  color: var(--ink);
  background: #fff;
  font-size: 13px;
}

.form-section textarea {
  min-height: 86px;
  resize: vertical;
  line-height: 1.6;
}

.form-section textarea::placeholder,
.filter-fields input::placeholder {
  color: var(--muted-light);
}

.form-section select {
  max-width: 380px;
}

.field-hint {
  display: flex;
  justify-content: space-between;
  margin-top: 6px;
  color: var(--muted-light);
  font-size: 10px;
}

.section-hint {
  margin: 7px 0 0;
  color: var(--muted-light);
  font-size: 11px;
  line-height: 1.5;
}

.operator-options {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
}

.operator-option {
  display: grid;
  grid-template-columns: auto 1fr;
  align-items: start;
  column-gap: 8px;
  border: 1px solid var(--outline-soft);
  border-radius: 10px;
  padding: 12px;
  cursor: pointer;
}

.operator-option:has(input:checked) {
  border-color: var(--primary);
  background: var(--lilac);
}

.operator-option input {
  grid-row: span 2;
  margin: 3px 0 0;
  accent-color: var(--primary);
}

.operator-option__name {
  color: var(--primary-dark);
  font-family: "JetBrains Mono", monospace;
  font-size: 13px;
  font-weight: 700;
}

.operator-option__description {
  margin-top: 3px;
  color: var(--muted);
  font-size: 10px;
  line-height: 1.45;
}

.weight-fields {
  display: grid;
  gap: 16px;
}

.weight-fields label {
  display: grid;
  gap: 7px;
  color: var(--muted);
  font-size: 12px;
}

.weight-fields label span {
  display: flex;
  justify-content: space-between;
}

.weight-fields strong {
  color: var(--primary-dark);
  font-family: "JetBrains Mono", monospace;
}

.weight-fields input {
  width: 100%;
  accent-color: var(--primary);
}

.filter-fields {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 14px;
}

.filter-fields label {
  display: grid;
  gap: 7px;
  color: var(--muted);
  font-size: 11px;
}

.form-error {
  border-radius: 8px;
  padding: 10px 12px;
  color: var(--error);
  background: var(--error-bg);
  font-size: 12px;
}

.form-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 4px;
}

.syntax-note {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  margin-top: 16px;
  border: 1px solid var(--lavender);
  border-radius: 10px;
  padding: 13px 15px;
  color: var(--muted);
  background: var(--lilac);
  font-size: 11px;
  line-height: 1.6;
}

.syntax-note .material-symbols-outlined {
  flex: 0 0 auto;
  color: var(--primary);
  font-size: 18px;
}

.syntax-note p {
  margin: 0;
}

.syntax-note strong {
  color: var(--primary-dark);
}

@media (max-width: 620px) {
  .operator-options,
  .filter-fields {
    grid-template-columns: 1fr;
  }

  .form-actions {
    flex-direction: column-reverse;
  }

  .form-actions > * {
    width: 100%;
  }
}
</style>
