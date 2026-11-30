<script setup>
defineProps({
  active: { type: String, default: "" },
  compact: { type: Boolean, default: false },
  modelValue: { type: String, default: "" },
  searching: { type: Boolean, default: false },
});

const emit = defineEmits(["update:modelValue", "search"]);
</script>

<template>
  <header class="site-header">
    <div class="site-header__inner">
      <RouterLink class="brand" to="/" aria-label="Luma Search, inicio">
        <span class="brand__mark" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none">
            <circle cx="10.5" cy="10.5" r="5.5" stroke="white" stroke-width="2.2" />
            <path d="m15 15 4.5 4.5" stroke="#E9DDFB" stroke-width="2.4" stroke-linecap="round" />
            <circle cx="10.5" cy="10.5" r="2" fill="#E9DDFB" />
          </svg>
        </span>
        <span>Luma <strong>Search</strong></span>
      </RouterLink>

      <form
        v-if="compact"
        class="header-search"
        role="search"
        @submit.prevent="emit('search', modelValue)"
      >
        <span class="material-symbols-outlined" aria-hidden="true">search</span>
        <input
          :value="modelValue"
          aria-label="Consulta de búsqueda"
          placeholder="Busca en español"
          @input="emit('update:modelValue', $event.target.value)"
        />
        <button class="header-search__button" type="submit" :disabled="searching">
          {{ searching ? "Buscando…" : "Buscar" }}
        </button>
      </form>

      <nav class="main-nav" aria-label="Navegación principal">
        <RouterLink
          to="/"
          :class="{ 'main-nav__link--active': active === 'search' }"
        >Buscador</RouterLink>
        <RouterLink
          to="/advanced"
          :class="{ 'main-nav__link--active': active === 'advanced' }"
        >Búsqueda avanzada</RouterLink>
      </nav>
    </div>
  </header>
</template>

<style scoped>
.site-header {
  position: sticky;
  z-index: 20;
  top: 0;
  border-bottom: 1px solid var(--outline-soft);
  background: rgb(250 249 252 / 96%);
  backdrop-filter: blur(12px);
}

.site-header__inner {
  display: flex;
  width: min(100% - 48px, 1280px);
  min-height: 64px;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  margin-inline: auto;
}

.brand {
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 10px;
  color: var(--ink);
  font-size: 18px;
  font-weight: 600;
  letter-spacing: -0.02em;
  text-decoration: none;
}

.brand strong {
  color: var(--primary);
}

.brand__mark {
  display: grid;
  width: 36px;
  height: 36px;
  place-items: center;
  border-radius: 10px;
  background: linear-gradient(140deg, var(--primary), var(--primary-dark));
  box-shadow: 0 2px 6px rgb(75 39 140 / 18%);
}

.brand__mark svg {
  width: 21px;
  height: 21px;
}

.main-nav {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 4px;
}

.main-nav a {
  border-radius: 9px;
  padding: 8px 11px;
  color: var(--muted);
  font-size: 13px;
  font-weight: 500;
  text-decoration: none;
  transition:
    color 120ms ease-out,
    background 120ms ease-out;
}

.main-nav a:hover,
.main-nav .main-nav__link--active {
  color: var(--primary-dark);
  background: var(--lilac);
}

.header-search {
  display: flex;
  width: min(42vw, 520px);
  min-width: 220px;
  align-items: center;
  gap: 10px;
  border: 1px solid var(--outline);
  border-radius: 999px;
  padding: 5px 6px 5px 14px;
  background: var(--surface);
}

.header-search:focus-within {
  border-color: var(--primary);
  background: var(--card);
  box-shadow: 0 0 0 3px var(--lilac);
}

.header-search > .material-symbols-outlined {
  color: var(--primary);
  font-size: 20px;
}

.header-search input {
  width: 100%;
  min-width: 0;
  border: 0;
  outline: 0;
  background: transparent;
  color: var(--ink);
  font-size: 14px;
}

.header-search__button {
  flex: 0 0 auto;
  border: 0;
  border-radius: 999px;
  padding: 8px 16px;
  color: white;
  background: var(--primary);
  font-size: 13px;
  font-weight: 600;
}

.header-search__button:hover:not(:disabled) {
  background: var(--primary-hover);
}

.header-search__button:disabled {
  opacity: 0.65;
}

@media (max-width: 850px) {
  .site-header__inner {
    flex-wrap: wrap;
    gap: 10px 14px;
    padding-block: 10px;
  }

  .header-search {
    order: 3;
    width: 100%;
    max-width: none;
  }

  .main-nav {
    margin-left: auto;
  }

  .main-nav a {
    padding-inline: 8px;
    font-size: 12px;
  }
}

@media (max-width: 560px) {
  .site-header__inner {
    width: calc(100% - 32px);
  }

  .brand {
    font-size: 16px;
  }

  .brand__mark {
    width: 32px;
    height: 32px;
  }

  .main-nav {
    width: 100%;
    justify-content: space-between;
    order: 2;
  }

  .main-nav a {
    padding: 7px 6px;
    font-size: 11px;
  }

  .header-search {
    order: 3;
  }
}
</style>
