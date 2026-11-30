<script setup>
import { onBeforeUnmount, ref } from "vue";
import {
  getSearchSuggestions,
  getSpellingSuggestions,
} from "../services/searchService";

const props = defineProps({
  modelValue: { type: String, default: "" },
  hero: { type: Boolean, default: false },
  disabled: { type: Boolean, default: false },
  placeholder: {
    type: String,
    default: "Escribe un tema, documento o consulta booleana...",
  },
});

const emit = defineEmits(["update:modelValue", "search"]);
const suggestions = ref([]);
const correction = ref("");
const loadingSuggestions = ref(false);
const hintError = ref("");
const focused = ref(false);
let debounceTimer;
let requestId = 0;

function onInput(event) {
  const value = event.target.value;
  emit("update:modelValue", value);
  clearTimeout(debounceTimer);
  const currentId = ++requestId;
  if (value.trim().length < 2) {
    suggestions.value = [];
    correction.value = "";
    hintError.value = "";
    loadingSuggestions.value = false;
    return;
  }
  loadingSuggestions.value = true;
  hintError.value = "";
  debounceTimer = setTimeout(() => loadHints(value.trim(), currentId), 450);
}

async function loadHints(value, currentId) {
  const [suggestResult, spellingResult] = await Promise.allSettled([
    getSearchSuggestions(value, 6),
    value.length >= 4 ? getSpellingSuggestions(value) : Promise.resolve(null),
  ]);
  if (currentId !== requestId) return;

  if (suggestResult.status === "fulfilled") {
    suggestions.value = suggestResult.value?.suggestions || [];
  } else {
    suggestions.value = [];
    hintError.value = suggestResult.reason?.message || "Sugerencias no disponibles.";
  }
  if (spellingResult.status === "fulfilled") {
    const candidates = spellingResult.value?.corrections || [];
    correction.value =
      candidates.find(
        (candidate) =>
          candidate.toLocaleLowerCase() !== value.toLocaleLowerCase(),
      ) || "";
  }
  loadingSuggestions.value = false;
}

function submit(value = props.modelValue) {
  const query = value.trim();
  if (!query || props.disabled) return;
  focused.value = false;
  suggestions.value = [];
  emit("search", query);
}

function chooseSuggestion(value) {
  emit("update:modelValue", value);
  submit(value);
}

function clearQuery() {
  emit("update:modelValue", "");
  suggestions.value = [];
  correction.value = "";
  requestId += 1;
}

function hideHints() {
  setTimeout(() => {
    focused.value = false;
  }, 120);
}

onBeforeUnmount(() => clearTimeout(debounceTimer));
</script>

<template>
  <div class="search-box-wrap" :class="{ 'search-box-wrap--hero': hero }">
    <form
      class="search-box"
      :class="{ 'search-box--hero': hero, 'search-box--focused': focused }"
      role="search"
      @submit.prevent="submit()"
    >
      <div class="search-box__row">
        <span class="material-symbols-outlined search-box__icon" aria-hidden="true">search</span>
        <input
          :value="modelValue"
          type="search"
          role="combobox"
          aria-label="Buscar en Luma Search"
          aria-autocomplete="list"
          :aria-expanded="focused && (suggestions.length > 0 || correction)"
          aria-controls="search-suggestions"
          :placeholder="placeholder"
          :disabled="disabled"
          @input="onInput"
          @focus="focused = true"
          @blur="hideHints"
        />
        <button
          v-if="modelValue"
          class="search-box__clear"
          type="button"
          aria-label="Limpiar consulta"
          @click="clearQuery"
        >
          <span class="material-symbols-outlined" aria-hidden="true">close</span>
        </button>
        <button class="btn btn-primary search-box__submit" type="submit" :disabled="disabled">
          <span>{{ disabled ? "Buscando…" : "Buscar" }}</span>
        </button>
      </div>

      <div
        v-if="correction && focused"
        class="search-box__correction"
        role="status"
      >
        <span class="material-symbols-outlined" aria-hidden="true">spellcheck</span>
        <span>¿Quisiste decir <button type="button" @mousedown.prevent="chooseSuggestion(correction)">{{ correction }}</button>?</span>
        <button class="search-box__apply" type="button" @mousedown.prevent="chooseSuggestion(correction)">
          Aplicar corrección
          <span class="material-symbols-outlined" aria-hidden="true">arrow_forward</span>
        </button>
      </div>

      <ul
        v-if="focused && suggestions.length"
        id="search-suggestions"
        class="search-box__suggestions"
        role="listbox"
        aria-label="Sugerencias de búsqueda"
      >
        <li v-for="suggestion in suggestions" :key="suggestion" role="presentation">
          <button
            type="button"
            role="option"
            @mousedown.prevent="chooseSuggestion(suggestion)"
          >
            <span class="material-symbols-outlined" aria-hidden="true">search</span>
            <span>{{ suggestion }}</span>
          </button>
        </li>
      </ul>
      <p v-if="focused && loadingSuggestions" class="search-box__hint">
        Buscando sugerencias…
      </p>
      <p v-if="focused && hintError" class="search-box__hint search-box__hint--error">
        {{ hintError }}
      </p>
    </form>
  </div>
</template>

<style scoped>
.search-box-wrap {
  position: relative;
  width: 100%;
}

.search-box {
  position: relative;
  overflow: visible;
  border: 1px solid var(--outline);
  border-radius: 16px;
  background: var(--card);
  box-shadow: var(--shadow);
  transition:
    border-color 120ms ease-out,
    box-shadow 120ms ease-out;
}

.search-box--focused {
  border-color: var(--primary);
  box-shadow: var(--shadow-primary);
}

.search-box--hero {
  border-radius: 18px;
}

.search-box__row {
  display: flex;
  min-height: 64px;
  align-items: center;
  gap: 13px;
  padding: 10px 12px 10px 18px;
}

.search-box__icon {
  flex: 0 0 auto;
  color: var(--primary);
  font-size: 22px;
}

.search-box input {
  width: 100%;
  min-width: 0;
  border: 0;
  outline: 0;
  color: var(--ink);
  background: transparent;
  font-size: 16px;
}

.search-box input::placeholder {
  color: var(--muted-light);
}

.search-box input:focus-visible {
  outline: 0;
}

.search-box__submit {
  flex: 0 0 auto;
  min-width: 104px;
}

.search-box__clear {
  display: grid;
  width: 32px;
  height: 32px;
  flex: 0 0 auto;
  place-items: center;
  border: 0;
  border-radius: 50%;
  color: var(--muted-light);
  background: transparent;
}

.search-box__clear:hover {
  color: var(--primary);
  background: var(--lilac);
}

.search-box__correction {
  display: flex;
  min-height: 48px;
  align-items: center;
  gap: 10px;
  border-top: 1px solid var(--lavender);
  padding: 8px 18px;
  color: var(--ink);
  background: var(--lilac);
  font-size: 13px;
}

.search-box__correction > .material-symbols-outlined {
  color: var(--primary);
}

.search-box__correction button {
  border: 0;
  padding: 0;
  color: var(--primary-dark);
  background: transparent;
  font-weight: 700;
  text-decoration: underline;
  text-underline-offset: 3px;
}

.search-box__correction .search-box__apply {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-left: auto;
  border: 1px solid var(--lavender);
  border-radius: 999px;
  padding: 5px 10px;
  background: var(--card);
  font-size: 11px;
  text-decoration: none;
}

.search-box__apply .material-symbols-outlined {
  font-size: 15px;
}

.search-box__suggestions {
  position: absolute;
  z-index: 30;
  top: calc(100% + 8px);
  right: 0;
  left: 0;
  max-height: 300px;
  overflow-y: auto;
  margin: 0;
  border: 1px solid var(--outline-soft);
  border-radius: 14px;
  padding: 6px;
  background: var(--card);
  box-shadow: 0 12px 32px rgba(41, 35, 53, 0.12);
  list-style: none;
}

.search-box__suggestions button {
  display: flex;
  width: 100%;
  align-items: center;
  gap: 11px;
  border: 0;
  border-radius: 8px;
  padding: 11px 12px;
  color: var(--ink);
  background: transparent;
  text-align: left;
}

.search-box__suggestions button:hover,
.search-box__suggestions button:focus-visible {
  color: var(--primary-dark);
  background: var(--lilac);
}

.search-box__suggestions .material-symbols-outlined {
  color: var(--primary);
  font-size: 18px;
}

.search-box__hint {
  margin: 0;
  border-top: 1px solid var(--outline-soft);
  padding: 9px 18px;
  color: var(--muted-light);
  background: var(--card);
  font-size: 12px;
}

.search-box__hint--error {
  color: var(--error);
}

@media (max-width: 560px) {
  .search-box__row {
    min-height: 58px;
    gap: 8px;
    padding: 8px 9px 8px 12px;
  }

  .search-box input {
    font-size: 14px;
  }

  .search-box__submit {
    min-width: 74px;
    padding-inline: 10px;
  }

  .search-box__correction {
    flex-wrap: wrap;
  }

  .search-box__correction .search-box__apply {
    margin-left: 28px;
  }
}
</style>
